import argparse
import json
from pathlib import Path
from datetime import date
from collections import Counter
from urllib.parse import urlsplit

SOURCE_LABELS = {
    "body": "議案本文PDF",
    "html_body": "意見書・決議の全文",
    "minutes_explanation": "会議録の議案説明",
    "minutes_result": "会議録の審議・議決関連情報",
}

ORIGINAL_KINDS = {
    "body", "html_body"
}


def japanese_date(value):

    d = date.fromisoformat(value)

    return f"{d.year}年{d.month}月{d.day}日"


def validate_url(value):

    url = urlsplit(value)

    assert url.scheme == "https"
    assert url.netloc == "www.city.kitakyushu.lg.jp"
    assert url.fragment

    return value


def prepare_content(record):

    bill = record["bill"]
    meta = record["metadata"]

    kind = meta["source_kind"]
    label = SOURCE_LABELS[kind]

    decision_date = japanese_date(
        bill["decision_date"]
    )

    result = bill["decision_result"]

    proposer = (
        bill["proposer"]
        or "未確認"
    )

    source_url = validate_url(
        bill["source_url"]
    )

    result_url = validate_url(
        bill["result_source_url"]
    )

    summary = (
        f"この案件は{decision_date}に"
        f"「{result}」となりました。"
    )

    sections = [
        "## 議決情報",
        summary,
        "## 基本情報",
        f"- 議案・陳情番号：{bill['bill_number']}",
        f"- 提案者・提出者：{proposer}",
        f"- 議決日：{decision_date}",
        f"- 議決結果：{result}",
        "## 公式資料",
        f"- [{label}]({source_url})",
        f"- [議決結果PDF]({result_url})",
        "## 掲載情報について",
        (
            "現在は確認済みの基本情報と"
            "議決結果を掲載しています。"
            "議案内容の解説は未作成です。"
        ),
    ]

    if kind not in ORIGINAL_KINDS:

        sections.append(
            "議案・陳情の原文は未確認です。"
            "参考資料として会議録を掲載しています。"
        )

    if kind == "minutes_result":

        sections.append(
            "会議録へのリンクは委員会審査に"
            "関する報告箇所です。"
            "最終的な議決結果は議決結果PDFで"
            "確認できます。"
        )

    return {
        "slug": bill["slug"],
        "action": record["action"],
        "source_kind": kind,
        "full_original_reference": (
            kind in ORIGINAL_KINDS
        ),
        "content_record": {
            "difficulty_level": "normal",
            "title": bill["name"],
            "summary": summary,
            "content": "\n\n".join(sections),
        },
        "publication_ready": False,
    }


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)

    args = parser.parse_args()

    plan = json.loads(
        args.input.read_text(encoding="utf-8")
    )

    records = [
        prepare_content(record)
        for record in plan
    ]

    assert len(records) == len({
        r["slug"] for r in records
    })

    actions = Counter(
        r["action"] for r in records
    )

    assert set(actions) <= {
        "insert", "preserve"
    }

    assert all(
        not r["publication_ready"]
        for r in records
    )

    with args.output.open(
        "x", encoding="utf-8"
    ) as f:
        json.dump(
            records, f,
            ensure_ascii=False,
            indent=2
        )
        f.write("\n")

    print("生成件数:", len(records))
    print("新規登録候補:", actions["insert"])
    print("既存コンテンツ維持対象:", actions["preserve"])

    print("原文参照先あり:", sum(
        r["full_original_reference"]
        for r in records
    ))

    print("原文未確認:", sum(
        not r["full_original_reference"]
        for r in records
    ))

    print("公開可能判定: 未実施")

    for kind in SOURCE_LABELS:

        example = next(
            r for r in records
            if r["source_kind"] == kind
        )

        print("\n---", kind, "---")
        print("Slug:", example["slug"])
        print(example["content_record"]["content"])

    print("\n保存先:", args.output)


if __name__ == "__main__":
    main()
