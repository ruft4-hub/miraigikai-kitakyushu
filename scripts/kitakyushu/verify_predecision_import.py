"""Independent read-only verification of a planned import."""

import argparse
from pathlib import Path

from plan_predecision_import import check_plan
from predecision_import_common import (
    CATALOG, TABLES, add_inputs, cli, identify, input_files, literal, load, read,
    require, save, snapshot,
)


def after_query(plan):
    q = literal(plan["rows"])
    # Compare the stored submission instant using the same column type as INSERT.
    # The transition trigger mirrors that instant into the legacy published_at field.
    sync_submission = any(
        trigger["name"] == "trigger_sync_bills_published_submitted"
        and trigger["relation"] in ("bills", "public.bills")
        and trigger["tgenabled"] in ("O", "A")
        for trigger in plan["baseline"]["schema"].get("triggers", [])
    )
    expected_publication = "expected.submitted_date" if sync_submission else "expected.published_at"
    return (
        "jsonb_build_object('rows'," + snapshot() + ",'schema'," + CATALOG
        + f""",'bills_ok',(SELECT count(*) FROM jsonb_array_elements({q}->'bills') x
            JOIN public.bills b ON b.id=(x->>'id')::uuid
            CROSS JOIN LATERAL jsonb_populate_record(NULL::public.bills, x) expected
            WHERE to_jsonb(b) @> (x - 'submitted_date' - 'published_at')
              AND b.submitted_date = expected.submitted_date
              AND b.published_at IS NOT DISTINCT FROM {expected_publication}
              AND b.first_published_at IS NULL),
        'contents_ok',(SELECT count(*) FROM jsonb_array_elements({q}->'bill_contents') x
            JOIN public.bill_contents c ON c.id=(x->>'id')::uuid WHERE to_jsonb(c) @> x),
        'history',(SELECT coalesce(jsonb_object_agg(h.id,h.bill_id),'{{}}')
            FROM public.bill_status_changes h
            JOIN jsonb_array_elements({q}->'bills') x ON h.bill_id=(x->>'id')::uuid
            WHERE h.from_status IS NULL AND h.to_status::text=x->>'status'))"""
    )


def classify(plan, result):
    baseline = plan["baseline"]
    if baseline["rows"] == result["rows"] and baseline["schema"] == result["schema"]:
        return "not_registered"
    if result["schema"] != baseline["schema"] or set(result["rows"]) != set(TABLES):
        return "investigate"
    payload = plan["rows"]
    expected = {t: set() for t in TABLES}
    expected["bills"] = {x["id"] for x in payload["bills"]}
    expected["bill_contents"] = {x["id"] for x in payload["bill_contents"]}
    expected["bill_status_changes"] = set(result["history"])
    if (result["bills_ok"] != len(expected["bills"])
            or result["contents_ok"] != len(expected["bill_contents"])
            or sorted(result["history"].values()) != sorted(expected["bills"])
            or expected["bill_status_changes"] & baseline["rows"]["bill_status_changes"].keys()):
        return "investigate"
    for table in TABLES:
        old, new = baseline["rows"][table], result["rows"][table]
        if (new.keys() - old.keys() != expected[table]
                or any(new.get(pk) != digest for pk, digest in old.items())):
            return "investigate"
    return "verified"


def outcome(plan, state):
    verdict = classify(plan, state)
    return "pending" if verdict == "not_registered" else verdict


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_inputs(parser)
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--plan-sha256", required=True)
    parser.add_argument("--attempt", required=True, type=Path)
    parser.add_argument("--attempt-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    for key in ("approval", "backup-record", "restore-record", "rehearsal"):
        parser.add_argument("--" + key, required=True, type=Path)
    args = parser.parse_args()
    files = input_files(args)
    plan, digest = load(args.plan, args.plan_sha256)
    check_plan(plan, files, require_fresh=False)
    attempt, attempt_sha = load(args.attempt, args.attempt_sha256)
    require(attempt.get("plan_sha256")==digest and attempt.get("target")==plan["target"]
            and attempt.get("status")=="commit_outcome_unknown_until_verified", "attempt record mismatch")
    from predecision_import_common import keys, encode, STATE, trusted_digest
    from execute_predecision_import import authorize, binding
    approval, ah = load(args.approval, attempt["approval_sha256"])
    trusted_digest("approved-" + ah + ".sha256", ah)
    backup, bh = load(args.backup_record, attempt["backup_record_sha256"])
    restore, rh = load(args.restore_record, attempt["restore_record_sha256"])
    rehearsal, hh = load(args.rehearsal, attempt["rehearsal_sha256"])
    expected = binding(plan, digest, backup, bh, rh)
    authorize(approval, dict(expected, approved_at=approval["approved_at"], expires_at=approval["expires_at"]))
    governance = dict(expected, approval_sha256=ah)
    require(encode(attempt) == encode(dict(governance, rehearsal_sha256=hh,
            status="commit_outcome_unknown_until_verified")), "invalid attempt")
    require(rehearsal == dict(governance, status="rehearsal_rolled_back")
            and backup == dict(status="backed_up", plan_sha256=digest, backup_sha256=expected["backup_sha256"],
                               target=plan["target"], code_sha256=expected["code_sha256"]), "invalid evidence")
    db, _, image = identify(plan["target"])
    require(restore == dict(status="restore_verified", plan_sha256=digest, target=plan["target"],
                            backup_sha256=expected["backup_sha256"], backup_record_sha256=bh,
                            isolated_image=image, code_sha256=expected["code_sha256"]), "invalid restore record")
    from predecision_import_common import STATE
    require(args.attempt.absolute() == STATE / (digest + ".apply-attempt.json"), "wrong attempt location")
    state = read(db, after_query(plan))
    verdict = outcome(plan, state)
    result = dict(schema_version=1, plan_sha256=digest, attempt_sha256=attempt_sha, status=verdict,
                  execution_evidence_verified=True, database_match=verdict == "verified",
                  counts={t: len(v) for t, v in state["rows"].items()},
                  existing_rows_verified=verdict in ("verified", "not_registered"),
                  registered_bill_ids=sorted(state["history"].values()) if verdict == "verified" else [],
                  registered_history_ids=sorted(state["history"]) if verdict == "verified" else [],
                  production_authorized=False, automatic_publish=False)
    print(verdict, save(args.output, result))
    if verdict != "verified":
        raise SystemExit(2)


if __name__ == "__main__":
    cli(main)
