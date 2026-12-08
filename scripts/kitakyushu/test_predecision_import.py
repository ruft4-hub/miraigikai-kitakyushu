"""Synthetic tests. Real PostgreSQL tests require an isolated local image, opt-in."""

import copy
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import uuid

import execute_predecision_import as executor
import plan_predecision_import as planner
import predecision_import_common as common
import verify_predecision_import as verifier

SESSION = "2031-01-fixture"
URL = "https://www.city.kitakyushu.lg.jp/sigikai/g0100430.html"
LABEL = "会期情報（北九州市議会）"
FLAGS = dict.fromkeys(common.FLAGS, False)
NAMES = {"candidate": "public-projection-candidate-34.json",
         "content_approval": "final-content-approval-v3.json",
         "source_policy": "shared-pdf-source-policy-approval.json"}


def files():
    sid = str(uuid.uuid4())
    bills, meta = [], []
    for n in (143, 144):
        slug = f"2031-01-{n}"
        bills.append(dict(number=n, slug=slug, name="架空の同名議案", source_url=URL,
                          source_label=LABEL, explanations=[
            dict(difficulty_level=l, title="架空", summary="架空の提案",
                 content=f"提案の説明。\n\n## 会期情報（北九州市議会）\n\n- [北九州市議会・架空定例会]({URL})")
            for l in ("normal", "hard")]))
        meta.append(dict(number=n, slug=slug, bill_number=f"議案第{n}号", proposer="北九州市長",
                         submitted_date="2020-01-01", status="introduced", evidence_ref="fixture"))
    shared = dict(schema_version=1, session_slug=SESSION)
    candidate = dict(shared, **FLAGS, status="public_projection_candidate", bills=bills,
                     bill_count=2, explanation_count=4)
    approval = dict(shared, **FLAGS, approval_scope="explanation_content_only",
                    human_review_completed=True, content_approved=True, approved_source_file="v3.json",
                    approved_source_sha256="a"*64,
                    verified_input_files={"bill-144-source-policy-approval.json": "b"*64}, bill_numbers=[143, 144], bill_count=2,
                    explanation_count=4, normal_count=2, hard_count=2)
    def pair(obj):
        return obj, common.sha(common.encode(obj))
    policy = dict(shared, **FLAGS, approval_scope="shared_pdf_public_source_policy_only",
                  source_policy_approved=True, bill_144_existing_policy_retained=True,
                  privacy_hold_retained=True, direct_pdf_link_approved=False, restricted_pdf="001240080.pdf",
                  affected_bill_count=1, affected_bill_numbers=[143], approved_public_source_url=URL,
                  approved_public_source_label=LABEL,
                  verified_input_files={"v3.json": "a"*64, NAMES["content_approval"]:pair(approval)[1],
                                        "bill-144-source-policy-approval.json": "b"*64})
    data = {k: pair(obj) for k, obj in (
        ("candidate", candidate), ("content_approval", approval), ("source_policy", policy))}
    verification = dict(shared, **FLAGS, status="public_projection_verified",
                        internal_fields_excluded=True, approved_content_preserved=True,
                        restricted_pdf_references=0,
                        verification_counts=dict(official_titles=2, titles=4, summaries=4, bodies=4),
                        verified_input_files=dict({NAMES[k]: data[k][1] for k in NAMES},
                                                  **{"v3.json": "a"*64, "bill-144-source-policy-approval.json": "b"*64}))
    basics = dict(shared, session_id=sid, checked_at="2020-01-01T12:00:00+09:00",
                  valid_until="2099-01-01T00:00:00+09:00",
                  expected_before=dict(diet_sessions=1, bills=0, bill_contents=0,
                                       local_bill_metadata=0, bill_status_changes=0), records=meta)
    data.update(verification=pair(verification), basics=pair(basics))
    return data


