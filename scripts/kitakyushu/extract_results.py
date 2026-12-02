import argparse
import json
import re
import unicodedata
from datetime import date
from pathlib import Path


FACTIONS = [
    "自民党・無所属の会",
    "公明党",
    "市民とともに北九州",
    "日本共産党",
    "北九州会",
    "緑の風",
    "日本維新の会",
    "変革と成長",
]

SOURCE_URL = "https://www.city.kitakyushu.lg.jp/files/001232635.pdf"


def extract_results(text):
    text = unicodedata.normalize("NFKC", text)

    section = None
    records = []
    reference_header = None

    for index, page in enumerate(text.split("\f"), start=1):
        if not page.strip():
            continue

        lines = page.splitlines()

        # 会派見出しの整合性確認
        header = []
        collecting = False

        for line in lines:
            line = re.sub(r"\s+", "", line)

            if "各会派の賛否状況" in line:
                collecting = True
                continue

            if collecting and line:
                line = line.replace("議案", "").replace("陳情", "")
                header.append(line)

                if line == "会州":
                    break

        if not header or header[-1] != "会州":
            raise ValueError("会派見出しの検出エラー")

        if reference_header is None:
            reference_header = header

        if header != reference_header:
            raise ValueError("会派見出しの不一致")

        # 議決結果の抽出
        for i, line in enumerate(lines):
            line = line.strip()

            heading = re.fullmatch(
                r"[123]\s+(長提出議案|議員提出議案|陳情)",
                line
            )

            if heading:
                section = heading.group(1)
                continue

            match = re.fullmatch(
                r"(\d+)\s+(.*?)\s*(\d+月\d+日)\s*(.*?)\s*"
                r"([○×△―](?:\s+[○×△―]){7})",
                line
            )

            if not match:
                if re.search(r"\d+月\d+日", line):
                    raise ValueError(f"未抽出データ: {line}")
                continue

            number, title, raw_date, result, votes = match.groups()

            # 複数行の議案名・議決結果を復元
            if not title or not result:
                if i == 0 or i == len(lines) - 1:
                    raise ValueError("前後の行が取得できません")

                before = lines[i - 1].strip()
                after = lines[i + 1].strip()

                if not result:
                    if not (
                        re.search(r"\s{2,}可決及び$", before)
                        and re.search(r"\s{2,}認定$", after)
                    ):
                        raise ValueError("議決結果の復元エラー")

                    result = "可決及び認定"
                    before = re.sub(r"\s{2,}可決及び$", "", before)
                    after = re.sub(r"\s{2,}認定$", "", after)

                if not title:
                    title = before + after

            # 日付を統一
            month, day = map(int, re.findall(r"\d+", raw_date))
            decision_date = date(2026, month, day).isoformat()

            # 会派名と賛否記号を対応付け
            symbols = votes.split()

            if len(symbols) != len(FACTIONS):
                raise ValueError("会派数の不一致")

            records.append({
                "section": section,
                "number": int(number),
                "title": title,
                "decision_date": decision_date,
                "result": result,
                "votes": dict(zip(FACTIONS, symbols)),
                "pdf_page": index,
                "source_url": f"{SOURCE_URL}#page={index}",
            })

    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    records = extract_results(
        args.input.read_text(encoding="utf-8")
    )

    # 今回の定例会における検証条件
    expected = (
        {("長提出議案", n) for n in range(80, 134)}
        | {("議員提出議案", n) for n in range(22, 36)}
        | {("陳情", 102)}
    )

    actual = {
        (r["section"], r["number"]) for r in records
    }

    if len(records) != 69 or actual != expected:
        raise ValueError("議案番号・件数の不一致")

    valid_results = {
        "可決", "認定", "可決及び認定",
        "同意", "否決", "採択"
    }

    if any(not r["title"] or r["result"] not in valid_results
           for r in records):
        raise ValueError("件名・議決結果の異常")

    args.output.parent.mkdir(parents=True, exist_ok=True)

    args.output.write_text(
        json.dumps(records, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8"
    )

    print("抽出件数:", len(records))
    print("賛否情報:", sum(len(r["votes"]) for r in records))
    print("保存先:", args.output)


if __name__ == "__main__":
    main()
