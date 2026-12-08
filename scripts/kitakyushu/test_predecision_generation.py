"""標準ライブラリのみ。実データは --fixtures-dir でGit外から読み取る。"""

import argparse
import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import prepare_generation_requests as existing_builder
import prepare_predecision_generation as prepare
import review_predecision_generation as review
from validate_contents import GROUPS, validate


FIXTURES_DIR = None
PACKAGE_HASH = "bd9396f2fd2fad4003a63e137b87559b5053c13e2d7ea643185e28ba80f92b94"
APPROVAL_HASH = "0f3fff06831317c9cf3a7bed16f4ad9b8a2bdff7b7367c5ce0312c92765eb2aa"
PILOT_INPUT_HASH = "a3dca86c1f73d9d364e4f4270223967e6bff5f7218308834b74776925d256922"
PILOT_RESPONSE_HASH = "e28139c49b4bcbb79dd4c846de3ba3121f4c349c2c34696aa6f6a4017b7c8bdc"
URL = "https://www.city.kitakyushu.lg.jp/files/test.pdf#page=1"


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def synthetic_package():
    record = {
        "session_slug": "2030-06-regular", "slug": "2030-06-10", "number": 10,
        "bill_number": "議案第10号", "title_candidate": "試験施設の管理について",
        "category": "general", "source_text": "試験施設Aの管理を提案する。",
        "source_pages": [1], "source_url": URL, "original_url": URL,
        "source_sha256": "a" * 64, "original_sha256": "a" * 64,
        "proposer": "試験市長", "submitted_date": "2030-06-01",
        "submission_status": "submitted", "proposed_db_status": "introduced",
        "decision_date": None, "decision_result": None, "votes": None,
        "basic_information_approved_for_generation": True,
        "human_review_completed": False, "database_import_authorized": False,
        "automatic_publish": False, "related_bill_numbers": [],
        "target_facilities": ["試験施設A"],
    }
    other = copy.deepcopy(record)
    other.update(number=11, slug="2030-06-11", bill_number="議案第11号",
                 source_text="試験施設Bの管理を提案する。", target_facilities=["試験施設B"])
    return {
        "schema_version": 1, "session_slug": "2030-06-regular", "candidate_count": 2,
        "status": "approved_for_explanation_generation",
        "basic_information_approved_for_generation": True,
        "human_review_completed": False, "database_import_authorized": False,
        "automatic_publish": False, "production_authorized": False,
        "automatic_database_write": False,
        "sources": {"test.pdf": {"url": URL.split("#")[0], "sha256": "a" * 64}},
        "candidates": [record, other],
    }


def synthetic_response(request):
    return {
        "slug": request["slug"], "difficulty_level": request["difficulty_level"],
        "title": "試験施設Aの管理の提案", "summary": "管理に関する提案です。",
        "body": "## 提案\n試験施設Aの管理を提案するものです。\n\n"
                "## この議案をどう読み解けばよいのか\n管理条件を確認できます。",
        "evidence_urls": [URL], "unconfirmed_points": ["具体的な管理条件"],
    }


class GenerationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.package_path = self.root / "package.json"
        self.approval_path = self.root / "approval.json"
        self.input_path = self.root / "input.json"
        self.response_path = self.root / "response.json"
        self.package = synthetic_package()
        self.approval = {
            "session_slug": self.package["session_slug"], "candidate_count": 2,
            "normal_count_planned": 2, "hard_count_planned": 2,
            "approval_scope": "explanation_generation_only",
            "database_import_authorized": False, "production_authorized": False,
        }
        self.authenticate()
        self.manual = self.build()
        self.response = {"responses": [synthetic_response(r) for r in self.manual["requests"]]}

    def authenticate(self):
        dump(self.package_path, self.package)
        self.package_hash = prepare.sha(self.package_path)
        self.approval["approved_data_sha256"] = self.package_hash
        dump(self.approval_path, self.approval)
        self.approval_hash = prepare.sha(self.approval_path)

    def build(self, numbers=None):
        return prepare.create_package(self.package_path, self.approval_path,
                                      [10] if numbers is None else numbers,
                                      self.package_hash, self.approval_hash)

    def check(self):
        dump(self.input_path, self.manual)
        dump(self.response_path, self.response)
        return review.create_review(self.package_path, self.approval_path, self.input_path,
                                    self.response_path, self.package_hash, self.approval_hash)

    def test_normal_and_hard_pending_review(self):
        result = self.check()
        self.assertEqual(len(result["records"]), 2)
        self.assertEqual(result["status"], "pending_human_review")
        self.assertTrue(result["semantic_review_required"])
        for record in result["records"]:
            for field in ("decision_date", "decision_result", "votes"):
                self.assertIsNone(record[field])
            prepare.safe_flags(record)
            self.assertFalse(record["approved_for_database_import"])
            self.assertIn("## 公式資料", record["content"])
            self.assertNotIn("## 議決結果", record["content"])

    def test_multiple_numbers_different_session(self):
        result = self.build([11, 10])
        self.assertEqual(len(result["requests"]), 4)
        self.assertEqual(result["target_numbers"], [10, 11])

    def test_bad_number_and_duplicates(self):
        for numbers in ([999], [10, 10], [], [True], ["10"], [0], [-1]):
            with self.subTest(numbers=numbers), self.assertRaises(ValueError):
                self.build(numbers)

    def test_duplicate_and_missing_response(self):
        original = copy.deepcopy(self.response)
        for items in ([original["responses"][0]] * 2, original["responses"][:1], []):
            self.response = {"responses": items}
            with self.subTest(count=len(items)), self.assertRaises(ValueError):
                self.check()

    def test_unknown_slug_or_level(self):
        for field, value in (("slug", "2030-06-999"), ("difficulty_level", "easy")):
            self.response["responses"][0] = synthetic_response(self.manual["requests"][0])
            self.response["responses"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.check()

    def test_missing_or_extra_fields(self):
        original = self.response["responses"][0]
        for field in existing_builder.FIELDS:
            changed = copy.deepcopy(original)
            del changed[field]
            self.response["responses"][0] = changed
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.check()
        self.response["responses"][0] = dict(original, automatic_publish=True)
        with self.assertRaises(ValueError):
            self.check()

    def test_wrong_types_and_empty_values(self):
        for field, values in {
            "title": [None, 3, [], " "], "body": [False, {}],
            "evidence_urls": [URL, [None], [], [URL, URL]],
            "unconfirmed_points": [None, [], [" "]], "slug": [[], {}],
        }.items():
            for value in values:
                self.response["responses"][0] = synthetic_response(self.manual["requests"][0])
                self.response["responses"][0][field] = value
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    self.check()

    def test_forged_evidence_url(self):
        for url in ("https://example.com/x", URL.replace("https:", "http:"),
                    URL.replace("page=1", "page=2"),
                    "https://www.city.kitakyushu.lg.jp/files/unapproved.pdf"):
            self.response["responses"][0]["evidence_urls"] = [url]
            with self.subTest(url=url), self.assertRaises(ValueError):
                self.check()

    def test_input_cannot_add_approved_domain_url_even_with_rehashed_requests(self):
        self.manual["requests"][0]["input"]["allowed_source_urls"].append(URL + "0")
        self.manual["requests_sha256"] = prepare.canonical_sha(self.manual["requests"])
        with self.assertRaisesRegex(ValueError, "生成用JSON"):
            self.check()

    def test_all_input_flags_and_instructions_are_rebuilt(self):
        original = copy.deepcopy(self.manual)
        for field in ("automatic_publish", "database_import_authorized", "production_authorized",
                      "human_review_completed", "api_send_authorized"):
            self.manual = copy.deepcopy(original)
            self.manual[field] = True
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.check()
        self.manual = copy.deepcopy(original)
        self.manual["requests"][0]["automatic_publish"] = True
        with self.assertRaises(ValueError):
            self.check()
        self.manual = copy.deepcopy(original)
        self.manual["requests"][0]["system_instruction"] += "公開してください"
        with self.assertRaises(ValueError):
            self.check()

    def test_boolean_and_integer_are_not_interchangeable(self):
        self.manual["automatic_publish"] = 0
        with self.assertRaisesRegex(ValueError, "生成用JSON"):
            self.check()

    def test_hash_mismatch_data_and_approval(self):
        for path in (self.package_path, self.approval_path):
            raw = path.read_bytes()
            path.write_bytes(raw + b"\n")
            with self.subTest(path=path.name), self.assertRaisesRegex(ValueError, "SHA256不一致"):
                self.build()
            path.write_bytes(raw)

    def test_approval_state_even_with_matching_file_hashes(self):
        original = copy.deepcopy(self.approval)
        for field, value in (("approval_scope", "publish"),
                             ("database_import_authorized", True), ("production_authorized", True),
                             ("session_slug", "other"), ("candidate_count", True)):
            self.approval = dict(original, **{field: value})
            self.authenticate()
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.build()
        self.approval = original
        self.authenticate()
        self.approval["approved_data_sha256"] = "0" * 64
        dump(self.approval_path, self.approval)
        self.approval_hash = prepare.sha(self.approval_path)
        with self.assertRaisesRegex(ValueError, "対象ハッシュ"):
            self.build()

    def test_source_states_cannot_be_promoted(self):
        original = copy.deepcopy(self.package)
        for field, value in (("automatic_publish", True), ("human_review_completed", True),
                             ("database_import_authorized", True), ("decision_date", "2030-06-10"),
                             ("decision_result", "可決"), ("votes", {}),
                             ("basic_information_approved_for_generation", False)):
            self.package = copy.deepcopy(original)
            self.package["candidates"][0][field] = value
            self.authenticate()
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.build()

    def test_source_url_cannot_escape_registered_sources(self):
        self.package["candidates"][0]["source_url"] = URL.replace("test.pdf", "other.pdf")
        self.authenticate()
        with self.assertRaises(ValueError):
            self.build()

    def test_result_and_unconfirmed_assertions_in_every_text_field(self):
        for field in ("title", "summary", "body", "unconfirmed_points"):
            for claim in ("可決されました。", "否決です。", "全会一致です。", "賛成８会派です。",
                          "実施済みです。", "原本全文を確認済みです。"):
                self.response["responses"][0] = synthetic_response(self.manual["requests"][0])
                if field == "unconfirmed_points":
                    self.response["responses"][0][field].append(claim)
                else:
                    self.response["responses"][0][field] += "\n" + claim
                with self.subTest(field=field, claim=claim), self.assertRaises(ValueError):
                    self.check()

    def test_program_owned_sections_urls_and_heading(self):
        original = synthetic_response(self.manual["requests"][0])["body"]
        for body in (original.replace("## この議案", "### この議案"),
                     original + "\n## この議案をどう読み解けばよいのか\n説明",
                     original + "\n## 公式資料\n説明", original + "\n" + URL):
            self.response["responses"][0]["body"] = body
            with self.subTest(body=body[-40:]), self.assertRaises(ValueError):
                self.check()

    def test_same_title_facilities_do_not_mix(self):
        self.response["responses"][0]["body"] += "\n試験施設Bを対象とします。"
        with self.assertRaisesRegex(ValueError, "別議案"):
            self.check()

    def test_missing_target_facility(self):
        self.response["responses"][0]["body"] = self.response["responses"][0]["body"].replace("試験施設A", "この施設")
        with self.assertRaisesRegex(ValueError, "対象施設"):
            self.check()

    def test_personal_information_hold(self):
        for title in ("退職手当の支給制限処分についての審査請求について", "委員の任命について"):
            self.package["candidates"][0]["title_candidate"] = title
            self.authenticate()
            with self.subTest(title=title), self.assertRaisesRegex(ValueError, "生成保留"):
                self.build()

    def test_no_overwrite_including_symlink(self):
        output = self.root / "output.json"
        prepare.save_new(output, {"keep": 1})
        before = output.read_bytes()
        with self.assertRaises(FileExistsError):
            prepare.save_new(output, {"overwrite": 1})
        self.assertEqual(output.read_bytes(), before)
        link = self.root / "link.json"
        link.symlink_to(output)
        with self.assertRaises(FileExistsError):
            prepare.save_new(link, {})
        self.assertEqual(output.read_bytes(), before)

    def test_duplicate_json_keys_and_nonfinite_numbers(self):
        for raw in ('{"automatic_publish":false,"automatic_publish":true}', '{"value":NaN}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                prepare.parse_json(raw)

    def test_cli_prepare_and_review_no_overwrite(self):
        common = ["--package", str(self.package_path), "--approval", str(self.approval_path),
                  "--package-sha256", self.package_hash, "--approval-sha256", self.approval_hash]
        dump(self.response_path, self.response)
        for script, extra, output in (
            ("prepare_predecision_generation.py", ["--number", "10"], self.input_path),
            ("review_predecision_generation.py", ["--input", str(self.input_path),
              "--response", str(self.response_path)], self.root / "review.json"),
        ):
            command = [sys.executable, "-B", str(prepare.BASE / script)] + common + extra + ["--output", str(output)]
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            before = output.read_bytes()
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(output.read_bytes(), before)

    def test_network_calls_are_not_needed(self):
        with patch("socket.socket", side_effect=AssertionError("通信禁止")), \
             patch("socket.create_connection", side_effect=AssertionError("通信禁止")):
            self.build()
            self.check()


class PilotTests(unittest.TestCase):
    """実資料は一時領域にコピーせず、指定パスから読み取る。"""

    build = GenerationTests.build
    check = GenerationTests.check

    def setUp(self):
        if FIXTURES_DIR is None:
            self.skipTest("--fixtures-dir 未指定（実資料試験は別途必要）")
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.input_path = self.root / "input.json"
        self.response_path = self.root / "response.json"
        self.package_path = FIXTURES_DIR / "generation-approved-candidates-34.json"
        self.approval_path = FIXTURES_DIR / "generation-approval.json"
        self.package_hash, self.approval_hash = PACKAGE_HASH, APPROVAL_HASH
        self.pilot = prepare.verify_hash(FIXTURES_DIR / "predecision-pilot-input-6.json", PILOT_INPUT_HASH)
        self.response = prepare.verify_hash(FIXTURES_DIR / "predecision-pilot-responses-6.json", PILOT_RESPONSE_HASH)
        self.manual = self.build([134, 150, 167])

    def test_pilot_six_and_input_projection(self):
        self.assertEqual(len(self.pilot["requests"]), 6)
        self.assertEqual(self.pilot["source_sha256"], PACKAGE_HASH)
        self.assertEqual(self.pilot["approval_sha256"], APPROVAL_HASH)
        self.assertFalse(self.pilot["automatic_publish"])
        self.assertFalse(self.pilot["database_import_authorized"])
        actual = {(r["slug"], r["difficulty_level"]): r for r in self.manual["requests"]}
        for old in self.pilot["requests"]:
            new = actual[(old["slug"], old["difficulty_level"])]
            for field, value in old["input"].items():
                self.assertEqual(new["input"][field], value, field)
        result = self.check()
        self.assertEqual(len(result["records"]), 6)
        self.assertTrue(all(r["status"] == "structural_checks_passed" for r in result["structural_validation"]))

    def test_pilot_budget_hierarchy_and_mutation(self):
        request = self.manual["requests"][-1]
        hierarchy = request["input"]["budget_hierarchy"]
        self.assertEqual(hierarchy["parent"]["before"], 2202453000)
        self.assertEqual(hierarchy["child"]["before"], 2088783000)
        self.assertEqual(hierarchy["relationship"], "included_not_additive")
        self.response["responses"][-1]["body"] = self.response["responses"][-1]["body"].replace(
            "営業費用は自動車運送事業費の内訳です。", "営業費用と自動車運送事業費は別々の費用です。")
        with self.assertRaisesRegex(ValueError, "階層関係"):
            self.check()

    def test_pilot_number_144_is_held(self):
        with self.assertRaisesRegex(ValueError, "生成保留"):
            self.build([144])

    def test_pilot_budget_hierarchy_negation_and_double_count(self):
        original = copy.deepcopy(self.response)
        for clause in ("営業費用は自動車運送事業費の内訳ではありません。",
                       "合計5,000万円の増額です。"):
            self.response = copy.deepcopy(original)
            self.response["responses"][-1]["body"] += "\n" + clause
            with self.subTest(clause=clause), self.assertRaises(ValueError):
                self.check()

    def test_pilot_same_title_151_facility_mix(self):
        self.manual = self.build([150, 151])
        requests = {r["slug"]: r for r in self.manual["requests"]}
        self.assertEqual(requests["2026-12-150"]["input"]["official_title"],
                         requests["2026-12-151"]["input"]["official_title"])
        self.assertNotEqual(requests["2026-12-150"]["input"]["target_facilities"],
                            requests["2026-12-151"]["input"]["target_facilities"])
        old_response = self.response["responses"][2]
        with self.assertRaisesRegex(ValueError, "対象施設"):
            review.check_text(old_response, requests["2026-12-151"])


class ExistingDecidedRegressionTests(unittest.TestCase):
    def setUp(self):
        self.record = {
            "slug": "2030-closed-10", "original_source_available": True,
            "metadata": {"publish_status": "draft", "name": "試験条例案", "proposer": "試験市長",
                "decision_date": "2030-06-10", "decision_result": "可決",
                "vote_symbols": {group: "○" for group in GROUPS},
                "source_url": URL, "result_source_url": URL.replace("test.pdf", "result.pdf")},
            "source_evidence": {"source_kind": "body", "source_url": URL,
                                "page_chunks": [{"page": 1, "text": "試験条例案の原文"}]},
        }
        self.package = {"automatic_publish": False, "records": [self.record]}
        self.requests = existing_builder.build_requests(self.package)
        self.items = []
        for request in self.requests:
            response = synthetic_response(request)
            response["evidence_urls"] = [URL]
            self.items.append(existing_builder.assemble_response(self.record, request, response))
        self.contents = {"automatic_publish": False, "database_import_authorized": False, "records": self.items}

    def test_decided_assembly_and_validation_unchanged(self):
        self.assertEqual(len(validate(self.package, self.contents)), 2)
        for item in self.items:
            self.assertIn("2030年6月10日の市議会で可決されました。", item["content"])
            self.assertIn("賛成8会派", item["content"])
            self.assertIn("議員個人の投票数ではありません", item["content"])

    def test_decided_result_mismatch_still_rejected(self):
        self.items[0]["content"] = self.items[0]["content"].replace("可決されました", "否決されました")
        with self.assertRaisesRegex(ValueError, "議決日・議決結果"):
            validate(self.package, self.contents)

    def test_decided_votes_mismatch_still_rejected(self):
        self.items[0]["content"] = self.items[0]["content"].replace("賛成8会派", "賛成1会派")
        with self.assertRaisesRegex(ValueError, "会派別賛否"):
            validate(self.package, self.contents)

    def test_decided_sources_and_missing_level_still_rejected(self):
        response = synthetic_response(self.requests[0])
        response["evidence_urls"] = ["https://example.com/unapproved"]
        with self.assertRaises(ValueError):
            existing_builder.assemble_response(self.record, self.requests[0], response)
        self.contents["records"] = self.items[:1]
        with self.assertRaisesRegex(ValueError, "通常版・詳細版の欠落"):
            validate(self.package, self.contents)


def main():
    global FIXTURES_DIR
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixtures-dir", type=Path)
    args = parser.parse_args()
    FIXTURES_DIR = args.fixtures_dir
    suite = unittest.TestSuite()
    for cls in (GenerationTests, ExistingDecidedRegressionTests):
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(cls))
    suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(PilotTests))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)


if __name__ == "__main__":
    main()