def fixture_plan(data):
    basics, joined = planner.validate(data)
    rows = planner.payload(basics, joined)
    baseline = dict(rows={k: {} for k in common.TABLES}, schema={"fixture": True})
    baseline["rows"]["diet_sessions"][basics["session_id"]] = "before"
    return dict(rows=rows, baseline=baseline, target={"system_identifier": "123"}), basics


def fake_after(plan):
    b = plan["baseline"]
    state = copy.deepcopy(b)
    state["history"] = {str(uuid.uuid4()): x["id"] for x in plan["rows"]["bills"]}
    state["rows"]["bill_status_changes"].update(dict.fromkeys(state["history"], "new"))
    for table, field in (("bills", "bills_ok"), ("bill_contents", "contents_ok")):
        state[field] = len(plan["rows"][table])
        state["rows"][table].update({x["id"]: "new" for x in plan["rows"][table]})
    return state


class UnitTests(unittest.TestCase):
    def test_same_name_distinct_identity(self):
        plan, _ = fixture_plan(files())
        self.assertEqual(len({x["name"] for x in plan["rows"]["bills"]}), 1)
        self.assertEqual(len({x["slug"] for x in plan["rows"]["bills"]}), 2)
        self.assertEqual(len(plan["rows"]["bill_contents"]), 4)

    def test_bytes_pin_and_double_keys(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "input"
            path.write_bytes(b'{"n":1}')
            before = common.sha(path.read_bytes())
            path.write_bytes(b'{"n":2}')
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                common.load(path, before)
        for bad in (b'{"a":1,"a":2}', b'{"n":NaN}', b'{"n":1e999}', b'{"n":Infinity}'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                common.decode(bad)

    def test_wrong_session(self):
        data = files()
        data["basics"][0]["session_slug"] = "wrong"
        with self.assertRaisesRegex(ValueError, "session"):
            planner.validate(data)

    def test_wrong_environment(self):
        with patch.dict(os.environ, {"DOCKER_HOST": "tcp://127.0.0.1:1234"}):
            with self.assertRaisesRegex(ValueError, "Docker"):
                common.identify(dict(context="x", socket="/x", project="x",
                                     container_id="a"*64, system_identifier="1"))

    def test_remote_context_rejected_before_inspect(self):
        with patch.dict(os.environ, {}, clear=True), patch.object(common.Path, "is_socket", return_value=True):
            with patch.object(common, "command", return_value=b"ssh://example.invalid") as cmd:
                with self.assertRaisesRegex(ValueError, "endpoint"):
                    common.identify(dict(context="x", socket="/x", project="x",
                                         container_id="a"*64, system_identifier="1"))
                self.assertEqual(cmd.call_count, 1)

    def test_provenance_mismatch(self):
        data = files()
        data["verification"][0]["verified_input_files"][NAMES["candidate"]] = "0"*64
        with self.assertRaisesRegex(ValueError, "provenance"):
            planner.validate(data)

    def test_missing_explanation(self):
        data = files()
        data["candidate"][0]["bills"][0]["explanations"].pop()
        with self.assertRaisesRegex(ValueError, "levels"):
            planner.validate(data)

    def test_disallowed_pdf(self):
        for name in ("001240080.pdf", "001240172%2epdf"):
            data = files()
            data["candidate"][0]["bills"][0]["explanations"][0]["content"] += name
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "restricted PDF"):
                planner.validate(data)

    def test_privacy_policy_144(self):
        data = files()
        data["candidate"][0]["bills"][1]["source_url"] = "https://www.city.kitakyushu.lg.jp/files/001240173.pdf"
        with self.assertRaisesRegex(ValueError, "session source"):
            planner.validate(data)

    def test_internal_field(self):
        data = files()
        data["candidate"][0]["bills"][0]["source_text"] = "fixture"
        with self.assertRaisesRegex(ValueError, "JSON fields"):
            planner.validate(data)

    def test_no_assumed_status(self):
        for status in (None, "unknown", "decided"):
            data = files()
            data["basics"][0]["records"][0]["status"] = status
            with self.subTest(status=status), self.assertRaisesRegex(ValueError, "predecision"):
                planner.validate(data)

    def test_missing_basic_information(self):
        data = files()
        del data["basics"][0]["records"][0]["proposer"]
        with self.assertRaisesRegex(ValueError, "JSON fields"):
            planner.validate(data)

    def test_approval_bound_to_plan_basics_environment_and_backups(self):
        expected = {k: "original" for k in ("plan_sha256", "basics_sha256", "target",
                                            "backup_sha256", "restore_record_sha256")}
        approved = dict(expected, schema_version=1, scope="local_draft_insert_only",
                        operator_approved=True, production_authorized=False, automatic_publish=False)
        executor.authorize(approved, expected)
        for k in expected:
            with self.subTest(k=k), self.assertRaisesRegex(ValueError, "operator"):
                executor.authorize(dict(approved, **{k: "other"}), expected)

    def test_approval_rejects_integer_boolean(self):
        with self.assertRaises(ValueError):
            executor.authorize(dict(schema_version=1, scope="local_draft_insert_only", operator_approved=1, production_authorized=False, automatic_publish=False), {})

    def test_public_proposer_and_relative_link(self):
        for field in ("proposer", "content"):
            data = files()
            if field == "proposer":
                data["basics"][0]["records"][0][field] = "内部メモ"
            else:
                data["candidate"][0]["bills"][0]["explanations"][0][field] += "[資料](/private)"
            with self.assertRaises(ValueError):
                fixture_plan(data)

    def test_budget_link_preserved(self):
        bill = files()["candidate"][0]["bills"][0]
        budget = "https://www.city.kitakyushu.lg.jp/files/001111111.pdf#page=2"
        bill.update(number=161, source_url=budget)
        for explanation in bill["explanations"]:
            explanation["content"] = explanation["content"].replace(URL, budget)
        planner.check_public_row(bill, {"proposer": "市長"})

    def test_invalid_privacy_footer(self):
        bill = files()["candidate"][0]["bills"][1]
        bill["explanations"][0]["content"] = bill["explanations"][0]["content"].replace("会期情報", "根拠資料")
        with self.assertRaises(ValueError):
            planner.check_public_row(bill, {"proposer": "市長"})

    def test_baseline_during_attempt_is_pending(self):
        plan, _ = fixture_plan(files())
        self.assertEqual(verifier.outcome(plan, plan["baseline"]), "pending")

    def test_existing_rows_same_count_changed(self):
        plan, basics = fixture_plan(files())
        after = fake_after(plan)
        self.assertEqual(verifier.classify(plan, after), "verified")
        after["rows"]["diet_sessions"][basics["session_id"]] = "changed"
        self.assertEqual(verifier.classify(plan, after), "investigate")

    def test_partial_and_no_registered_rows(self):
        plan, _ = fixture_plan(files())
        self.assertEqual(verifier.classify(plan, plan["baseline"]), "not_registered")
        state = fake_after(plan)
        state["rows"]["bills"].pop(next(iter(state["rows"]["bills"])))
        self.assertEqual(verifier.classify(plan, state), "investigate")

    def test_sql_payload_is_hex_and_only_explicit_inserts(self):
        plan, basics = fixture_plan(files())
        value = "＇'; \\echo fixture"
        plan["rows"]["bill_contents"][0]["content"] += value
        statement = executor.transaction(plan, basics, commit=False)
        self.assertNotIn(value, statement)
        self.assertEqual(statement.count("INSERT INTO public."), 2)
        self.assertNotIn("COMMIT;", statement)
        self.assertTrue(statement.endswith("ROLLBACK;\n"))
        self.assertIn("s->'conflict'", statement)
        self.assertIn("LOCK TABLE", statement)

    def test_unknown_commit_keeps_exclusive_marker(self):
        plan, basics = fixture_plan(files())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp).resolve()
            with patch.object(executor, "sql", side_effect=RuntimeError("lost")) as sql:
                with self.assertRaisesRegex(RuntimeError, "COMMIT outcome unknown"):
                    executor.apply([], plan, basics, {}, path / "attempt", path / "result")
                self.assertTrue((path / "attempt").is_file())
                self.assertFalse((path / "result").exists())
                with self.assertRaises(FileExistsError):
                    executor.apply([], plan, basics, {}, path / "attempt", path / "result")
                sql.assert_called_once()


