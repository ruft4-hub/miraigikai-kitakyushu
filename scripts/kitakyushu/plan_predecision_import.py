"""Validate inputs and produce a read-only import plan."""

import argparse
from datetime import date, datetime, timezone
from html import unescape
import re
from urllib.parse import unquote, urlsplit
import uuid

from predecision_import_common import (
    FLAGS, PDF, TABLES, add_inputs, cli, encode, identify, input_files, keys, literal,
    default_index, load, nonempty, plan_code_hash, read_restore_snapshot, require, save, snapshot_and_schema, uuid_string,
)

BILL_FIELDS = ("id slug name source_url bill_number diet_session_id proposer submitted_date "
               "status proposal_type originating_house is_sample publish_status published_at "
               "decision_date decision_result result_source_url knowledge_source "
               "use_knowledge_source_in_chat is_review_completed article_kind is_featured")
CONTENT_FIELDS = "id bill_id difficulty_level title summary content"
URL = re.compile(r'https?://[^\s<>\[\]()"]+', re.I)


def official(url):
    if not isinstance(url, str):
        return False
    parsed = urlsplit(url)
    return (parsed.scheme == "https" and parsed.netloc == "www.city.kitakyushu.lg.jp"
            and re.fullmatch(r"/(?:sigikai/g[0-9]+\.html|files/[0-9]+\.pdf)", parsed.path)
            and not parsed.query
            and (not parsed.fragment or re.fullmatch(r"page=[1-9][0-9]*", parsed.fragment))
            and not PDF.search(url))


def utc(value):
    moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(moment.utcoffset() is not None, "timestamp must include timezone")
    return moment.astimezone(timezone.utc)


