"""承認済み解説のローカルDB登録を安全に実行する。"""

import argparse
import hashlib
import json
import re
import subprocess
from datetime import datetime
from pathlib import Path

from import_manual_generation import (
    check_approval,
    prepare_plan,
    make_transaction,
    local_database,
    read_state,
    psql
)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def save_new(path, data):

    with path.open("x", encoding="utf-8") as f:
        json.dump(
            data, f, ensure_ascii=False, indent=2
        )

    path.chmod(0o600)


def preflight(review_path, approval_path,
              approval_sha, plan_path, plan_sha):

    require(
        sha(plan_path) == plan_sha,
        "登録計画のハッシュ値不一致"
    )

    plan = load(plan_path)

    rebuilt = prepare_plan(
        review_path, approval_path, approval_sha
    )

    require(
        rebuilt == plan,
        "登録計画の再生成結果が一致しません"
    )

    db = local_database()

    require(
        read_state(db, plan["slugs"]) == plan["before"],
        "登録前のDB状態が変化しています"
    )

    return db, plan


def verify_after(plan, after):

    before = plan["before"]

    for key in [
        "bill_count",
        "bills_digest",
        "other_contents_digest"
    ]:

        require(
            after[key] == before[key],
            "対象外データの変化: " + key
        )

    require(
        after["content_count"]
        == before["content_count"]
        + plan["expected_hard_inserts"],
        "登録後の解説数が不正です"
    )

    require(
        [r["slug"] for r in after["targets"]]
        == plan["slugs"],
        "登録対象議案が一致しません"
    )

    old_targets = {
        r["slug"]: r for r in before["targets"]
    }

    for target in after["targets"]:

        slug = target["slug"]

        require(
            target["id"] == old_targets[slug]["id"]
            and target["publish_status"] == "draft"
            and target["is_sample"] is False,
            "対象議案の状態が不正です"
        )

        records = {
            r["difficulty_level"]: r
            for r in target["contents"]
        }

        require(
            set(records) == {"normal", "hard"}
            and len(target["contents"]) == 2,
            "解説構成が不正です"
        )

        require(
            records["normal"]["id"]
            == old_targets[slug]["contents"][0]["id"],
            "既存通常版のIDが変更されています"
        )

        for level, record in records.items():

            expected = plan["records"][slug][level]

            for field in ["title", "summary", "content"]:

                require(
                    record[field] == expected[field],
                    "承認済み解説との不一致: "
                    + slug + "/" + level + "/" + field
                )


METADATA_EXPRESSION = """
SELECT md5(COALESCE(
    jsonb_agg(
        to_jsonb(m) ORDER BY m.bill_id
    )::text, '[]'
))
FROM public.local_bill_metadata m
""".strip()


def metadata_digest(db):

    digest = psql(
        db,
        "BEGIN READ ONLY;\n"
        + METADATA_EXPRESSION
        + ";\nCOMMIT;"
    )

    require(
        re.fullmatch(r"[a-f0-9]{32}", digest),
        "メタデータの照合値が不正です"
    )

    return digest


def transaction(plan, digest, rollback=False):

    require(
        re.fullmatch(r"[a-f0-9]{32}", digest),
        "メタデータの照合値が不正です"
    )

    sql = make_transaction(plan).rstrip()

    require(
        sql.lstrip().startswith("BEGIN;")
        and sql.endswith("COMMIT;"),
        "トランザクション形式が不正です"
    )

    sql = sql.replace(
        "BEGIN;",
        "BEGIN;\n"
        "LOCK TABLE public.local_bill_metadata "
        "IN SHARE ROW EXCLUSIVE MODE;",
        1
    )

    guard = """
DO $metadata_guard$
BEGIN
    IF (__METADATA__) IS DISTINCT FROM '__DIGEST__'
    THEN
        RAISE EXCEPTION '議案メタデータが変化しています';
    END IF;
END
$metadata_guard$;
""".replace(
        "__METADATA__", METADATA_EXPRESSION
    ).replace(
        "__DIGEST__", digest
    )

    return (
        sql[:-len("COMMIT;")]
        + guard
        + ("ROLLBACK;" if rollback else "COMMIT;")
    )