FIXTURE_SQL = """
CREATE TABLE diet_sessions (
 id uuid PRIMARY KEY, slug text UNIQUE, is_sample boolean, session_type text);
CREATE TABLE bills (
 id uuid PRIMARY KEY, slug text UNIQUE, name text, source_url text, bill_number text,
 diet_session_id uuid REFERENCES diet_sessions, proposer text, submitted_date timestamptz,
 status text, proposal_type text, originating_house text, is_sample boolean,
 publish_status text, published_at timestamptz, decision_date date, decision_result text,
 result_source_url text, knowledge_source text, use_knowledge_source_in_chat boolean,
 is_review_completed boolean, article_kind text, is_featured boolean,
 first_published_at timestamptz);
CREATE FUNCTION sync_submission() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN NEW.published_at := NEW.submitted_date; RETURN NEW; END; $$;
CREATE TRIGGER trigger_sync_bills_published_submitted BEFORE INSERT ON bills
 FOR EACH ROW EXECUTE FUNCTION sync_submission();
CREATE TABLE bill_contents (
 id uuid PRIMARY KEY, bill_id uuid REFERENCES bills, difficulty_level text,
 title text CHECK(title <> 'fixture_failure'), summary text, content text,
 UNIQUE(bill_id,difficulty_level));
CREATE TABLE local_bill_metadata (bill_id uuid PRIMARY KEY REFERENCES bills);
CREATE TABLE bill_status_changes (
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(), bill_id uuid REFERENCES bills,
 from_status text, to_status text);
CREATE FUNCTION record_status() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN INSERT INTO bill_status_changes(bill_id,to_status) VALUES (NEW.id,NEW.status);
RETURN NEW; END; $$;
CREATE TRIGGER record_bill_status_change AFTER INSERT ON bills
 FOR EACH ROW EXECUTE FUNCTION record_status();
"""


