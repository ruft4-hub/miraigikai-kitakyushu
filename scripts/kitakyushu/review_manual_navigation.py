"""確認済みの資料名称・説明・時間軸を解説に反映する。"""

import argparse
import copy
import hashlib
import json
import tempfile
from datetime import datetime
from pathlib import Path

from review_manual_generation import create_review, save_new
from validate_contents import validate


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_revision(original, revised):

    require(
        len(original) == len(revised),
        "解説数が一致しません"
    )

    before = {
        (r["slug"], r["difficulty_level"]): r
        for r in original
    }

    after = {
        (r["slug"], r["difficulty_level"]): r
        for r in revised
    }

    require(
        set(before) == set(after)
        and len(after) == len(revised)
        and len(before) == len(original),
        "解説対象に不足または重複があります"
    )

    for key in before:

        old = before[key]
        new = after[key]

        require(
            set(old) == set(new),
            "解説フィールドが一致しません"
        )

        for field in old:

            if field != "body":

                require(
                    old[field] == new[field],
                    "本文以外の変更は禁止: " + field
                )


def apply_navigation(records, labels):

    records = copy.deepcopy(records)

    used = {
        ref["url"]
        for record in records
        for ref in record["evidence_references"]
    }

    require(
        used == set(labels),
        "資料案内のURLに不足または過剰があります"
    )

    for info in labels.values():

        require(
            set(info) == {"label", "description"},
            "資料案内の形式が不正です"
        )

        for value in info.values():

            require(
                isinstance(value, str)
                and bool(value.strip())
                and len(value) <= 200
                and not any(
                    c in value for c in
                    "\r\n[]<>`()\\"
                )
                and "://" not in value,
                "資料名称または説明が不正です"
            )

    heading = "\n\n## 公式資料\n\n"

    for record in records:

        require(
            record["content"].count(heading) == 1,
            "公式資料欄が不正です"
        )

        body = record["content"].split(
            heading, 1
        )[0]

        lines = []

        for ref in record["evidence_references"]:

            info = labels[ref["url"]]

            ref["label"] = info["label"]

            lines.append(
                "- [" + ref["label"] + "]("
                + ref["url"] + ")"
                + " — " + info["description"]
            )

        record["content"] = (
            body + heading + "\n".join(lines)
        )

    return records


def create_navigation_review(previous_path, candidate_path):

    previous = load(previous_path)
    candidate = load(candidate_path)

    require(
        previous_path.resolve().parent
        == candidate_path.resolve().parent,
        "保存フォルダが一致しません"
    )

    require(
        candidate["source_review_filename"]
        == previous_path.name
        and candidate["source_review_sha256"]
        == sha(previous_path),
        "修正元の照合に失敗しました"
    )

    require(
        candidate["status"]
        == "navigation_revision_candidate",
        "改善候補の状態が不正です"
    )

    for data in [previous, candidate]:

        for flag in [
            "human_review_completed",
            "database_import_authorized",
            "automatic_publish"
        ]:

            require(
                data[flag] is False,
                "未承認状態を維持してください"
            )

    sources = {}

    for name, digest in previous["source_files"].items():

        require(
            Path(name).name == name,
            "不正なファイル名"
        )

        path = previous_path.parent / name

        require(
            sha(path) == digest,
            "生成元資料が一致しません: " + name
        )

        sources[name] = path

    def select(prefix):

        paths = [
            path for name, path in sources.items()
            if name.startswith(prefix)
        ]

        require(
            len(paths) == 1,
            "生成元を特定できません: " + prefix
        )

        return paths[0]

    package_path = select("generation-pilot-")
    input_path = select("manual-chatgpt-input-")
    response_path = select("manual-chatgpt-output-")
    reference_path = select("pilot-revised-contents-")

    rebuilt = create_review(
        package_path, input_path,
        response_path, reference_path
    )

    old = dict(previous)
    old.pop("created_at", None)

    rebuilt.pop("created_at", None)

    require(
        old == rebuilt,
        "元の承認待ちデータが再現できません"
    )

    original = load(response_path)["responses"]

    revised = candidate["revised_responses"]

    validate_revision(original, revised)

    with tempfile.TemporaryDirectory() as tmp:

        temporary = Path(tmp) / response_path.name

        save_new(
            temporary,
            {"responses": revised}
        )

        report = create_review(
            package_path, input_path,
            temporary, reference_path
        )

    report["records"] = apply_navigation(
        report["records"],
        candidate["source_labels"]
    )

    assembled = {
        (r["slug"], r["difficulty_level"]): r
        for r in report["records"]
    }

    reference = load(reference_path)

    reference["records"] = [
        assembled.get(
            (r["slug"], r["difficulty_level"]), r
        )
        for r in reference["records"]
    ]

    results = validate(
        load(package_path), reference
    )

    require(
        len(results) == len(reference["records"])
        and all(
            r["status"] == "structural_checks_passed"
            for r in results
        ),
        "資料案内改善後の構造検証に失敗しました"
    )

    report["structural_validation"] = [
        r for r in results
        if r["slug"] in report["target_slugs"]
    ]

    report["full_validation_count"] = len(results)

    report["source_files"] = dict(
        previous["source_files"]
    )

    report["source_files"].update({
        previous_path.name: sha(previous_path),
        candidate_path.name: sha(candidate_path)
    })

    report["navigation_revision"] = {
        "previous_review": previous_path.name,
        "candidate": candidate_path.name,
        "source_label_count": len(
            candidate["source_labels"]
        ),
        "renderer_sha256": sha(Path(__file__))
    }

    report["created_at"] = (
        datetime.now().astimezone().isoformat()
    )

    return report


def main():

    parser = argparse.ArgumentParser()

    for name in [
        "previous-review", "candidate", "output"
    ]:

        parser.add_argument(
            "--" + name,
            required=True,
            type=Path
        )

    args = parser.parse_args()

    report = create_navigation_review(
        args.previous_review,
        args.candidate
    )

    save_new(args.output, report)

    print("承認待ち解説:", len(report["records"]))


if __name__ == "__main__":
    main()
