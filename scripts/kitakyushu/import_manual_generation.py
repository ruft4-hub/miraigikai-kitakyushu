"""承認済み解説のローカルDB登録計画を作成する。"""

import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

from approve_manual_generation import (
    check_review, create_approval
)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encode(data):

    return base64.b64encode(
        json.dumps(
            data, ensure_ascii=False
        ).encode("utf-8")
    ).decode("ascii")


def check_approval(review_path, approval_path,
                   expected_approval_sha):

    require(
        sha(approval_path) == expected_approval_sha,
        "承認記録のハッシュ値不一致"
    )

    approval = load(approval_path)

    review = check_review(
        review_path,
        approval["review_sha256"]
    )

    expected = create_approval(
        review_path,
        approval["review_sha256"],
        confirmed=True
    )

    actual = dict(approval)

    actual.pop("approved_at")
    expected.pop("approved_at")

    require(
        actual == expected,
        "承認内容が再生成結果と一致しません"
    )

    require(
        approval["public_release_authorized"] is False
        and approval["automatic_publish"] is False,
        "公開処理は禁止されています"
    )

    return review


def local_database():

    context = subprocess.check_output(
        ["docker", "context", "show"],
        text=True
    ).strip()

    endpoint = subprocess.check_output(
        [
            "docker", "context", "inspect",
            context, "--format",
            "{{.Endpoints.docker.Host}}"
        ],
        text=True
    ).strip()

    require(
        endpoint.startswith("unix://"),
        "ローカルDocker以外には接続できません"
    )

    require(
        not os.environ.get("DOCKER_HOST")
        or os.environ["DOCKER_HOST"].startswith("unix://"),
        "外部Docker接続は禁止されています"
    )

    repo = Path(__file__).resolve().parents[2]

    config = (
        repo / "supabase/config.toml"
    ).read_text(encoding="utf-8")

    match = re.search(
        r'^project_id\s*=\s*"([^"]+)"',
        config,
        re.M
    )

    require(match is not None, "project_idがありません")

    docker = ["docker", "--context", context]

    container_id = subprocess.check_output(
        docker + [
            "inspect", "--format", "{{.Id}}",
            "supabase_db_" + match.group(1)
        ],
        text=True
    ).strip()

    require(
        re.fullmatch(r"[a-f0-9]{64}", container_id),
        "コンテナIDが不正です"
    )

    running = subprocess.check_output(
        docker + [
            "inspect", "--format",
            "{{.State.Running}}", container_id
        ],
        text=True
    ).strip()

    require(running == "true", "DBが停止しています")

    return docker + ["exec", "-i", container_id]


def psql(db, sql):

    result = subprocess.run(
        db + [
            "psql", "-X", "-U", "postgres",
            "-d", "postgres",
            "-v", "ON_ERROR_STOP=1",
            "-qAt"
        ],
        input=sql,
        text=True,
        capture_output=True
    )

    if result.returncode != 0:
        raise RuntimeError(
            "ローカルDB処理に失敗しました: "
            + result.stderr.strip()
        )

    return result.stdout.strip()


STATE = """
jsonb_build_object(
    'bill_count', (
        SELECT count(*) FROM public.bills
    ),
    'content_count', (
        SELECT count(*) FROM public.bill_contents
    ),
    'bills_digest', (
        SELECT md5(COALESCE(
            jsonb_agg(to_jsonb(b) ORDER BY b.id)::text,
            '[]'
        ))
        FROM public.bills b
    ),
    'other_contents_digest', (
        SELECT md5(COALESCE(
            jsonb_agg(to_jsonb(c) ORDER BY c.id)::text,
            '[]'
        ))
        FROM public.bill_contents c
        WHERE c.bill_id NOT IN (
            SELECT b.id FROM public.bills b
            WHERE b.slug IN (
                SELECT jsonb_array_elements_text(p->'slugs')
            )
        )
    ),
    'targets', COALESCE((
        SELECT jsonb_agg(
            jsonb_build_object(
                'id', b.id,
                'slug', b.slug,
                'name', b.name,
                'publish_status', b.publish_status,
                'is_sample', b.is_sample,
                'contents', COALESCE((
                    SELECT jsonb_agg(
                        to_jsonb(c) ORDER BY c.id
                    )
                    FROM public.bill_contents c
                    WHERE c.bill_id = b.id
                ), '[]'::jsonb)
            ) ORDER BY b.slug
        )
        FROM public.bills b
        WHERE b.slug IN (
            SELECT jsonb_array_elements_text(p->'slugs')
        )
    ), '[]'::jsonb)
)
"""


def read_state(db, slugs):

    encoded = encode({"slugs": slugs})

    sql = """
BEGIN READ ONLY;

WITH payload AS (
    SELECT convert_from(
        decode('__DATA__', 'base64'), 'UTF8'
    )::jsonb AS p
)
SELECT __STATE__ FROM payload;

COMMIT;
""".replace(
        "__DATA__", encoded
    ).replace(
        "__STATE__", STATE
    )

    return json.loads(psql(db, sql))


