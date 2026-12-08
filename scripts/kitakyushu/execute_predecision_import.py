"""Backup, isolated restoration, rollback rehearsal and authorized INSERT."""

import argparse
import hashlib
import os
import stat
import time
import uuid
from pathlib import Path

from datetime import datetime, timezone
from predecision_import_common import STATE, trusted_digest, encode
from plan_predecision_import import utc, BILL_FIELDS, CONTENT_FIELDS, check_plan, selection
from predecision_import_common import (
    SETTINGS, TABLES, default_index, read_restore_snapshot, add_inputs, cli, command, identify, input_files, keys,
    literal, load, pg, plan_code_hash, private_open, private_parent, read, require, save, sha, snapshot_and_schema, sql,
)
from verify_predecision_import import after_query, classify


def artifact_digest(path):
    with Path(path).open("rb") as f:
        mode = os.fstat(f.fileno())
        require(stat.S_ISREG(mode.st_mode) and mode.st_uid == os.getuid()
                and not (mode.st_mode & 0o077), "private backup file required")
        h = hashlib.sha256()
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
        return h.hexdigest()


def unchanged(db, plan):
    require(read(db, snapshot_and_schema()) == plan["baseline"], "baseline changed")


def backup(db, plan, digest, path, output):
    unchanged(db, plan)
    with private_open(path) as f:
        command(db + pg("pg_dump") + ["-Fc", "--no-password"], output=f, timeout=300)
        f.flush()
        os.fsync(f.fileno())
    require(Path(path).stat().st_size > 0, "empty database dump")
    unchanged(db, plan)
    print(save(output, dict(status="backed_up", plan_sha256=digest,
                            backup_sha256=artifact_digest(path), target=plan["target"],
                            code_sha256=plan_code_hash())))


# Same locally available image, a fresh cluster, no host mounts or network.
INIT = """set -eu
dir=$(mktemp -d /tmp/predecision-db.XXXXXXXX)
initdb -D "$dir" --auth-local=trust --auth-host=reject >/dev/null
exec postgres -D "$dir" -c listen_addresses='' -k /tmp
"""


def restore_comparison(snapshot, defaults):
    """Canonicalize physical column slots and unordered constraints only for restore."""
    schema = snapshot["schema"].copy()
    columns = []
    previous = {}
    expressions = default_index(schema["columns"], defaults)
    # CATALOG supplies columns ordered by table and physical position.
    for column in schema["columns"]:
        table = column["table_name"]
        slot = column["ordinal_position"]
        require(type(slot) is int and slot > previous.get(table, 0)
                and column["dtd_identifier"] == str(slot), "unexpected column descriptor")
        previous[table] = slot
        normalized = {key: value for key, value in column.items()
                      if key not in ("ordinal_position", "dtd_identifier")}
        normalized["column_default"] = expressions[table, column["column_name"]]
        columns.append(normalized)
    schema["columns"] = columns
    schema["constraints"] = sorted(schema["constraints"], key=encode)
    schema["security"] = {table: flags[:2] for table, flags in schema["security"].items()}
    return dict(snapshot, schema=schema)


def restore(docker, image, plan, digest, path, b, bsha, output):
    require(b["backup_sha256"] == artifact_digest(path), "backup digest mismatch")
    name = "predecision-restore-" + uuid.uuid4().hex
    # --pull never prevents a registry lookup. --rm cleans up when the process exits.
    container = command(docker + [
        "run", "-d", "--rm", "--pull", "never", "--network", "none",
        "--name", name, "--user", "postgres", "--entrypoint", "sh", image, "-c", INIT,
    ]).decode().strip()
    try:
        require(len(container) == 64 and all(c in "0123456789abcdef" for c in container)
                and container != plan["target"]["container_id"], "isolation identity mismatch")
        sandbox = docker + ["exec", "-i", container]
        ident = command(docker + ["inspect", "--format",
                                  "{{.HostConfig.NetworkMode}} {{len .Mounts}} {{.Name}}", container])
        require(ident.decode().split() == ["none", "0", "/" + name], "restore is not isolated")
        # Tools inside this new container use its own private /tmp socket.
        def isolated(tool):
            args = pg(tool)
            args[args.index("/var/run/postgresql")] = "/tmp"
            return sandbox + args

        for attempt in range(30):
            try:
                command(isolated("psql") + ["-X", "-qAt", "--no-password"], data=b"SELECT 1;")
                break
            except RuntimeError:
                if attempt == 29:
                    raise
                time.sleep(1)
        # Restore schema and rows. Missing roles/extensions or runtime differences fail closed.
        with Path(path).open("rb") as f:
            archive = f.read()
            require(sha(archive) == b["backup_sha256"], "restore input changed")
            import subprocess
            from predecision_import_common import clean_env
            result = subprocess.run(isolated("pg_restore") + [
                "--exit-on-error", "--no-owner", "--no-privileges", "--no-password",
            ], input=archive, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                env=clean_env(), timeout=300, check=False)
        require(result.returncode == 0 and artifact_digest(path) == b["backup_sha256"],
                "isolated restore failed or backup changed")
        restored, defaults = read_restore_snapshot(sandbox, snapshot_and_schema(), socket="/tmp")
        require(restore_comparison(restored, defaults)
                == restore_comparison(plan["baseline"], plan["restore_defaults"]),
                "restored rows or schema differ")
    finally:
        if len(container) == 64 and all(c in "0123456789abcdef" for c in container) and container != plan["target"]["container_id"]:
            command(docker + ["stop", "--time", "5", container])
    print(save(output, dict(status="restore_verified", plan_sha256=digest, target=plan["target"],
                            backup_sha256=b["backup_sha256"], backup_record_sha256=bsha,
                            isolated_image=image, code_sha256=plan_code_hash())))


