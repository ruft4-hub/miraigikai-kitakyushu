import argparse
import json
import re
from collections import Counter
from pathlib import Path

PREFIXES = {
    "長提出議案": "",
    "議員提出議案": "member-",
    "陳情": "petition-",
}

PROPOSAL_TYPES = {
    "長提出議案": "mayor",
    "議員提出議案": "member",
    "陳情": None,
}

NUMBER_PREFIXES = {
    "長提出議案": "議案第",
    "議員提出議案": "議員提出議案第",
    "陳情": "陳情第",
}

VOTE_LABELS = {
    "○": "賛成",
    "×": "反対",
    "△": "賛否双方あり",
    "―": "欠席等により賛否表明なし",
}


def prepare_import(data, session_id):

    records = []

    for r in data:

        section = r["section"]
        number = r["number"]

        period = re.sub(
            r"-regular$", "", r["session_slug"]
        )

        slug = (
            period + "-"
            + PREFIXES[section]
            + str(number)
        )

        bill_number = (
            NUMBER_PREFIXES[section]
            + str(number) + "号"
        )

        bill = {
            "slug": slug,
            "name": r["title"],
            "bill_number": bill_number,
            "diet_session_id": session_id,
            "proposal_type": PROPOSAL_TYPES[section],
            "originating_house": None,
            "status": "decided",
            "decision_date": r["decision_date"],
            "decision_result": r["decision_result"],
            "source_url": r["source_url"],
            "result_source_url": r["decision_source_url"],
            "proposer": (
                "北九州市長 武内和久"
                if section == "長提出議案"
                else None
            ),
            "publish_status": "draft",
            "is_sample": False,
            "is_featured": False,
            "is_review_completed": False,
            "use_knowledge_source_in_chat": False,
        }

        metadata = {
            "session_slug": r["session_slug"],
            "section": section,
            "number": number,
            "source_kind": r["source_kind"],
            "bill_title": r["bill_title"],
            "result_title": r["result_title"],
            "votes": r["votes"],
            "vote_labels": {
                party: VOTE_LABELS[symbol]
                for party, symbol in r["votes"].items()
            },
        }

        records.append({
            "action": (
                "preserve"
                if slug == "2026-09-114"
                else "insert"
            ),
            "bill": bill,
            "metadata": metadata,
        })

    return records


def main():

    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--session-id", required=True)
    args = parser.parse_args()

    data = json.loads(
        args.input.read_text(encoding="utf-8")
    )

    records = prepare_import(
        data, args.session_id
    )

    assert len(records) == 69

    assert len({
        r["bill"]["slug"] for r in records
    }) == 69

    actions = Counter(
        r["action"] for r in records
    )

    assert actions == Counter({
        "insert": 68,
        "preserve": 1,
    })

    assert all(
        len(r["metadata"]["votes"]) == 8
        for r in records
    )

    assert sum(
        len(r["metadata"]["votes"])
        for r in records
    ) == 552

    args.output.parent.mkdir(
        parents=True, exist_ok=True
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

    print("登録準備件数:", len(records))
    print("新規登録予定:", actions["insert"])
    print("既存データ維持:", actions["preserve"])
    print("識別名の重複: なし")
    print("会派別賛否: 552件")
    print("提案者未確定:", sum(
        r["bill"]["proposer"] is None
        for r in records
    ))
    print("保存先:", args.output)
    print("登録準備データ生成: OK")


if __name__ == "__main__":
    main()