def execute(review_path, approval_path,
            approval_sha, plan_path, plan_sha,
            confirmed=False):

    require(
        confirmed is True,
        "登録実行には明示的な指定が必要です"
    )

    db, plan = preflight(
        review_path, approval_path,
        approval_sha, plan_path, plan_sha
    )

    before = plan["before"]
    digest = metadata_digest(db)

    stamp = datetime.now().strftime(
        "%Y%m%d-%H%M%S-%f"
    )

    folder = Path.home() / (
        "Documents/miraigikai-backups/"
        "manual-import-" + stamp
    )

    folder.mkdir(
        parents=True, mode=0o700
    )

    dump = folder / "before-import.dump"

    with dump.open("xb") as f:

        dump.chmod(0o600)

        result = subprocess.run(
            db + [
                "pg_dump", "-Fc",
                "-U", "postgres",
                "-d", "postgres"
            ],
            stdout=f,
            stderr=subprocess.PIPE
        )

    require(
        result.returncode == 0
        and dump.stat().st_size > 100000,
        "DBバックアップに失敗しました"
    )

    with dump.open("rb") as f:

        listing = subprocess.run(
            db + ["pg_restore", "--list"],
            stdin=f,
            capture_output=True
        )

    require(
        listing.returncode == 0
        and b"TABLE DATA public bills " in listing.stdout
        and b"TABLE DATA public bill_contents "
        in listing.stdout,
        "バックアップ目録の確認に失敗しました"
    )

    manifest = {
        "plan_sha256": plan_sha,
        "approval_sha256": approval_sha,
        "backup_sha256": sha(dump),
        "backup_bytes": dump.stat().st_size,
        "database_before": before,
        "metadata_digest": digest,
        "actual_restore_tested": False
    }

    save_new(
        folder / "manifest.json",
        manifest
    )

    print("バックアップ:", folder, flush=True)

    # ロールバックによる予行演習

    psql(
        db,
        transaction(plan, digest, rollback=True)
    )

    require(
        read_state(db, plan["slugs"]) == before
        and metadata_digest(db) == digest,
        "予行演習後の状態が一致しません"
    )

    print("予行演習: OK", flush=True)

    # 実行直前に承認・計画・DBを再照合

    db_again, plan_again = preflight(
        review_path, approval_path,
        approval_sha, plan_path, plan_sha
    )

    require(
        db_again == db and plan_again == plan,
        "登録条件が変化しています"
    )

    require(
        sha(dump) == manifest["backup_sha256"]
        and metadata_digest(db) == digest,
        "バックアップまたはメタデータの不一致"
    )

    save_new(
        folder / "execution-started.json",
        {
            "plan_sha256": plan_sha,
            "status": "execution_started"
        }
    )

    print(
        "正式登録開始。異常時は再実行禁止。",
        flush=True
    )

    psql(db, transaction(plan, digest))

    print(
        "COMMIT完了。事後検証を開始。",
        flush=True
    )

    after = read_state(db, plan["slugs"])

    verify_after(plan, after)

    require(
        metadata_digest(db) == digest,
        "議案メタデータが変化しています"
    )

    receipt = {
        "schema_version": 1,
        "status": "local_import_completed",
        "created_at":
            datetime.now().astimezone().isoformat(),
        "plan_sha256": plan_sha,
        "approval_sha256": approval_sha,
        "backup_path": str(dump),
        "backup_sha256": sha(dump),
        "before": before,
        "after": after,
        "public_release_authorized": False,
        "automatic_publish": False
    }

    save_new(
        folder / "receipt.json",
        receipt
    )

    print("正式登録・事後検証: OK")
    print("登録記録:", folder / "receipt.json")


def main():

    parser = argparse.ArgumentParser(
        description="承認済み解説のローカル登録"
    )

    for name in ["review", "approval", "plan"]:

        parser.add_argument(
            "--" + name,
            type=Path,
            required=True
        )

    for name in ["approval-sha256", "plan-sha256"]:

        parser.add_argument(
            "--" + name,
            required=True
        )

    parser.add_argument(
        "--execute-local-trial",
        action="store_true"
    )

    args = parser.parse_args()

    values = (
        args.review,
        args.approval,
        args.approval_sha256,
        args.plan,
        args.plan_sha256
    )

    try:

        if args.execute_local_trial:

            execute(*values, confirmed=True)

        else:

            _, plan = preflight(*values)

            print(
                "登録前確認:",
                len(plan["slugs"]), "議案"
            )

            print("DB書き込み: なし")

    except Exception:

        if args.execute_local_trial:
            print(
                "実行停止。DB状態・実行記録を確認し、"
                "そのまま再実行しないでください。"
            )

        raise


if __name__ == "__main__":
    main()
