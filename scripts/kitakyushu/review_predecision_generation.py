"""議決前解説の構造を検証し、人間による内容承認待ちJSONを作る。"""

import argparse
import re
from pathlib import Path

from prepare_generation_requests import FIELDS
from prepare_predecision_generation import (
    add_source_arguments, canonical_sha, create_package, load, safe_flags, save_new, sha,
)
from validate_contents import compact, official_url, require


HEADING = "この議案をどう読み解けばよいのか"
# 保守的な字句検査。自由文の意味的正確性や未知の言い換えは保証しない。
PROHIBITED = re.compile(
    r"可決|否決|採択|成立|全会一致|賛成多数|議決日|議決結果|会派別賛否"
    r"|(?:賛成|反対)\s*\d+\s*(?:会派|人|票)"
    r"|(?:同意|認定|承認)(?:され(?:た|ました|ている|ています)|済み|となっ|です|した)"
    r"|(?:実施|施行|執行)(?:済み|されました|された|されています|した)"
    r"|(?:全|各)会派.{0,10}(?:賛成|反対)"
    r"|(?:原本|原文|全文).{0,20}(?:確認済み|確認しました|確認した|確認され)"
)


def check_text(response, request):
    body = response["body"]
    headings = re.findall(r"(?m)^##[ \t]+(.+?)[ \t]*$", body)
    require(headings.count(HEADING) == 1, "読み解き方の見出しの欠落・重複")
    require(not re.search(r"(?m)^\s*#{1,6}\s*(公式資料|出典|議決|会派別)", body),
            "プログラム管理欄の混入")
    text = "\n".join([response[k] for k in ("title", "summary", "body")]
                     + response["unconfirmed_points"])
    require(not re.search(r"https?://|www\.", text, flags=re.I), "本文等へのURL混入")
    normalized = compact(text)
    require(not PROHIBITED.search(normalized), "議決結果または未確認情報の断定を示す表現")
    facts = request["input"]
    for facility in facts["target_facilities"] or []:
        require(compact(facility) in compact(body), "対象施設の記載不足")
    for facility in facts["excluded_facilities"]:
        # 市名・市立の有無による単純な表記揺れも対象とする。
        alias = re.sub(r"^北九州市(?:立)?", "", compact(facility))
        if any(alias in compact(own) for own in facts["target_facilities"] or []):
            continue
        require(alias not in normalized, "別議案の対象施設が混入")
    if facts["budget_hierarchy"]:
        require("自動車運送事業費" in normalized and "営業費用" in normalized,
                "親費目・内訳の記載不足")
        relation = re.search(
            r"営業費用(?:は|が)(?:自動車運送事業費の)(?:内訳|一部|内数)(?:です|である|。)"
            r"|自動車運送事業費の(?:内訳|一部|内数)(?:である|に当たる|にあたる)?営業費用",
            normalized,
        )
        require(relation is not None, "自動車運送事業費と営業費用の階層関係が不明")
        require(not re.search(r"営業費用は自動車運送事業費の(?:内訳|一部|内数)では(?:ない|ありません)",
                              normalized), "費目の階層関係を否定する表現")
        require(not re.search(r"(?:合計|合わせて|あわせて)5[,.]?000万円(?:です|となる|となります|の増額です)",
                              normalized), "増額の二重計上を示す表現")


def create_review(package_path, approval_path, input_path, response_path,
                  package_sha256, approval_sha256):
    manual = load(input_path)
    require(isinstance(manual, dict), "生成用JSONの型不正")
    numbers = manual.get("target_numbers")
    rebuilt = create_package(package_path, approval_path, numbers,
                             package_sha256, approval_sha256)
    # ハッシュを生成用JSON自身から信用しない。出典・指示・フラグを全て再構築する。
    require(canonical_sha(manual) == canonical_sha(rebuilt),
            "生成用JSONが承認済みデータ・現行コードと一致しない")
    response = load(response_path)
    require(isinstance(response, dict) and set(response) == {"responses"}
            and isinstance(response["responses"], list), "応答JSONの構造不正")
    requests = {(r["slug"], r["difficulty_level"]): r for r in rebuilt["requests"]}
    assembled = {}
    for item in response["responses"]:
        require(isinstance(item, dict) and set(item) == FIELDS, "必須項目の欠落または余分な項目")
        for field in ("slug", "difficulty_level", "title", "summary", "body"):
            require(isinstance(item[field], str) and item[field].strip(), "文字列の型・空欄不正: " + field)
        key = (item["slug"], item["difficulty_level"])
        require(key in requests, "対象外の議案番号・解説区分")
        require(key not in assembled, "解説の重複")
        request = requests[key]
        for field in ("evidence_urls", "unconfirmed_points"):
            require(isinstance(item[field], list) and bool(item[field])
                    and all(isinstance(v, str) and v.strip() for v in item[field]),
                    "配列の型・空欄不正: " + field)
            require(len(item[field]) == len(set(item[field])), "配列の重複: " + field)
        permitted = request["input"]["allowed_source_urls"]
        require(all(official_url(url) and url in permitted for url in item["evidence_urls"]),
                "承認済み候補にない出典URL")
        check_text(item, request)
        urls = list(dict.fromkeys([request["input"]["source_url"]] + item["evidence_urls"]))
        references = [{"label": f"確認できた公式資料 {i}", "url": url}
                      for i, url in enumerate(urls, 1)]
        content = item["body"].strip() + "\n\n## 公式資料\n\n" + "\n".join(
            f"- [{ref['label']}]({ref['url']})" for ref in references)
        assembled[key] = {
            "slug": key[0], "difficulty_level": key[1],
            "title": item["title"], "summary": item["summary"], "content": content,
            "evidence_references": references, "unconfirmed_points": item["unconfirmed_points"],
            "decision_date": None, "decision_result": None, "votes": None,
            "full_text_review_completed": False, "review_status": "pending_human_review",
            "human_review_completed": False, "approved_for_database_import": False,
            "database_import_authorized": False, "automatic_publish": False,
        }
        safe_flags(assembled[key])
    require(set(assembled) == set(requests), "解説の件数不足・通常版/詳細版の欠落")
    return {
        "schema_version": 1, "workflow": "manual_chatgpt_predecision",
        "status": "pending_human_review", "target_numbers": numbers,
        "source_sha256": package_sha256, "approval_sha256": approval_sha256,
        "input_sha256": sha(input_path), "response_sha256": sha(response_path),
        "reviewer_sha256": sha(Path(__file__)),
        "structural_validation": [{"slug": key[0], "difficulty_level": key[1],
            "status": "structural_checks_passed", "semantic_review_required": True}
            for key in sorted(assembled)],
        "records": [assembled[key] for key in sorted(assembled)],
        "semantic_review_required": True, "human_review_completed": False,
        "api_send_authorized": False, "database_import_authorized": False,
        "production_authorized": False, "automatic_publish": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_source_arguments(parser)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--response", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        report = create_review(args.package, args.approval, args.input, args.response,
                               args.package_sha256, args.approval_sha256)
        save_new(args.output, report)
    except (ValueError, OSError, TypeError, KeyError) as error:
        parser.exit(1, str(error) + "\n")
    print(f"構造検証: {len(report['records'])}件OK。人間による内容承認待ち。")


if __name__ == "__main__":
    main()
