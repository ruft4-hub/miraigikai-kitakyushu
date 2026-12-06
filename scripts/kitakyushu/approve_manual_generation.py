"""手動生成した議案解説の確認と承認記録の作成。"""

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path

from review_manual_generation import create_review


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_review(path, expected_sha):

    require(
        sha(path) == expected_sha,
        "承認対象のハッシュ値が一致しません"
    )

    review = json.loads(
        path.read_text(encoding="utf-8")
    )

    require(
        review["workflow"] == "manual_chatgpt"
        and review["status"] == "pending_human_review",
        "承認対象の状態が不正です"
    )

    for flag in [
        "human_review_completed",
        "database_import_authorized",
        "automatic_publish"
    ]:
        require(
            review[flag] is False,
            "承認前の状態が不正です: " + flag
        )

    folder = path.parent
    sources = {}

    for name, digest in review["source_files"].items():

        require(
            Path(name).name == name,
            "不正なファイル名です"
        )

        source = folder / name

        require(
            source.is_file()
            and sha(source) == digest,
            "生成元資料が一致しません: " + name
        )

        sources[name] = source

    def select(prefix):

        matches = [
            p for name, p in sources.items()
            if name.startswith(prefix)
        ]

        require(
            len(matches) == 1,
            "生成元資料を特定できません: " + prefix
        )

        return matches[0]

    if "navigation_revision" in review:

        from review_manual_navigation import (
            create_navigation_review
        )

        rebuilt = create_navigation_review(
            select("manual-review-"),
            select("manual-navigation-candidate-")
        )

    else:

        rebuilt = create_review(
            select("generation-pilot-"),
            select("manual-chatgpt-input-"),
            select("manual-chatgpt-output-"),
            select("pilot-revised-contents-")
        )

    original = dict(review)
    original.pop("created_at", None)

    rebuilt.pop("created_at", None)

    require(
        original == rebuilt,
        "承認対象を再生成した結果が一致しません"
    )

    expected = {
        (slug, level)
        for slug in review["target_slugs"]
        for level in ["normal", "hard"]
    }

    actual = {
        (r["slug"], r["difficulty_level"])
        for r in review["records"]
    }

    require(
        actual == expected
        and len(review["records"]) == len(expected),
        "承認対象の解説に不足または重複があります"
    )

    for r in review["records"]:

        require(
            r["approved_for_database_import"] is False
            and r["automatic_publish"] is False,
            "解説の承認状態が不正です"
        )

    return review


def create_approval(path, expected_sha, confirmed=False):

    require(
        confirmed is True,
        "運営者による明示的な承認が必要です"
    )

    review = check_review(path, expected_sha)

    return {
        "schema_version": 2,
        "workflow": "manual_chatgpt",
        "status": "approved_for_local_trial",
        "approved_at":
            datetime.now().astimezone().isoformat(),
        "target_slugs": review["target_slugs"],
        "review_filename": path.name,
        "review_sha256": expected_sha,
        "source_files": review["source_files"],
        "record_count": len(review["records"]),
        "human_review_completed": True,
        "database_import_authorized": True,
        "approval_scope": "local_database_trial_only",
        "public_release_authorized": False,
        "automatic_publish": False,
        "backup_required_before_import": True
    }


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--review", required=True, type=Path
    )

    parser.add_argument(
        "--expected-sha256", required=True
    )

    parser.add_argument(
        "--confirm-local-trial",
        action="store_true"
    )

    parser.add_argument(
        "--output", type=Path
    )

    args = parser.parse_args()

    if not args.confirm_local_trial:

        require(
            args.output is None,
            "確認モードでは承認記録を保存できません"
        )

        review = check_review(
            args.review, args.expected_sha256
        )

        print("照合成功:", len(review["records"]), "件")
        print("承認記録の発行: なし")

        return

    require(
        args.output is not None,
        "承認記録の保存先が必要です"
    )

    approval = create_approval(
        args.review,
        args.expected_sha256,
        confirmed=True
    )

    with args.output.open("x", encoding="utf-8") as f:
        json.dump(
            approval, f, ensure_ascii=False, indent=2
        )

    print("承認記録: 保存OK")
    print("公開承認: なし")


if __name__ == "__main__":
    main()
