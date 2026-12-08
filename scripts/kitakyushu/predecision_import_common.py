"""Shared file, environment and read-only checks for the predecision importer."""

import hashlib
import json
import math
import pwd
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

TABLES = (
    "diet_sessions", "bills", "bill_contents",
    "local_bill_metadata", "bill_status_changes",
)
FLAGS = ("database_import_authorized", "production_authorized", "automatic_publish")
INPUTS = ("candidate", "verification", "content_approval", "source_policy", "basics")
PDF = re.compile(r"001240(?:080|172)\.pdf", re.I)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False,
                       separators=(",", ":")) + "\n").encode()


def decode(data):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "JSON duplicate key")
            result[key] = value
        return result

    def finite(value):
        number = float(value)
        require(math.isfinite(number), "JSON non-finite number")
        return number

    return json.loads(data.decode("utf-8"), object_pairs_hook=unique,
                      parse_float=finite, parse_constant=finite)


def load(path, expected=None):
    data = Path(path).read_bytes()
    digest = sha(data)
    require(expected is None or digest == expected, "input SHA-256 mismatch")
    return decode(data), digest


def private_parent(path):
    parent = Path(path).absolute().parent
    resolved = parent.resolve(strict=True)
    require(parent == resolved and resolved.stat().st_uid == os.getuid()
            and not resolved.stat().st_mode & 0o077, "private directory required (0700)")
    require(not any((p / ".git").exists() or (p / ".git").is_symlink()
                    for p in (resolved, *resolved.parents)), "output must be outside Git")
    git = "/usr/bin/git"
    require(git is not None, "Git required to check output location")
    check = subprocess.run([git, "-C", str(resolved), "rev-parse", "--git-dir"],
                           env=clean_env(), stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, check=False)
    require(check.returncode == 128, "output must be outside Git")


