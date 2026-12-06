from pathlib import Path
from datetime import datetime
import subprocess, hashlib, json, sys, copy

sys.dont_write_bytecode = True

from import_manual_generation import local_database, psql
from prepare_manual_generation import create_manual_package

v = Path.home() / "Documents/miraigikai-data/2026-09/verification"

def load(p):
    return json.loads(p.read_text(encoding="utf-8"))

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def save(p, data):
    with p.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

numbers = [int(x) for x in sys.argv[1:]]
assert numbers and len(numbers) == len(set(numbers))
assert all(81 <= n <= 106 for n in numbers)

slugs = {f"2026-09-{n}" for n in numbers}

pilot = load(v / "generation-pilot-20261204-150302-837313.json")
ep = v / "integrated-evidence-20261204-145733-303527.json"

source = pilot["integrated_source"]
expected = source["sha256"] if isinstance(source, dict) else pilot["integrated_source_sha256"]

assert sha(ep) == expected
assert pilot["automatic_publish"] is False
assert pilot["generation_authorized"] is False

evidence = {r["slug"]: r for r in load(ep)["records"]}
assert len(evidence) == 69

quoted = ",".join("'" + s + "'" for s in sorted(slugs))

db = local_database()

rows = json.loads(psql(db, """
BEGIN READ ONLY;
SELECT jsonb_agg(to_jsonb(q) ORDER BY q.slug)
FROM (
    SELECT b.slug, b.name, b.proposer,
        b.publish_status, b.decision_date,
        b.decision_result, b.source_url,
        b.result_source_url, m.vote_symbols
    FROM public.bills b
    JOIN public.local_bill_metadata m ON m.bill_id = b.id
    WHERE b.slug IN (""" + quoted + """)
    AND b.is_sample = false
    AND b.publish_status = 'draft'
    AND (SELECT count(*) FROM public.bill_contents c
         WHERE c.bill_id = b.id) = 1
    AND EXISTS (SELECT 1 FROM public.bill_contents c
        WHERE c.bill_id = b.id AND c.difficulty_level = 'normal')
) q;
COMMIT;
"""))

assert rows and {r["slug"] for r in rows} == slugs
assert len(rows) == len(slugs)

example = next(r for r in pilot["records"] if r["slug"] == "2026-09-80")
package = copy.deepcopy(pilot)
package["records"] = []
package["created_at"] = datetime.now().astimezone().isoformat()

for metadata in rows:
    slug = metadata["slug"]
    e = evidence[slug]

    assert e["official_title"] == metadata["name"]
    assert e["original_source_still_unverified"] is False
    assert e["source_kind"] == "body"
    assert not e.get("petition_evidence")
    assert e["financial_evidence"]
    assert set(metadata) == set(example["metadata"])

    for f in e["financial_evidence"]:
        assert f["review_status"] == "verified_for_listed_fields"
        print(slug, json.dumps(f["approved_values"], ensure_ascii=False))

    record = copy.deepcopy(example)
    record.update(slug=slug, metadata=metadata, source_evidence=e,
        original_source_available=True, source_review_completed=False,
        generation_authorized=False, automatic_publish=False)

    package["records"].append(record)

stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
pp = v / ("generation-pilot-batch-" + stamp + ".json")
ip = v / ("manual-chatgpt-input-batch-" + stamp + ".json")

save(pp, package)

print("根拠資料:", pp)
print("SHA-256:", sha(pp))
print("根拠資料パッケージ: OK")

manual = create_manual_package(pp, slugs)

assert len(manual["requests"]) == len(slugs) * 2
assert manual["api_send_authorized"] is False
assert manual["database_import_authorized"] is False
assert manual["automatic_publish"] is False

save(ip, manual)
assert load(ip) == manual

print("生成対象:", len(slugs), "議案", len(manual["requests"]), "解説")
print("生成指示:", ip)
print("SHA-256:", sha(ip))
print("生成指示JSON: OK")
print("DB書き込み・外部AI通信・公開: なし")

subprocess.run(["open", "-R", str(ip)], check=True)
