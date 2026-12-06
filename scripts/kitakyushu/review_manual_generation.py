"""手動生成した議案解説を取り込み、承認待ちデータを作成する。"""

import argparse
import copy
import hashlib
import json
from datetime import datetime
from pathlib import Path

from prepare_manual_generation import create_manual_package
from prepare_generation_requests import assemble_response
from validate_contents import validate


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def save_new(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def create_review(package_path, input_path,
                  response_path, reference_path):

    package = load(package_path)
    manual = load(input_path)
    response = load(response_path)
    reference = load(reference_path)

    require(
        manual["workflow"] == "manual_chatgpt",
        "手動生成以外のデータは使用できません"
    )

    require(
        manual["status"] == "draft_input",
        "入力データの状態が不正です"
    )

    for flag in [
        "api_send_authorized",
        "database_import_authorized",
        "automatic_publish"
    ]:
        require(
            manual[flag] is False,
            "許可されていない操作: " + flag
        )

    slugs = manual["target_slugs"]

    require(
        bool(slugs) and len(slugs) == len(set(slugs)),
        "対象議案の指定が不正です"
    )

    rebuilt = create_manual_package(
        package_path, set(slugs)
    )

    require(
        manual == rebuilt,
        "生成元資料または編集ルールが一致しません"
    )

    requests = {
        (r["slug"], r["difficulty_level"]): r
        for r in manual["requests"]
    }

    require(
        len(requests) == len(manual["requests"]),
        "入力リクエストが重複しています"
    )

    require(
        isinstance(response, dict)
        and set(response) == {"responses"}
        and isinstance(response["responses"], list),
        "出力形式が不正です"
    )

    fields = {
        "slug", "difficulty_level", "title",
        "summary", "body", "evidence_urls",
        "unconfirmed_points"
    }

    source_records = {
        r["slug"]: r for r in package["records"]
    }

    assembled = {}

    for r in response["responses"]:

        require(
            isinstance(r, dict) and set(r) == fields,
            "出力フィールドが不正です"
        )

        for field in [
            "slug", "difficulty_level",
            "title", "summary", "body"
        ]:
            require(
                isinstance(r[field], str)
                and bool(r[field].strip()),
                "文字列が不正です: " + field
            )

        key = (r["slug"], r["difficulty_level"])

        require(key in requests, "対象外の解説です")
        require(key not in assembled, "解説が重複しています")

        require(
            r["body"].count(
                "## この議案をどう読み解けばよいのか"
            ) == 1,
            "読み解き方の見出しが不正です"
        )

        for field in ["evidence_urls", "unconfirmed_points"]:
            require(
                isinstance(r[field], list)
                and all(
                    isinstance(x, str) and x.strip()
                    for x in r[field]
                ),
                "配列が不正です: " + field
            )

        item = assemble_response(
            source_records[r["slug"]],
            requests[key],
            r
        )

        require(
            item["approved_for_database_import"] is False
            and item["automatic_publish"] is False,
            "承認状態が不正です"
        )

        assembled[key] = item

    require(
        set(assembled) == set(requests),
        "生成結果に不足があります"
    )

    candidate = copy.deepcopy(reference)

    reference_keys = {
        (r["slug"], r["difficulty_level"])
        for r in candidate["records"]
    }

    require(
        set(assembled).issubset(reference_keys),
        "検証用基準データに対象議案がありません"
    )

    candidate["records"] = [
        assembled.get(
            (r["slug"], r["difficulty_level"]), r
        )
        for r in candidate["records"]
    ]

    results = validate(package, candidate)

    require(
        len(results) == len(candidate["records"]),
        "検証件数が一致しません"
    )

    require(
        all(
            r["status"] == "structural_checks_passed"
            for r in results
        ),
        "構造検証に失敗しました"
    )

    selected_results = [
        r for r in results if r["slug"] in slugs
    ]

    require(
        len(selected_results) == len(assembled),
        "対象議案の検証結果が不足しています"
    )

    return {
        "schema_version": 2,
        "workflow": "manual_chatgpt",
        "status": "pending_human_review",
        "created_at": datetime.now().astimezone().isoformat(),
        "target_slugs": sorted(slugs),
        "source_files": {
            p.name: sha(p) for p in [
                package_path, input_path,
                response_path, reference_path
            ]
        },
        "editorial_policy_sha256":
            manual["editorial_policy_sha256"],
        "request_builder_sha256":
            manual["request_builder_sha256"],
        "structural_validation": selected_results,
        "full_validation_count": len(results),
        "records": [
            assembled[key] for key in sorted(assembled)
        ],
        "semantic_review_required": True,
        "human_review_completed": False,
        "database_import_authorized": False,
        "automatic_publish": False
    }


def main():

    parser = argparse.ArgumentParser()

    for name in [
        "package", "input", "response",
        "reference", "output"
    ]:
        parser.add_argument(
            "--" + name, required=True, type=Path
        )

    args = parser.parse_args()

    report = create_review(
        args.package, args.input,
        args.response, args.reference
    )

    save_new(args.output, report)

    print("承認待ち解説:", len(report["records"]), "件")


if __name__ == "__main__":
    main()