def binding(plan, digest, b, bsha, rsha):
    return dict(plan_sha256=digest, basics_sha256=plan["inputs"]["basics"],
                target=plan["target"], backup_sha256=b["backup_sha256"],
                backup_record_sha256=bsha, restore_record_sha256=rsha,
                code_sha256=plan_code_hash())


def authorize(record, expected):
    require(encode(record) == encode(dict(expected, schema_version=1, scope="local_draft_insert_only",
                           operator_approved=True, production_authorized=False,
                           automatic_publish=False)), "operator approval does not bind this execution")


def transaction(plan, basics, commit):
    def insert(table, fields):
        cols = ", ".join(fields.split())
        rows = literal(plan["rows"][table])
        return (f"INSERT INTO public.{table} ({cols}) SELECT {cols} "
                f"FROM jsonb_populate_recordset(NULL::public.{table}, {rows});\n")

    base = literal(plan["baseline"])
    target = literal(plan["target"]["system_identifier"])
    statement = ("BEGIN;\n" + SETTINGS + "SET LOCAL lock_timeout = '5s';\n"
                 "SET LOCAL statement_timeout = '90s';\n"
                 "LOCK TABLE " + ", ".join("public." + t for t in TABLES)
                 + " IN SHARE ROW EXCLUSIVE MODE;\n")
    statement += f"""DO $guard$
    DECLARE s jsonb := {selection(basics, plan["rows"])};
    BEGIN
      IF inet_server_addr() IS NOT NULL OR current_database() <> 'postgres'
        OR (SELECT to_jsonb(system_identifier::text) FROM pg_control_system()) IS DISTINCT FROM {target}
        OR s->'baseline' IS DISTINCT FROM {base}
        OR s->'session_ok' IS DISTINCT FROM 'true'::jsonb
        OR s->'conflict' IS DISTINCT FROM 'false'::jsonb
        OR clock_timestamp() >= ({literal(basics.get("approval_expires_at", basics["valid_until"]))} #>> '{{}}')::timestamptz
        OR clock_timestamp() >= ({literal(basics["valid_until"])} #>> '{{}}')::timestamptz
      THEN RAISE EXCEPTION 'precondition failed'; END IF;
    END; $guard$;
"""
    statement += insert("bills", BILL_FIELDS) + insert("bill_contents", CONTENT_FIELDS)
    wanted = {t: [] for t in TABLES}
    for t in ("bills", "bill_contents"):
        wanted[t] = sorted(x["id"] for x in plan["rows"][t])
    w = literal(wanted)
    statement += f"""DO $verify$
    DECLARE s jsonb := {after_query(plan)};
      b jsonb := {base};
      t text;
      actual jsonb;
      expected jsonb;
    BEGIN
      IF s->'schema' IS DISTINCT FROM b->'schema'
        OR (s->>'bills_ok')::int <> {len(wanted["bills"])}
        OR (s->>'contents_ok')::int <> {len(wanted["bill_contents"])}
        OR (SELECT coalesce(jsonb_agg(value ORDER BY value),'[]')
            FROM jsonb_each_text(s->'history')) IS DISTINCT FROM {w}->'bills'
      THEN RAISE EXCEPTION 'insert verification failed'; END IF;
      FOREACH t IN ARRAY ARRAY['diet_sessions','bills','bill_contents',
                               'local_bill_metadata','bill_status_changes'] LOOP
        IF NOT ((s->'rows'->t) @> (b->'rows'->t))
        THEN RAISE EXCEPTION 'existing row changed'; END IF;
        SELECT coalesce(jsonb_agg(key ORDER BY key),'[]') INTO actual
          FROM jsonb_each(s->'rows'->t) WHERE NOT (b->'rows'->t ? key);
        IF t = 'bill_status_changes' THEN
          SELECT coalesce(jsonb_agg(key ORDER BY key),'[]') INTO expected
            FROM jsonb_each(s->'history');
        ELSE expected := {w}->t;
        END IF;
        IF actual IS DISTINCT FROM expected THEN
          RAISE EXCEPTION 'unexpected row IDs';
        END IF;
      END LOOP;
    END; $verify$;
"""
    return statement + ("COMMIT;\n" if commit else "ROLLBACK;\n")