def validate(files, now=None, require_fresh=True):
    now = now or datetime.now(timezone.utc)
    candidate, verification, approval, policy, basics = [
        files[k][0] for k in ("candidate", "verification", "content_approval",
                             "source_policy", "basics")
    ]
    keys(candidate, "schema_version status session_slug bill_count explanation_count "
         "database_import_authorized production_authorized automatic_publish bills")
    keys(basics, "schema_version session_slug session_id checked_at valid_until expected_before records")
    for obj in (candidate, verification, approval, policy, basics):
        require(type(obj.get("schema_version")) is int and obj["schema_version"] == 1,
                "unsupported input schema")
    session = candidate["session_slug"]
    require(nonempty(session) and all(t["session_slug"] == session for t in
                                     (verification, approval, policy, basics)),
            "input session mismatch")
    require(uuid_string(basics["session_id"]), "invalid session ID")
    for obj in (candidate, verification, approval, policy):
        require(all(obj.get(k) is False for k in FLAGS), "unexpected authorization")
    refs = verification["verified_input_files"]
    for k, name in (("candidate", "public-projection-candidate-34.json"),
                    ("content_approval", "final-content-approval-v3.json"),
                    ("source_policy", "shared-pdf-source-policy-approval.json")):
        # Match by record role; accept alternate file names for later batches.
        if name not in refs:
            prefix = name.rsplit("-", 1)[0] if k != "source_policy" else name[:-5]
            matches = [n for n in refs if n.startswith(prefix) and n.endswith(".json")]
            require(len(matches) == 1, "missing provenance role")
            name = matches[0]
        require(refs[name] == files[k][1], "verification provenance mismatch")
    original = approval["approved_source_file"]
    privacy_record = "bill-144-source-policy-approval.json"
    require(refs.get(privacy_record) is not None
            and refs[privacy_record] == approval["verified_input_files"][privacy_record]
            == policy["verified_input_files"][privacy_record], "privacy provenance mismatch")
    require(refs.get(original) == approval["approved_source_sha256"]
            and policy["verified_input_files"].get(original) == approval["approved_source_sha256"],
            "approved content provenance mismatch")
    require(candidate["status"] == "public_projection_candidate"
            and verification["status"] == "public_projection_verified"
            and verification["internal_fields_excluded"] is True
            and verification["approved_content_preserved"] is True
            and type(verification["restricted_pdf_references"]) is int
            and verification["restricted_pdf_references"] == 0
            and approval["approval_scope"] == "explanation_content_only"
            and approval["human_review_completed"] is True and approval["content_approved"] is True
            and policy["approval_scope"] == "shared_pdf_public_source_policy_only"
            and policy["source_policy_approved"] is True
            and policy["bill_144_existing_policy_retained"] is True
            and policy["privacy_hold_retained"] is True
            and policy["direct_pdf_link_approved"] is False
            and policy["restricted_pdf"] == "001240080.pdf"
            and files["content_approval"][1] in policy["verified_input_files"].values(),
            "missing or incompatible approval")
    require(utc(basics["checked_at"]) <= now and utc(basics["checked_at"]) < utc(basics["valid_until"])
            and (not require_fresh or now < utc(basics["valid_until"])),
            "status confirmation expired or not yet valid")
    counts = basics["expected_before"]
    keys(counts, " ".join(TABLES))
    require(all(type(n) is int and n >= 0 for n in counts.values()), "invalid expected counts")
    basic_by_number = {}
    for item in basics["records"]:
        keys(item, "number slug bill_number proposer submitted_date status evidence_ref")
        number = item["number"]
        require(type(number) is int and number > 0 and number not in basic_by_number,
                "duplicate or invalid basic bill number")
        require(item["bill_number"] == f"議案第{number}号" and nonempty(item["proposer"])
                and nonempty(item["evidence_ref"])
                and date.fromisoformat(item["submitted_date"]).isoformat() == item["submitted_date"]
                and date.fromisoformat(item["submitted_date"]) <= utc(basics["checked_at"]).date()
                and item["status"] in ("introduced", "deliberating"),
                "invalid or non-predecision basic information")
        basic_by_number[number] = item
    numbers, slugs = set(), set()
    joined = []
    affected = policy["affected_bill_numbers"]
    require(isinstance(affected, list) and all(type(n) is int for n in affected)
            and len(set(affected)) == len(affected) == policy["affected_bill_count"],
            "invalid source policy scope")
    session_url, session_label = policy["approved_public_source_url"], policy["approved_public_source_label"]
    require(official(session_url) and urlsplit(session_url).path.startswith("/sigikai/")
            and session_label == "会期情報（北九州市議会）", "invalid session source")
    serialized = encode(candidate).decode()
    for _ in range(3):
        serialized = unescape(unquote(serialized))
    require(not PDF.search(serialized), "restricted PDF in candidate")
    for bill in candidate["bills"]:
        keys(bill, "number slug name source_url source_label explanations")
        n, slug = bill["number"], bill["slug"]
        item = basic_by_number.get(n) if type(n) is int else None
        require(item is not None and n not in numbers and nonempty(slug)
                and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug)
                and slug == item["slug"] and slug not in slugs
                and nonempty(bill["name"]) and official(bill["source_url"]),
                "invalid, unmatched or duplicate bill")
        numbers.add(n)
        slugs.add(slug)
        if n in affected or n == 144:
            require(bill["source_url"] == session_url and bill["source_label"] == session_label,
                    "session source policy mismatch")
        else:
            require(bill["source_label"] in ("議案の公式資料", session_label),
                    "unapproved source label")
        levels = []
        for e in bill["explanations"]:
            keys(e, "difficulty_level title summary content")
            require(all(nonempty(e[k]) for k in ("title", "summary", "content"))
                    and not URL.search(e["title"] + e["summary"])
                    and set(URL.findall(e["content"])) == {bill["source_url"]},
                    "unexpected explanation source or empty text")
            levels.append(e["difficulty_level"])
        require(sorted(levels) == ["hard", "normal"], "both explanation levels required")
        joined.append((bill, item))
    total = len(numbers)
    require(total > 0 and numbers == set(basic_by_number) == set(approval["bill_numbers"])
            and set(affected) <= numbers and total == candidate["bill_count"] == approval["bill_count"]
            and 2 * total == candidate["explanation_count"] == approval["explanation_count"]
            and total == approval["normal_count"] == approval["hard_count"]
            and verification["verification_counts"]["official_titles"] == total
            and all(verification["verification_counts"][k] == 2 * total
                    for k in ("titles", "summaries", "bodies")),
            "batch coverage discrepancy")
    return basics, joined


def check_public_row(bill, meta):
    require(meta["proposer"] in ("北九州市長", "市長", "北九州市長 武内和久"), "unconfirmed public mayor label")
    for explanation in bill["explanations"]:
        body = explanation["content"]
        if bill["number"] == 144:
            footer = "## 会期情報（北九州市議会）"
            require(body.rstrip().endswith("](" + bill["source_url"] + ")")
                    and re.search(r"(?:^|\n)" + re.escape(footer) + r"\n\n- \[北九州市議会・[^\]\n]+定例会\]\(" + re.escape(bill["source_url"]) + r"\)\Z", body.rstrip()), "invalid session source block")
        texts = [bill["name"], meta["proposer"], explanation["title"], explanation["summary"], body]
        for value in texts:
            urls = URL.findall(value)
            require(all(url == bill["source_url"] for url in urls), "unexpected public URL")
            stripped = re.sub(r"\[[^\]\n]+\]\(" + re.escape(bill["source_url"]) + r"\)", "", value)
            require(not re.search(r"\]\s*[\[(]|^\s*\[[^\]]+\]:|<[/!a-zA-Z]|unconfirmed_points|source_context|evidence_references|sha256", stripped, re.I | re.M)
                    and not PDF.search(unquote(unescape(value))), "unexpected public markup or internal field")


