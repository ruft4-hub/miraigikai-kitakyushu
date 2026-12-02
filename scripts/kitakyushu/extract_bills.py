import argparse
import json
import re
import unicodedata
from pathlib import Path


def extract_bills(text):
    text = unicodedata.normalize("NFKC", text)

    records = []
    current = None

    # 目次から議案番号・件名・紙面番号を取得
    for line in text.splitlines():
        line = line.strip()

        if re.fullmatch(r"議案第\s*80号", line):
            break

        if not line:
            continue

        match = re.match(r"議案第\s*(\d+)号\s+(.+)", line)

        if match:
            current = {
                "number": int(match.group(1)),
                "title": "",
                "paper_page": None,
                "pdf_page": None,
            }
            records.append(current)
            line = match.group(2)

        if current is None:
            continue

        line = re.sub(r"[⎫⎬⎭].*$", "", line).strip()

        if not line or re.fullmatch(r"[―ー\-]+", line):
            continue

        page = re.search(r"\.{3}\s*(\d+)\s*$", line)

        if page:
            current["paper_page"] = int(page.group(1))
            line = line[:page.start()].strip()

        current["title"] += line

    # 議案本文の開始ページを検出
    body_pages = {}

    for index, page in enumerate(text.split("\f"), start=1):
        numbers = re.findall(
            r"(?m)^[ \t]*議案第\s*(\d+)号[ \t]*$",
            page,
        )

        for number in numbers:
            body_pages.setdefault(int(number), []).append(index)

    # 目次と本文の情報を結合
    for record in records:
        pages = body_pages.get(record["number"], [])

        if record["paper_page"] is not None:
            if len(pages) != 1:
                raise ValueError(
                    f'本文ページ検出エラー: {record["number"]}'
                )

            record["pdf_page"] = pages[0]

        elif pages:
            raise ValueError(
                f'別冊議案のページ不一致: {record["number"]}'
            )

    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    records = extract_bills(
        args.input.read_text(encoding="utf-8")
    )

    # 令和8年9月定例会の検証条件
    if [r["number"] for r in records] != list(range(80, 132)):
        raise ValueError("議案番号の不一致")

    if any(not r["title"] for r in records):
        raise ValueError("議案名の欠落")

    count = sum(r["pdf_page"] is not None for r in records)

    if count != 44:
        raise ValueError("本文掲載件数の不一致")

    for record in records:
        if record["paper_page"] is not None:
            if record["pdf_page"] != record["paper_page"] + 4:
                raise ValueError("ページ番号の不一致")

    args.output.parent.mkdir(parents=True, exist_ok=True)

    args.output.write_text(
        json.dumps(records, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print("抽出件数:", len(records))
    print("本文掲載:", count)
    print("別冊:", len(records) - count)
    print("保存先:", args.output)


if __name__ == "__main__":
    main()