@unittest.skipUnless(os.environ.get("PREDECISION_TEST_IMAGE"),
                     "isolated PostgreSQL image not configured")
class IsolatedTests(unittest.TestCase):
    def setUp(self):
        require = common.require
        require(not any(os.environ.get(k) for k in ("DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG")),
                "Docker overrides are prohibited")
        ctx = common.command(["docker", "context", "show"]).decode().strip()
        endpoint = common.command(["docker", "context", "inspect", "--format",
                                   "{{.Endpoints.docker.Host}}", ctx]).decode().strip()
        require(endpoint.startswith("unix:///") and Path(endpoint[7:]).is_socket(), "local Docker only")
        self.docker = ["/Applications/Docker.app/Contents/Resources/bin/docker", "--host", endpoint]
        self.image = os.environ["PREDECISION_TEST_IMAGE"]
        require(self.image.startswith("sha256:") and len(self.image) == 71
                and all(c in "0123456789abcdef" for c in self.image[7:]), "locally pinned image ID required")
        name = "predecision-test-" + uuid.uuid4().hex
        script = executor.INIT.replace("-k /tmp", "-k /var/run/postgresql")
        ident = common.command(self.docker + [
            "run", "-d", "--rm", "--pull", "never", "--network", "none", "--name",
            name, "--user", "postgres", "--entrypoint", "sh", self.image, "-c", script,
        ]).decode().strip()

        require(len(ident) == 64 and all(c in "0123456789abcdef" for c in ident), "invalid test container")
        self.addCleanup(common.command, self.docker + ["stop", "--time", "5", ident])
        result = common.command(self.docker + ["inspect", "--format",
                                "{{.HostConfig.NetworkMode}} {{len .Mounts}} {{.Name}}", ident])
        require(result.decode().split() == ["none", "0", "/" + name], "test is not isolated")
        self.db = self.docker + ["exec", "-i", ident]
        for _ in range(30):
            try:
                common.sql(self.db, "SELECT 1;")
                break
            except RuntimeError:
                executor.time.sleep(1)
        self.plan, self.basics = fixture_plan(files())
        common.sql(self.db, FIXTURE_SQL + "INSERT INTO diet_sessions VALUES ('"
                   + self.basics["session_id"] + "','" + SESSION + "',false,'regular');")
        self.plan["target"] = dict(container_id=ident, system_identifier=common.sql(
            self.db, "SELECT system_identifier FROM pg_control_system();"))
        self.plan["baseline"] = common.read(self.db, common.snapshot_and_schema())

    def assert_baseline(self):
        self.assertEqual(common.read(self.db, common.snapshot_and_schema()), self.plan["baseline"])

    def test_failed_second_insert_rolls_back_bills_and_history(self):
        self.plan["rows"]["bill_contents"][1]["title"] = "fixture_failure"
        import subprocess
        result = subprocess.run(self.db + common.pg("psql") + ["-X", "-qAt", "-v", "ON_ERROR_STOP=1"],
                                input=executor.transaction(self.plan, self.basics, commit=True),
                                capture_output=True, text=True, timeout=30, env=common.clean_env())
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("bill_contents_title_check", result.stderr)
        self.assert_baseline()

    def test_collision_and_atomic_success(self):
        common.sql(self.db, executor.transaction(self.plan, self.basics, commit=False))
        self.assert_baseline()
        statement = executor.transaction(self.plan, self.basics, commit=True)
        common.sql(self.db, statement)
        result = common.read(self.db, verifier.after_query(self.plan))
        self.assertEqual(verifier.classify(self.plan, result), "verified")
        with self.assertRaises(RuntimeError):
            common.sql(self.db, statement)
        self.assertEqual(common.read(self.db, verifier.after_query(self.plan)), result)

    def test_synced_submission_requires_exact_instant(self):
        common.sql(self.db, executor.transaction(self.plan, self.basics, commit=True))
        self.assertEqual(common.read(self.db, verifier.after_query(self.plan))["bills_ok"], 2)
        for field in ("submitted_date", "published_at", "first_published_at"):
            with self.subTest(field=field):
                # Roll back each isolated mutation to exercise the fields independently.
                query = ("BEGIN;" + common.SETTINGS + "UPDATE bills SET " + field +
                         "=submitted_date + interval '1 second'; SELECT (" +
                         verifier.after_query(self.plan) + ")->>'bills_ok'; ROLLBACK;")
                self.assertEqual(common.sql(self.db, query), "0")

    def test_pending_while_commit_is_waiting(self):
        import subprocess
        session = subprocess.Popen(self.db + common.pg("psql") + ["-X", "-qAt", "-v", "ON_ERROR_STOP=1"],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                   env=common.clean_env(), text=True)
        try:
            statement = executor.transaction(self.plan, self.basics, commit=True)
            session.stdin.write(statement.removesuffix("COMMIT;\n") + "SELECT 'ready';\n")
            session.stdin.flush()
            import select
            self.assertTrue(select.select([session.stdout], [], [], 20)[0])
            self.assertEqual(session.stdout.readline().strip(), "ready")
            self.assertEqual(verifier.outcome(self.plan, common.read(self.db, verifier.after_query(self.plan))), "pending")
            session.communicate("COMMIT;\n", timeout=20)
            self.assertEqual(session.returncode, 0)
        finally:
            session.kill()
            session.communicate()

    def test_existing_row_modified_by_trigger_rolls_back(self):
        import subprocess
        common.sql(self.db, "CREATE FUNCTION fixture_mutation() RETURNS trigger LANGUAGE plpgsql AS $$ "
                   "BEGIN UPDATE diet_sessions SET slug='changed'; RETURN NEW; END; $$; "
                   "CREATE TRIGGER fixture_mutation AFTER INSERT ON bills FOR EACH ROW EXECUTE FUNCTION fixture_mutation();")
        self.plan["baseline"] = common.read(self.db, common.snapshot_and_schema())
        result = subprocess.run(self.db + common.pg("psql") + ["-X", "-qAt", "-v", "ON_ERROR_STOP=1"],
                                input=executor.transaction(self.plan, self.basics, commit=True),
                                capture_output=True, text=True, timeout=30, env=common.clean_env())
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("existing row changed", result.stderr)
        self.assert_baseline()

    def test_approval_expires_while_waiting_for_db_lock(self):
        import select
        import subprocess
        import time

        psql = self.db + common.pg("psql") + ["-X", "-qAt", "-v", "ON_ERROR_STOP=1"]
        options = dict(stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       text=True, env=common.clean_env())
        with subprocess.Popen(psql, **options) as holder:
            try:
                holder.stdin.write("BEGIN; LOCK TABLE public.bills IN SHARE ROW EXCLUSIVE MODE; "
                                   "SELECT clock_timestamp() + interval '3 seconds';\n")
                holder.stdin.flush()
                self.assertTrue(select.select([holder.stdout], [], [], 10)[0])
                deadline = holder.stdout.readline().strip()
                self.assertTrue(deadline)
                basics = dict(self.basics, approval_expires_at=deadline)
                statement = executor.transaction(self.plan, basics, commit=True)
                with subprocess.Popen(psql, **options) as writer:
                    try:
                        writer.stdin.write("SET application_name='fixture_approval_wait';\n" + statement)
                        writer.stdin.flush()
                        # Observe a real lock wait before expiry, using the server clock.
                        until = time.monotonic() + 3
                        timestamp = common.literal(deadline) + " #>> '{}'"
                        while time.monotonic() < until:
                            waiting = common.sql(self.db, "SELECT EXISTS(SELECT FROM pg_stat_activity "
                                "WHERE application_name='fixture_approval_wait' AND wait_event_type='Lock') "
                                "AND clock_timestamp() < (" + timestamp + ")::timestamptz;")
                            if waiting == "t":
                                break
                        else:
                            self.fail("did not observe lock wait before expiration")
                        holder.communicate("SELECT pg_sleep(GREATEST(0,extract(epoch FROM ((" +
                                           timestamp + ")::timestamptz-clock_timestamp())))); COMMIT;\n",
                                           timeout=8)
                        self.assertEqual(holder.returncode, 0)
                        _, error = writer.communicate(timeout=8)
                        self.assertNotEqual(writer.returncode, 0)
                        self.assertIn("precondition failed", error)
                        self.assertNotIn("lock timeout", error)
                    finally:
                        writer.kill()
            finally:
                holder.kill()
        self.assert_baseline()

    def test_number_collision_with_another_slug(self):
        common.sql(self.db, "INSERT INTO bills(id,slug,bill_number,diet_session_id) VALUES "
                   "(gen_random_uuid(),'different','議案第143号','" + self.basics["session_id"] + "')")
        state = common.read(self.db, planner.selection(self.basics, self.plan["rows"]))
        self.assertTrue(state["conflict"])

    def test_archive_restore_in_separate_container(self):
        self.plan["baseline"], self.plan["restore_defaults"] = common.read_restore_snapshot(
            self.db, common.snapshot_and_schema())
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory).resolve()
            archive, backup_record, restore_record = (directory / n for n in ("dump", "backup", "restore"))
            executor.backup(self.db, self.plan, "fixture", archive, backup_record)
            record, digest = common.load(backup_record)
            executor.restore(self.docker, self.image, self.plan, "fixture", archive,
                             record, digest, restore_record)
            self.assertEqual(common.load(restore_record)[0]["status"], "restore_verified")
            self.assert_baseline()


if __name__ == "__main__":
    unittest.main(verbosity=2)
