import argparse
import hashlib
import json
import re
from pathlib import Path

from monitor_documents import official_pdf

def load(path):
    return json.loads(path.read_text(encoding="utf-8"))

def prepare_candidates(inspection, sources, pdf_dir):
    if inspection["human_review_completed"] is not False:
        raise ValueError("資料確認状態が不正です")

    for data in [inspection, sources]:
        if data["automatic_publish"] is not False:
            raise ValueError("自動公開は禁止です")

        if data["automatic_database_write"] is not False:
            raise ValueError("自動登録は禁止です")

    session = inspection["session_slug"]

    if not re.fullmatch(r"\d{4}-\d{2}-regular", session):
        raise ValueError("会期識別名が不正です")

    source_map = sources["documents"]
    candidates = []
    manual_queue = []
    seen = set()

    documents = inspection["documents"]

    if len({d["filename"] for d in documents}) != len(documents):
        raise ValueError("資料名の重複")

    if set(source_map) != {d["filename"] for d in documents}:
        raise ValueError("資料構成の不一致")

    for document in documents:
        filename = document["filename"]

        if Path(filename).name != filename:
            raise ValueError("資料名が不正です")

        source = source_map[filename]
        url = source["url"]

        if not official_pdf(url):
            raise ValueError("公式資料URLの異常")

        path = pdf_dir / filename

        digest = hashlib.sha256(
            path.read_bytes()
        ).hexdigest()

        if digest != document["sha256"] or digest != source["sha256"]:
            raise ValueError("資料ハッシュ不一致")

        status = document["status"]

        if status not in {
            "manual_review_required",
            "partial_text",
            "text_available"
        }:
            raise ValueError("資料状態が不正です")

        if status != "text_available":
            manual_queue.append({
                "filename": filename,
                "source_url": url,
                "reason": status
            })
            continue

        for item in document["bill_candidates"]:
            number = item["number"]
            page = item["pdf_page"]

            if not 1 <= page <= document["total_pages"]:
                raise ValueError("ページ番号異常")

            lines = item["following_lines"]

            title = re.sub(
                r"\s+", "", lines[0]
            ) if lines else ""

            if source["role"] != "supplementary-budget" or not re.fullmatch(
                r"令和\d+年度北九州市.+補正予算\(第\d+号\)",
                title
            ):
                manual_queue.append({
                    "filename": filename,
                    "source_url": url,
                    "number": number,
                    "pdf_page": page,
                    "reason": "title_review_required"
                })
                continue

            slug = session[:-8] + "-" + str(number)

            if slug in seen:
                raise ValueError("議案候補の重複")

            seen.add(slug)

            candidates.append({
                "session_slug": session,
                "slug": slug,
                "section": "長提出議案",
                "number": number,
                "title_candidate": title,
                "source_url": url + "#page=" + str(page),
                "source_sha256": digest,
                "submission_status": "unverified",
                "decision_date": None,
                "decision_result": None,
                "votes": None,
                "human_review_completed": False,
                "database_import_authorized": False,
                "automatic_publish": False
            })

    return {
        "schema_version": 1,
        "session_slug": session,
        "status": "pending_human_review",
        "candidates": sorted(
            candidates, key=lambda r: r["number"]
        ),
        "manual_review_queue": manual_queue,
        "session_coverage_complete": False,
        "automatic_database_write": False,
        "automatic_publish": False
    }

def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--inspection", type=Path, required=True)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--pdf-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)

    args = parser.parse_args()

    result = prepare_candidates(
        load(args.inspection),
        load(args.sources),
        args.pdf_dir
    )

    with args.output.open("x", encoding="utf-8") as f:
        json.dump(
            result, f,
            ensure_ascii=False, indent=2
        )

    for item in result["candidates"]:
        print(
            item["slug"], "|",
            item["title_candidate"]
        )

    print("議案候補:", len(result["candidates"]))
    print("手動確認対象:", len(result["manual_review_queue"]))
    print("保存先:", args.output)

if __name__ == "__main__":
    main()