def payload(basics, joined, ids=None):
    bills, contents, labels = [], [], {}
    for b, meta in sorted(joined, key=lambda pair: pair[0]["number"]):
        check_public_row(b, meta)
        ident = str(uuid.uuid4()) if ids is None else ids[b["slug"]]["bill"]
        require(uuid_string(ident), "invalid planned bill UUID")
        bills.append(dict(id=ident, **{k: b[k] for k in ("slug", "name", "source_url")},
                          **{k: meta[k] for k in ("bill_number", "proposer", "submitted_date", "status")},
                          diet_session_id=basics["session_id"], proposal_type="mayor",
                          originating_house=None, is_sample=False, publish_status="draft",
                          published_at=None, decision_date=None, decision_result=None,
                          result_source_url=None, knowledge_source=None, use_knowledge_source_in_chat=False,
                          is_review_completed=False, article_kind="standard", is_featured=False))
        labels[b["slug"]] = b["source_label"]
        for e in sorted(b["explanations"], key=lambda x: x["difficulty_level"]):
            cid = str(uuid.uuid4()) if ids is None else ids[b["slug"]][e["difficulty_level"]]
            require(uuid_string(cid), "invalid planned content UUID")
            contents.append(dict(id=cid, bill_id=ident, **e))
    require(len({x["id"] for x in bills + contents}) == len(bills + contents), "duplicate planned UUID")
    return dict(bills=bills, bill_contents=contents, source_labels=labels)


def selection(basics, rows):
    q = literal(dict(session_id=basics["session_id"], slug=basics["session_slug"], bills=rows["bills"]))
    return ("jsonb_build_object('baseline'," + snapshot_and_schema() + ","
            "'session_ok',(SELECT count(*)=1 FROM public.diet_sessions WHERE "
            f"id=({q}->>'session_id')::uuid AND slug={q}->>'slug' AND NOT is_sample AND session_type='regular'),"
            "'conflict', EXISTS(SELECT 1 FROM public.bills b, "
            f"jsonb_array_elements({q}->'bills') x WHERE b.slug=x->>'slug' "
            "OR (b.diet_session_id=(x->>'diet_session_id')::uuid "
            "AND regexp_replace(translate(b.bill_number,'０１２３４５６７８９','0123456789'),"
            "'[[:space:]　]+','','g')=x->>'bill_number')))")


def validate_baseline(baseline, basics):
    require({k: len(v) for k, v in baseline["rows"].items()} == basics["expected_before"],
            "starting row counts differ")
    require(any(t["relation"].split(".")[-1] == "bills" and "AFTER INSERT" in t["definition"] and t["name"] == "record_bill_status_change" and t["tgenabled"] in ("O", "A")
                for t in baseline["schema"]["triggers"]), "required status trigger unavailable")
    require(any("CREATE UNIQUE INDEX" in x["indexdef"] and "(slug)" in x["indexdef"]
                and x["tablename"] == "bills" for x in baseline["schema"]["indexes"]),
            "required slug index unavailable")


def check_plan(plan, files, require_fresh=True):
    basics, joined = validate(files, require_fresh=require_fresh)
    keys(plan, "schema_version inputs target session rows baseline restore_defaults code_sha256")
    require(plan["schema_version"] == 1
            and plan["code_sha256"] == plan_code_hash()
            and plan["inputs"] == {k: v[1] for k, v in files.items()}
            and plan["session"] == {"id": basics["session_id"], "slug": basics["session_slug"]},
            "plan inputs or session mismatch")
    ids = {b["slug"]: {"bill": b["id"]} for b in plan["rows"]["bills"]}
    by_id = {v["bill"]: v for v in ids.values()}
    for e in plan["rows"]["bill_contents"]:
        by_id[e["bill_id"]][e["difficulty_level"]] = e["id"]
    require(payload(basics, joined, ids) == plan["rows"], "plan payload discrepancy")
    validate_baseline(plan["baseline"], basics)
    default_index(plan["baseline"]["schema"]["columns"], plan["restore_defaults"])
    return basics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_inputs(parser)
    parser.add_argument("--target", required=True)
    parser.add_argument("--target-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    files = input_files(args)
    basics, joined = validate(files)
    target, _ = load(args.target, args.target_sha256)
    db, _, _ = identify(target)
    rows = payload(basics, joined)
    state, defaults = read_restore_snapshot(db, selection(basics, rows))
    default_index(state["baseline"]["schema"]["columns"], defaults)
    require(state["session_ok"] and not state["conflict"], "wrong session or existing bill collision")
    validate_baseline(state["baseline"], basics)
    plan = dict(schema_version=1, inputs={k: v[1] for k, v in files.items()}, target=target,
                session={"id": basics["session_id"], "slug": basics["session_slug"]},
                rows=rows, baseline=state["baseline"], restore_defaults=defaults, code_sha256=plan_code_hash())
    print(save(args.output, plan))


if __name__ == "__main__":
    cli(main)