def private_open(path):
    private_parent(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    return os.fdopen(fd, "wb")


def save(path, value):
    data = encode(value)
    with private_open(path) as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    return sha(data)


def keys(obj, expected):
    require(isinstance(obj, dict) and set(obj) == set(expected.split()),
            "unexpected or missing JSON fields")


def nonempty(s):
    return isinstance(s, str) and bool(s.strip()) and "\x00" not in s


def uuid_string(value):
    return isinstance(value, str) and re.fullmatch(
        r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", value)


STATE = Path(pwd.getpwuid(os.getuid()).pw_dir) / ".predecision-import"

def trusted_digest(name, digest):
    path = STATE / name
    private_parent(path)
    require(not path.is_symlink() and path.is_file() and path.stat().st_uid == os.getuid() and not path.stat().st_mode & 0o077, "invalid trust record")
    require(path.read_text().strip() == digest, "untrusted digest")

def clean_env():
    return {"PATH": "/usr/bin:/bin", "HOME": str(STATE.parent)}


def command(args, *, data=None, output=subprocess.PIPE, timeout=120):
    if args[0] == "docker":
        args = ["/Applications/Docker.app/Contents/Resources/bin/docker", *args[1:]]
    try:
        result = subprocess.run(args, input=data, stdout=output, stderr=subprocess.DEVNULL,
                                env=clean_env(), timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired):
        raise RuntimeError("local command unavailable or timed out") from None
    if result.returncode:
        raise RuntimeError("local command failed (details withheld)")
    return result.stdout


def identify(target):
    keys(target, "context socket project container_id system_identifier")
    require(not any(os.environ.get(k) for k in ("DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG")),
            "Docker environment override present")
    sock = target["socket"]
    require(isinstance(sock, str) and sock.startswith("/") and "\n" not in sock
            and Path(sock).is_socket(), "local Unix socket required")
    require(nonempty(target["context"]) and not target["context"].startswith("-")
            and re.fullmatch(r"[a-zA-Z0-9_-]+", target["project"])
            and re.fullmatch(r"[a-f0-9]{64}", target["container_id"])
            and re.fullmatch(r"[0-9]+", target["system_identifier"]), "invalid environment pin")
    endpoint = command(["docker", "context", "inspect", "--format",
                        "{{.Endpoints.docker.Host}}", target["context"]]).decode().strip()
    require(endpoint == "unix://" + sock, "Docker endpoint mismatch")
    trusted_digest("target.sha256", sha(encode(target)))
    docker = ["/Applications/Docker.app/Contents/Resources/bin/docker", "--host", endpoint]
    fields = '{{.Id}} {{.Name}} {{.State.Running}} {{.Image}}'
    container = "supabase_db_" + target["project"]
    actual = command(docker + ["inspect", "--type", "container", "--format", fields, container])
    ident, name, running, image = actual.decode().split()
    require(ident == target["container_id"] and name == "/" + container and running == "true"
            and re.fullmatch(r"sha256:[a-f0-9]{64}", image), "container identity mismatch")
    db = docker + ["exec", "-i", ident]
    result = sql(db, "BEGIN READ ONLY; SELECT system_identifier::text FROM "
                 "pg_control_system() WHERE inet_server_addr() IS NULL "
                 "AND current_database()='postgres'; ROLLBACK;")
    require(result == target["system_identifier"], "PostgreSQL cluster identity mismatch")
    return db, docker, image


def pg(tool):
    return ["env", "-i", "PATH=/usr/local/bin:/usr/bin:/bin", tool,
            "-h", "/var/run/postgresql", "-U", "postgres", "-d", "postgres"]


def sql(db, statement):
    options = ["-X", "-qAt", "-v", "ON_ERROR_STOP=1", "--no-password"]
    data = command(db + pg("psql") + options, data=statement.encode(), timeout=180)
    return data.decode().strip()


def literal(value):
    """An ASCII hex literal carries UTF-8 JSON without SQL or psql interpolation."""
    return "convert_from(decode('" + encode(value).hex() + "','hex'),'UTF8')::jsonb"


def snapshot():
    parts = []
    for table in TABLES:
        pk = "bill_id" if table == "local_bill_metadata" else "id"
        parts.append(f"'{table}',(SELECT coalesce(jsonb_object_agg(t.{pk},"
                     "encode(sha256(convert_to(to_jsonb(t)::text,'UTF8')),'hex')),'{}') "
                     f"FROM public.{table} t)")
    return "jsonb_build_object(" + ",".join(parts) + ")"


SETTINGS = "SET LOCAL TIME ZONE 'UTC'; SET LOCAL DateStyle='ISO, YMD';\n"
CATALOG = """jsonb_build_object(
 'columns', (SELECT jsonb_agg(to_jsonb(c) ORDER BY c.table_name,c.ordinal_position) FROM information_schema.columns c WHERE table_schema='public' AND table_name IN ('diet_sessions','bills','bill_contents','local_bill_metadata','bill_status_changes')),
 'security', (SELECT jsonb_object_agg(relname,jsonb_build_array(relrowsecurity,relforcerowsecurity,relacl,pg_get_userbyid(relowner))) FROM pg_class WHERE relnamespace='public'::regnamespace AND relname IN ('diet_sessions','bills','bill_contents','local_bill_metadata','bill_status_changes')),
 'policies', (SELECT jsonb_agg(to_jsonb(p) ORDER BY tablename,policyname) FROM pg_policies p WHERE schemaname='public' AND tablename IN ('diet_sessions','bills','bill_contents','local_bill_metadata','bill_status_changes')),
 'constraints', (SELECT coalesce(jsonb_agg(to_jsonb(c) ORDER BY c.relation,c.name),'[]')
 FROM (SELECT conrelid::regclass::text AS relation, conname AS name,
 pg_get_constraintdef(oid) AS definition, convalidated FROM pg_constraint
 WHERE conrelid IN (SELECT oid FROM pg_class WHERE relnamespace='public'::regnamespace
 AND relname IN ('diet_sessions','bills','bill_contents','local_bill_metadata','bill_status_changes'))) c),
 'indexes', (SELECT coalesce(jsonb_agg(to_jsonb(i) ORDER BY i.indexname),'[]')
 FROM pg_indexes i WHERE schemaname='public' AND tablename IN
 ('diet_sessions','bills','bill_contents','local_bill_metadata','bill_status_changes')),
 'triggers', (SELECT coalesce(jsonb_agg(to_jsonb(t) ORDER BY t.relation,t.name),'[]')
 FROM (SELECT tgrelid::regclass::text AS relation,tgname AS name,tgenabled,
 pg_get_triggerdef(oid) AS definition,pg_get_functiondef(tgfoid) AS function
 FROM pg_trigger WHERE NOT tgisinternal AND tgrelid IN
 (SELECT oid FROM pg_class WHERE relnamespace='public'::regnamespace AND relname IN
 ('diet_sessions','bills','bill_contents','local_bill_metadata','bill_status_changes'))) t))"""


def read(db, select):
    return decode(sql(db, "BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;\n"
                      + SETTINGS + "SELECT " + select + ";\nROLLBACK;").encode())


def read_restore_snapshot(db, select, socket="/var/run/postgresql"):
    """Read the strict snapshot and canonical defaults in one read-only snapshot."""
    tables = ", ".join("'" + table + "'" for table in TABLES)
    defaults = f"""SELECT coalesce(jsonb_agg(jsonb_build_array(
        c.relname, a.attname, pg_get_expr(d.adbin, d.adrelid))
        ORDER BY c.relname, a.attnum), '[]')
        FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid
        JOIN pg_namespace n ON n.oid = c.relnamespace
        LEFT JOIN pg_attrdef d ON d.adrelid = c.oid AND d.adnum = a.attnum
        WHERE n.nspname = 'public' AND c.relname IN ({tables})
        AND a.attnum > 0 AND NOT a.attisdropped;"""
    args = pg("psql")
    args[args.index("/var/run/postgresql")] = socket
    statement = ("BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;\n"
                 + SETTINGS + "SELECT " + select + ";\n"
                 + "SET LOCAL search_path = pg_catalog;\n" + defaults + "\nROLLBACK;")
    output = command(db + args + ["-X", "-qAt", "-v", "ON_ERROR_STOP=1",
                                             "--no-password"], data=statement.encode())
    strict, canonical = output.strip().split(b"\n")
    return decode(strict), decode(canonical)


def default_index(columns, defaults):
    expected = {(column["table_name"], column["column_name"]) for column in columns}
    found = {}
    require(isinstance(defaults, list), "invalid canonical defaults")
    for entry in defaults:
        require(isinstance(entry, list) and len(entry) == 3
                and all(isinstance(name, str) for name in entry[:2])
                and (entry[2] is None or isinstance(entry[2], str)), "invalid canonical default")
        key = tuple(entry[:2])
        require(key not in found, "duplicate canonical default")
        found[key] = entry[2]
    require(found.keys() == expected, "canonical default coverage mismatch")
    return found


def snapshot_and_schema():
    return "jsonb_build_object('rows'," + snapshot() + ",'schema'," + CATALOG + ")"


def add_inputs(parser):
    for key in INPUTS:
        name = key.replace("_", "-")
        parser.add_argument("--" + name, type=Path, required=True)
        parser.add_argument("--" + name + "-sha256", required=True)


def input_files(args):
    return {k: load(getattr(args, k), getattr(args, k + "_sha256")) for k in INPUTS}


def cli(main):
    try:
        main()
    except (ValueError, RuntimeError, OSError, KeyError, TypeError, AttributeError) as e:
        # Exception strings from input parsing and OS tooling can include paths or data.
        message = str(e) if type(e) in (ValueError, RuntimeError) and type(e) is not json.JSONDecodeError else "file or input validation failed"
        print("operation failed; check inputs, trust records and local prerequisites", file=sys.stderr)
        raise SystemExit(1) from None


def plan_code_hash():
    root = Path(__file__).resolve().parent
    names = ("execute_predecision_import.py", "plan_predecision_import.py",
             "verify_predecision_import.py", "predecision_import_common.py")
    return {name: sha((root / name).read_bytes()) for name in names}