def prepare_plan(review_path, approval_path,
                 approval_sha):

    review = check_approval(
        review_path, approval_path, approval_sha
    )

    slugs = sorted(review["target_slugs"])

    db = local_database()

    before = read_state(db, slugs)

    require(
        [r["slug"] for r in before["targets"]] == slugs,
        "DB上の対象議案が不足または重複しています"
    )

    records = {slug: {} for slug in slugs}

    for r in review["records"]:

        slug = r["slug"]
        level = r["difficulty_level"]

        require(
            level in {"normal", "hard"}
            and level not in records[slug],
            "解説区分が不正です"
        )

        records[slug][level] = {
            key: r[key]
            for key in ["title", "summary", "content"]
        }

    for target in before["targets"]:

        require(
            target["publish_status"] == "draft"
            and target["is_sample"] is False,
            "公開済み・サンプル議案は更新できません"
        )

        require(
            [
                c["difficulty_level"]
                for c in target["contents"]
            ] == ["normal"],
            "既存解説の構成が試験登録条件と異なります"
        )

        require(
            set(records[target["slug"]])
            == {"normal", "hard"},
            "通常版・詳細版が不足しています"
        )

    return {
        "schema_version": 1,
        "workflow": "manual_chatgpt",
        "status": "planned_not_executed",
        "review_filename": review_path.name,
        "review_sha256": sha(review_path),
        "approval_filename": approval_path.name,
        "approval_sha256": approval_sha,
        "slugs": slugs,
        "records": records,
        "before": before,
        "expected_normal_updates": len(slugs),
        "expected_hard_inserts": len(slugs),
        "backup_required_before_import": True,
        "public_release_authorized": False,
        "automatic_publish": False
    }


def make_transaction(plan):

    require(
        plan["status"] == "planned_not_executed"
        and plan["automatic_publish"] is False
        and plan["public_release_authorized"] is False
        and plan["backup_required_before_import"] is True,
        "登録計画の状態が不正です"
    )

    encoded = encode(plan)

    return """
BEGIN;

LOCK TABLE public.bills, public.bill_contents
IN SHARE ROW EXCLUSIVE MODE;

DO $manual_import$
DECLARE
    p jsonb := convert_from(
        decode('__DATA__', 'base64'), 'UTF8'
    )::jsonb;

    before_state jsonb;
    after_state jsonb;
    t jsonb;
    r jsonb;
    target_id uuid;
    affected integer;

BEGIN

    SELECT __STATE__ INTO before_state;

    IF before_state IS DISTINCT FROM p->'before' THEN
        RAISE EXCEPTION '登録前のDB状態が変化しています';
    END IF;

    FOR t IN
        SELECT value
        FROM jsonb_array_elements(p->'before'->'targets')
    LOOP

        target_id := (t->>'id')::uuid;

        r := p->'records'->(t->>'slug');

        PERFORM id FROM public.bills
        WHERE id = target_id
          AND slug = t->>'slug'
          AND publish_status::text = 'draft'
          AND is_sample = false;

        IF NOT FOUND THEN
            RAISE EXCEPTION '登録対象外の議案です';
        END IF;

        UPDATE public.bill_contents
        SET title = r->'normal'->>'title',
            summary = r->'normal'->>'summary',
            content = r->'normal'->>'content',
            updated_at = now()
        WHERE bill_id = target_id
          AND difficulty_level = 'normal';

        GET DIAGNOSTICS affected = ROW_COUNT;

        IF affected <> 1 THEN
            RAISE EXCEPTION '通常版更新件数が不正です';
        END IF;

        INSERT INTO public.bill_contents (
            id, bill_id, difficulty_level,
            title, summary, content,
            created_at, updated_at
        )
        VALUES (
            gen_random_uuid(), target_id, 'hard',
            r->'hard'->>'title',
            r->'hard'->>'summary',
            r->'hard'->>'content',
            now(), now()
        );

        GET DIAGNOSTICS affected = ROW_COUNT;

        IF affected <> 1 THEN
            RAISE EXCEPTION '詳細版登録件数が不正です';
        END IF;

        IF (
            SELECT count(*)
            FROM public.bill_contents c
            WHERE c.bill_id = target_id
              AND c.title = (
                  r->(c.difficulty_level::text)->>'title'
              )
              AND c.summary = (
                  r->(c.difficulty_level::text)->>'summary'
              )
              AND c.content = (
                  r->(c.difficulty_level::text)->>'content'
              )
        ) <> 2 THEN
            RAISE EXCEPTION '承認済み内容と一致しません';
        END IF;

    END LOOP;

    SELECT __STATE__ INTO after_state;

    IF after_state->'bill_count'
        IS DISTINCT FROM before_state->'bill_count'
       OR after_state->'bills_digest'
        IS DISTINCT FROM before_state->'bills_digest'
       OR after_state->'other_contents_digest'
        IS DISTINCT FROM before_state->'other_contents_digest'
       OR (after_state->>'content_count')::integer
        <> (before_state->>'content_count')::integer
           + (p->>'expected_hard_inserts')::integer
    THEN
        RAISE EXCEPTION '登録後の整合性が不正です';
    END IF;

END
$manual_import$;

COMMIT;
""".replace(
        "__DATA__", encoded
    ).replace(
        "__STATE__", STATE
    )


def main():

    parser = argparse.ArgumentParser(
        description="承認済み解説の登録計画を作成する"
    )

    for name in ["review", "approval", "output"]:
        parser.add_argument(
            "--" + name, required=True, type=Path
        )

    parser.add_argument(
        "--approval-sha256", required=True
    )

    args = parser.parse_args()

    plan = prepare_plan(
        args.review,
        args.approval,
        args.approval_sha256
    )

    with args.output.open("x", encoding="utf-8") as f:
        json.dump(
            plan, f, ensure_ascii=False, indent=2
        )

    print("登録計画:", len(plan["slugs"]), "議案")
    print("DB書き込み: なし")


if __name__ == "__main__":
    main()
