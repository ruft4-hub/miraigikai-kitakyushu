import argparse
import json
import re
from collections import Counter
from pathlib import Path


SESSION_SLUG = "2026-09-regular"
SOURCE_URL = "https://www.city.kitakyushu.lg.jp/files/001227673.pdf"


SUPPLEMENTARY_BUDGET_URL = "https://www.city.kitakyushu.lg.jp/files/001227681.pdf"


def get_additional_sources():
    city = "https://www.city.kitakyushu.lg.jp"
    minutes = city + "/files/001240664.pdf"
    mapping = {}

    mapping[("議員提出議案", 22)] = (
        "html_body",
        city + "/sigikai/g0401200.html#SUB1"
    )

    for number in range(23, 31):
        mapping[("議員提出議案", number)] = (
            "html_body",
            city + f"/sigikai/g0401201.html#SUB{number - 22}"
        )

    for number in range(32, 35):
        mapping[("議員提出議案", number)] = (
            "html_body",
            city + f"/sigikai/g0401202.html#SUB{number - 31}"
        )

    for number in [132, 133]:
        mapping[("長提出議案", number)] = (
            "minutes_explanation",
            minutes + "#page=12"
        )

    for number in [31, 35]:
        mapping[("議員提出議案", number)] = (
            "minutes_explanation",
            minutes + "#page=16"
        )

    mapping[("陳情", 102)] = (
        "minutes_result",
        minutes + "#page=36"
    )

    return mapping


def merge_data(bills, results, include_additional_sources=False):
    supplementary_numbers = {
        b["number"] for b in bills
        if b.get("source_document") == "supplementary-budget"
    }

    if supplementary_numbers and supplementary_numbers != set(range(124, 132)):
        raise ValueError("補正予算対象議案の不一致")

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

    additional_sources = (
        get_additional_sources()
        if include_additional_sources else {}
    )

    if include_additional_sources:
        missing_keys = result_keys - bill_map.keys()

        if missing_keys != additional_sources.keys():
            raise ValueError("追加資料対象の不一致")

    merged = []

    for result in results:
        key = (result["section"], result["number"])
        bill = bill_map.get(key)

        if bill:
            document = bill.get("source_document", "bills")

            if document not in {"bills", "supplementary-budget"}:
                raise ValueError(f"不明な資料区分: {document}")

            if document == "supplementary-budget" and not bill["pdf_page"]:
                raise ValueError(f"補正予算ページの欠落: {key}")

            a = re.sub(r"について$", "", bill["title"])
            b = re.sub(r"\(第\d+号\)$", "", result["title"])

            if bill["title"] != result["title"]:
                if a != b or (
                    bill["pdf_page"] is not None
                    and document != "supplementary-budget"
                ):
                    raise ValueError(f"件名の不一致: {key}")

            page = bill["pdf_page"]
            source_base = (
                SUPPLEMENTARY_BUDGET_URL
                if document == "supplementary-budget"
                else SOURCE_URL
            )

            source_url = f"{source_base}#page={page}" if page else source_base
            source_kind = "body" if page else "table_of_contents"

        elif key in additional_sources:
            source_kind, source_url = additional_sources[key]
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
    parser.add_argument(
        "--include-additional-sources",
        action="store_true",
        help="令和8年9月定例会の追加資料17件を統合する"
    )

    args = parser.parse_args()

    bills = json.loads(args.bills.read_text(encoding="utf-8"))
    results = json.loads(args.results.read_text(encoding="utf-8"))

    merged = merge_data(
        bills,
        results,
        include_additional_sources=args.include_additional_sources
    )

    counts = Counter(r["source_kind"] for r in merged)

    supplementary_count = sum(
        b.get("source_document") == "supplementary-budget"
        for b in bills
    )

    expected = Counter({
        "body": 44 + supplementary_count,
        "table_of_contents": 8 - supplementary_count,
        "results_only": 17,
    })

    if args.include_additional_sources:
        del expected["results_only"]
        expected.update({
            "html_body": 12,
            "minutes_explanation": 4,
            "minutes_result": 1,
        })

    expected = +expected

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
