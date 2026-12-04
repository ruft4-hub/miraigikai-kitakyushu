"""議案解説の構造・メタデータ・出典を検証する。"""

from collections import Counter
from datetime import date
from urllib.parse import urlsplit
import argparse
import json
import re
import unicodedata


GROUPS = {
    "自民党・無所属の会",
    "公明党",
    "市民とともに北九州",
    "日本共産党",
    "北九州会",
    "緑の風",
    "日本維新の会",
    "変革と成長"
}

SYMBOLS = {"○", "×", "△", "―"}

DECISIONS = {
    "認定": "認定されました",
    "可決": "可決されました",
    "否決": "否決されました",
    "同意": "同意されました",
    "採択": "採択されました",
    "可決及び認定": "可決及び認定されました"
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def compact(text):
    return re.sub(
        r"\s+", "",
        unicodedata.normalize("NFKC", text)
    )


def official_url(url):

    if not isinstance(url, str):
        return False

    try:
        parsed = urlsplit(url)

        return (
            parsed.scheme == "https"
            and parsed.netloc == "www.city.kitakyushu.lg.jp"
            and bool(parsed.path)
        )

    except ValueError:
        return False


def collect_source_urls(value):

    found = set()

    if isinstance(value, dict):

        for key, item in value.items():

            if key in {
                "source_url",
                "result_source_url",
                "decision_source_url"
            } and official_url(item):
                found.add(item)

            found.update(
                collect_source_urls(item)
            )

    elif isinstance(value, list):

        for item in value:
            found.update(
                collect_source_urls(item)
            )

    return found


def allowed_urls(record):

    allowed = collect_source_urls(record)

    evidence = record["source_evidence"]

    source = evidence.get("source_url")

    if official_url(source) and ".pdf" in source:

        base = source.split("#")[0]

        for chunk in evidence.get("page_chunks", []):

            text = compact(chunk["text"])

            if not text or text in {
                "一般会計", "特別会計"
            }:
                continue

            page = chunk["page"]

            require(
                type(page) is int and page > 0,
                "不正なページ番号"
            )

            allowed.add(base + f"#page={page}")

    return allowed


def decision_text(metadata):

    day = date.fromisoformat(
        metadata["decision_date"]
    )

    result = metadata["decision_result"]

    require(
        result in DECISIONS,
        "未対応の議決結果"
    )

    jp_date = (
        f"{day.year}年{day.month}月{day.day}日"
    )

    return (
        jp_date + "の市議会で"
        + DECISIONS[result] + "。"
    )


def vote_text(metadata):

    symbols = metadata["vote_symbols"]

    require(
        set(symbols) == GROUPS,
        "会派の欠落・不一致"
    )

    require(
        set(symbols.values()) <= SYMBOLS,
        "未対応の賛否記号"
    )

    counts = Counter(symbols.values())

    parts = [
        f"賛成{counts['○']}会派",
        f"反対{counts['×']}会派"
    ]

    if counts["△"]:
        parts.append(
            f"賛否双方あり{counts['△']}会派"
        )

    if counts["―"]:
        parts.append(
            f"賛否表明なし{counts['―']}会派"
        )

    return "、".join(parts)


def validate(package, contents):

    require(
        package.get("automatic_publish") is False,
        "生成用パッケージの自動公開設定"
    )

    require(
        contents.get("automatic_publish") is False,
        "自動公開は禁止"
    )

    require(
        contents.get("database_import_authorized") is False,
        "DB登録承認は別工程"
    )

    records = package["records"]

    inputs = {
        item["slug"]: item for item in records
    }

    require(
        len(inputs) == len(records),
        "入力議案IDの重複"
    )

    expected = {
        (slug, level)
        for slug in inputs
        for level in ("normal", "hard")
    }

    seen = set()
    results = []

    for draft in contents["records"]:

        slug = draft["slug"]
        level = draft["difficulty_level"]
        key = (slug, level)

        require(
            key in expected,
            f"対象外の議案・解説区分: {key}"
        )

        require(
            key not in seen,
            f"解説の重複: {key}"
        )

        seen.add(key)

        record = inputs[slug]
        metadata = record["metadata"]

        require(
            metadata["publish_status"] == "draft",
            f"既存公開データの保護: {slug}"
        )

        for field in (
            "title", "summary", "content"
        ):

            require(
                isinstance(draft.get(field), str)
                and bool(draft[field].strip()),
                f"空欄または不正な型: {slug}/{field}"
            )

        require(
            draft.get("automatic_publish") is False,
            f"自動公開は禁止: {slug}"
        )

        require(
            draft.get(
                "approved_for_database_import"
            ) is False,
            f"DB登録の未承認状態を維持: {slug}"
        )

        body = draft["content"]

        require(
            "## 議決結果" in body,
            f"議決結果の見出しなし: {slug}"
        )

        require(
            decision_text(metadata) in body,
            f"議決日・議決結果不一致: {slug}"
        )

        require(
            vote_text(metadata) in body,
            f"会派別賛否不一致: {slug}"
        )

        require(
            "議員個人の投票数ではありません" in body,
            f"会派別賛否の注意書きなし: {slug}"
        )

        require(
            draft.get("original_source_available")
            is record["original_source_available"],
            f"原文確認状態不一致: {slug}"
        )

        if not record["original_source_available"]:

            require(
                "原文は未確認" in body,
                f"原文未確認の明示なし: {slug}"
            )

            require(
                bool(draft.get("unconfirmed_points")),
                f"未確認項目なし: {slug}"
            )

        references = draft["evidence_references"]

        require(
            isinstance(references, list)
            and bool(references),
            f"出典なし: {slug}"
        )

        urls = []

        permitted = allowed_urls(record)

        for reference in references:

            url = reference["url"]

            require(
                official_url(url),
                f"公式サイト以外の出典: {slug}"
            )

            require(
                url in permitted,
                f"根拠パッケージにない出典: {slug}"
            )

            urls.append(url)

        require(
            len(urls) == len(set(urls)),
            f"出典リンク重複: {slug}"
        )

        require(
            metadata["source_url"] in urls,
            f"主要資料なし: {slug}"
        )

        require(
            metadata["result_source_url"] in urls,
            f"議決結果資料なし: {slug}"
        )

        links = re.findall(
            r"\[[^\]\n]+\]\(([^)\s]+)\)",
            body
        )

        require(
            Counter(links) == Counter(urls),
            f"本文リンクと出典情報の不一致: {slug}"
        )

        results.append({
            "slug": slug,
            "difficulty_level": level,
            "status": "structural_checks_passed",
            "reference_count": len(urls),
            "semantic_review_required": True
        })

    require(
        seen == expected,
        "通常版・詳細版の欠落"
    )

    return results


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--package", required=True)
    parser.add_argument("--contents", required=True)

    args = parser.parse_args()

    with open(args.package, encoding="utf-8") as f:
        package = json.load(f)

    with open(args.contents, encoding="utf-8") as f:
        contents = json.load(f)

    result = validate(package, contents)

    print(json.dumps(
        result,
        ensure_ascii=False,
        indent=2
    ))

    print("構造・整合性検証:", len(result), "件OK")
    print("文章・数値の内容検証: 別途必要")
    print("DB登録・公開承認: なし")


if __name__ == "__main__":
    main()
