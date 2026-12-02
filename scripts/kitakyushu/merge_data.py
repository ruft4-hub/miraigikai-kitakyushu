import argparse
import json
import re
from collections import Counter
from pathlib import Path


SESSION_SLUG = "2026-09-regular"
SOURCE_URL = "https://www.city.kitakyushu.lg.jp/files/001227673.pdf"


def merge_data(bills, results):
    bill_map = {
        ("長提出議案", b["number"]): b
        for b in bills
    }

    result_keys = {
        (r["section"], r["number"])
        for r in results
    }

    if len(bill_map) != len(bills):
        raise ValueError("議案番号の重複")

    if len(result_keys) != len(results):
        raise ValueError("議決結果の識別情報の重複")

    if not bill_map.keys() <= result_keys:
        raise ValueError("対応する議決結果がありません")

    merged = []

    for result in results:
        key = (result["section"], result["number"])
        bill = bill_map.get(key)

        if bill:
            a = re.sub(r"について$", "", bill["title"])
            b = re.sub(r"\(第\d+号\)$", "", result["title"])

            if bill["title"] != result["title"]:
                if bill["pdf_page"] is not None or a != b:
                    raise ValueError(f"件名の不一致: {key}")

            page = bill["pdf_page"]
            source_url = f"{SOURCE_URL}#page={page}" if page else SOURCE_URL
            source_kind = "body" if page else "table_of_contents"

        else:
            source_url = None
            source_kind = "results_only"

        merged.append({
            "session_slug": SESSION_SLUG,
            "section": result["section"],
            "number": result["number"],
            "title": bill["title"] if bill else result["title"],
            "bill_title": bill["title"] if bill else None,
            "result_title": result["title"],
            "decision_date": result["decision_date"],
            "decision_result": result["result"],
            "votes": result["votes"],
            "source_url": source_url,
            "source_kind": source_kind,
            "decision_source_url": result["source_url"],
        })

    return merged


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("bills", type=Path)
    parser.add_argument("results", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    bills = json.loads(args.bills.read_text(encoding="utf-8"))
    results = json.loads(args.results.read_text(encoding="utf-8"))

    merged = merge_data(bills, results)

    counts = Counter(r["source_kind"] for r in merged)

    expected = {
        "body": 44,
        "table_of_contents": 8,
        "results_only": 17,
    }

    if len(merged) != 69 or counts != expected:
        raise ValueError("統合件数の不一致")

    if any(len(r["votes"]) != 8 for r in merged):
        raise ValueError("賛否情報の件数異常")

    args.output.parent.mkdir(parents=True, exist_ok=True)

    args.output.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8"
    )

    print("統合件数:", len(merged))
    print("情報源別:", dict(counts))
    print("賛否情報:", sum(len(r["votes"]) for r in merged))
    print("保存先:", args.output)


if __name__ == "__main__":
    main()