def apply(db, plan, basics, governance, attempt, output):
    private_parent(output)
    # Exclusive marker survives any interruption, including loss of the COMMIT response.
    save(attempt, dict(governance, status="commit_outcome_unknown_until_verified"))
    try:
        sql(db, transaction(plan, basics, commit=True))
    except (ValueError, RuntimeError, OSError):
        raise RuntimeError("COMMIT outcome unknown; run independent verification; do not retry") from None
    print(save(output, dict(governance, status="commit_acknowledged_pending_verification")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_inputs(parser)
    parser.add_argument("mode", choices=("backup", "restore-check", "rehearse", "apply"))
    for name in ("plan", "plan-sha256", "backup", "output"):
        parser.add_argument("--" + name, required=True)
    for name in ("backup-record", "backup-record-sha256", "restore-record", "restore-record-sha256",
                 "approval", "approval-sha256", "rehearsal", "rehearsal-sha256"):
        parser.add_argument("--" + name)
    args = parser.parse_args()
    files = input_files(args)
    plan, digest = load(args.plan, args.plan_sha256)
    basics = check_plan(plan, files)
    require(not os.path.lexists(args.output), "output already exists")
    db, docker, image = identify(plan["target"])
    if args.mode == "backup":
        backup(db, plan, digest, args.backup, args.output)
        return
    def evidence(name):
        path, expected = getattr(args, name), getattr(args, name + "_sha256")
        require(path and expected, "missing required evidence path or digest")
        return load(path, expected)
    b, bh = evidence("backup_record")
    require(b == dict(status="backed_up", plan_sha256=digest,
                      backup_sha256=artifact_digest(args.backup), target=plan["target"],
                      code_sha256=plan_code_hash()), "backup record mismatch")
    if args.mode == "restore-check":
        restore(docker, image, plan, digest, args.backup, b, bh, args.output)
        return
    r, rh = evidence("restore_record")
    require(r == dict(status="restore_verified", plan_sha256=digest, target=plan["target"],
                      backup_sha256=b["backup_sha256"], backup_record_sha256=bh,
                      isolated_image=image, code_sha256=plan_code_hash()), "restore record mismatch")
    expected = binding(plan, digest, b, bh, rh)
    approval, ah = evidence("approval")
    # A stable operator-managed lock serializes withdrawal with the DB operation.
    import fcntl
    lock_path = STATE / "operator.lock"
    private_parent(lock_path)
    with lock_path.open("rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
        trusted_digest("approved-" + ah + ".sha256", ah)
        trusted_digest("approval.sha256", ah)
        start, end = approval["approved_at"], approval["expires_at"]
        require(utc(start) <= datetime.now(timezone.utc) < utc(end), "approval expired")
        authorize(approval, dict(expected, approved_at=start, expires_at=end))
        basics = dict(basics, approval_expires_at=end)
        governance = dict(expected, approval_sha256=ah)
        if args.mode == "rehearse":
            sql(db, transaction(plan, basics, commit=False))
            require(classify(plan, read(db, after_query(plan))) == "not_registered",
                    "rollback baseline not restored")
            print(save(args.output, dict(governance, status="rehearsal_rolled_back")))
        else:
            rehearsal, hh = evidence("rehearsal")
            require(rehearsal == dict(governance, status="rehearsal_rolled_back"),
                    "rehearsal record mismatch")
            attempt = STATE / (digest + ".apply-attempt.json")
            apply(db, plan, basics, dict(governance, rehearsal_sha256=hh), attempt, args.output)



if __name__ == "__main__":
    cli(main)
