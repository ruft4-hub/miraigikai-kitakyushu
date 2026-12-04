import argparse
import json
from collections import Counter
from pathlib import Path

FIELDS = [
    "slug", "name", "bill_number",
    "diet_session_id", "proposal_type",
    "originating_house", "status",
    "decision_date", "decision_result",
    "source_url", "result_source_url",
    "proposer", "publish_status",
    "is_sample", "is_featured",
    "is_review_completed",
    "use_knowledge_source_in_chat",
]


def main():

    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    plan = json.loads(
        args.input.read_text(encoding="utf-8")
    )

    assert len(plan) == 69

    assert Counter(
        r["action"] for r in plan
    ) == Counter({
        "insert": 68,
        "preserve": 1,
    })

    assert len({
        r["bill"]["slug"] for r in plan
    }) == 69

    for r in plan:

        assert set(r["bill"]) == set(FIELDS)

        assert r["bill"]["publish_status"] == "draft"
        assert r["bill"]["is_sample"] is False
        assert r["bill"]["status"] == "decided"

        assert r["bill"]["diet_session_id"] == (
            "7df21f53-dbe5-4940-b74e-b1460644c865"
        )

        votes = r["metadata"]["votes"]

        assert len(votes) == 8
        assert set(votes.values()) <= {
            "○", "×", "△", "―"
        }

    preserved = [
        r for r in plan
        if r["action"] == "preserve"
    ]

    assert preserved[0]["bill"]["slug"] == "2026-09-114"

    assert Counter(
        r["metadata"]["source_kind"]
        for r in plan
    ) == Counter({
        "body": 52,
        "html_body": 12,
        "minutes_explanation": 4,
        "minutes_result": 1,
    })

    assert Counter(
        symbol
        for r in plan
        for symbol in r["metadata"]["votes"].values()
    ) == Counter({
        "○": 516,
        "×": 35,
        "△": 1,
    })

    payload = json.dumps(
        plan, ensure_ascii=False
    )

    assert "$import_payload$" not in payload

    fields = ", ".join(FIELDS)

    sql = f"""
BEGIN;

SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '60s';

LOCK TABLE
    public.diet_sessions,
    public.bills,
    public.local_bill_metadata
IN SHARE ROW EXCLUSIVE MODE;

CREATE TEMP TABLE import_rows
ON COMMIT DROP AS
SELECT
    p.value->>'action' AS action,
    p.value->'metadata' AS meta,
    b.*
FROM jsonb_array_elements(
    $import_payload${payload}$import_payload$::jsonb
) AS p(value)
CROSS JOIN LATERAL jsonb_populate_record(
    NULL::public.bills,
    p.value->'bill'
) AS b;

DO $guard$
BEGIN

    IF NOT EXISTS (
        SELECT 1
        FROM public.diet_sessions
        WHERE id =
            '7df21f53-dbe5-4940-b74e-b1460644c865'
        AND slug = '2026-09-regular'
        AND NOT is_sample
    ) THEN
        RAISE EXCEPTION '会期の不一致';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM public.bills b
        JOIN import_rows i ON b.slug = i.slug
        WHERE i.action = 'insert'
    ) THEN
        RAISE EXCEPTION '新規議案のSlug衝突';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM public.bills b
        JOIN import_rows i ON b.slug = i.slug
        WHERE i.action = 'preserve'
        AND b.id =
            '99d1c2ea-9d4f-4bfe-8e2d-254570895170'
        AND b.name = i.name
        AND b.bill_number = i.bill_number
        AND b.diet_session_id = i.diet_session_id
        AND b.status = i.status
        AND b.decision_date = i.decision_date
        AND b.decision_result = i.decision_result
        AND b.source_url = i.source_url
        AND b.result_source_url = i.result_source_url
        AND NOT b.is_sample
        AND b.publish_status = 'published'
    ) THEN
        RAISE EXCEPTION '既存議案の不一致';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM public.local_bill_metadata m
        JOIN public.bills b ON b.id = m.bill_id
        JOIN import_rows i ON b.slug = i.slug
    ) THEN
        RAISE EXCEPTION '補足情報の重複';
    END IF;

END
$guard$;

INSERT INTO public.bills (
    {fields}
)
SELECT
    {fields}
FROM import_rows
WHERE action = 'insert';

INSERT INTO public.local_bill_metadata (
    bill_id,
    source_section,
    source_number,
    source_kind,
    bill_title,
    result_title,
    vote_symbols
)
SELECT
    b.id,
    i.meta->>'section',
    (i.meta->>'number')::integer,
    i.meta->>'source_kind',
    i.meta->>'bill_title',
    i.meta->>'result_title',
    i.meta->'votes'
FROM import_rows i
JOIN public.bills b ON b.slug = i.slug;

DO $verify$
BEGIN

    IF (
        SELECT count(*)
        FROM public.bills b
        JOIN import_rows i ON b.slug = i.slug
        WHERE i.action = 'insert'
        AND b.publish_status = 'draft'
        AND NOT b.is_sample
    ) <> 68 THEN
        RAISE EXCEPTION '下書き登録件数の異常';
    END IF;

    IF (
        SELECT count(*)
        FROM public.local_bill_metadata m
        JOIN public.bills b ON b.id = m.bill_id
        JOIN import_rows i ON b.slug = i.slug
    ) <> 69 THEN
        RAISE EXCEPTION '補足情報件数の異常';
    END IF;

    IF (
        SELECT count(*)
        FROM public.local_bill_metadata m
        JOIN public.bills b ON b.id = m.bill_id
        JOIN import_rows i ON b.slug = i.slug
        CROSS JOIN LATERAL
            jsonb_object_keys(m.vote_symbols)
    ) <> 552 THEN
        RAISE EXCEPTION '賛否情報件数の異常';
    END IF;

END
$verify$;

SELECT '新規下書き議案', count(*)
FROM public.bills b
JOIN import_rows i ON b.slug = i.slug
WHERE i.action = 'insert';

SELECT '地方議会補足情報', count(*)
FROM public.local_bill_metadata m
JOIN public.bills b ON b.id = m.bill_id
JOIN import_rows i ON b.slug = i.slug;

ROLLBACK;
"""

    with args.output.open(
        "x", encoding="utf-8"
    ) as f:
        f.write(sql)

    print("登録対象: 69件")
    print("新規下書き: 68件")
    print("既存議案維持: 1件")
    print("補足情報: 69件")
    print("会派別賛否: 552件")
    print("実行方式: ROLLBACK")
    print("SQL保存先:", args.output)
    print("登録用SQL生成: OK")


if __name__ == "__main__":
    main()
