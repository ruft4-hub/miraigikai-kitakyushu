import argparse
import hashlib
import json
import re
import subprocess
import unicodedata
from pathlib import Path

def inspect_pdf(path):
    raw = subprocess.check_output([
        "pdftotext", "-layout", str(path), "-"
    ])

    text = unicodedata.normalize(
        "NFKC", raw.decode("utf-8")
    )

    pages = text.split("\f")

    if pages and not pages[-1].strip():
        pages.pop()

    if not pages:
        raise ValueError("PDFページ情報なし")

    readable = sum(bool(p.strip()) for p in pages)

    if readable == 0:
        status = "manual_review_required"
    elif readable < len(pages):
        status = "partial_text"
    else:
        status = "text_available"

    candidates = []

    for index, page in enumerate(pages, 1):
        lines = [
            line.strip()
            for line in page.splitlines()
            if line.strip()
        ]

        for i, line in enumerate(lines):
            match = re.fullmatch(
                r"議案第\s*(\d+)\s*号",
                line
            )

            if not match:
                continue

            candidates.append({
                "number": int(match.group(1)),
                "pdf_page": index,
                "following_lines": lines[i+1:i+4],
                "human_review_completed": False
            })

    return {
        "filename": path.name,
        "sha256": hashlib.sha256(
            path.read_bytes()
        ).hexdigest(),
        "total_pages": len(pages),
        "readable_pages": readable,
        "status": status,
        "bill_candidates": candidates,
        "human_review_completed": False
    }

def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--pdf-dir", type=Path, required=True
    )

    parser.add_argument(
        "--session-slug", required=True
    )

    parser.add_argument(
        "--output", type=Path, required=True
    )

    args = parser.parse_args()

    files = sorted(args.pdf_dir.glob("*.pdf"))

    if not files:
        raise ValueError("対象PDFなし")

    documents = []

    for path in files:
        result = inspect_pdf(path)
        documents.append(result)

        print("\n資料:", path.name)
        print("判定:", result["status"])
        print("文字抽出可能:",
              result["readable_pages"], "/",
              result["total_pages"])

        for item in result["bill_candidates"]:
            print(
                "議案候補:", item["number"],
                "| PDFページ:", item["pdf_page"]
            )
            print("見出し候補:",
                  " ".join(item["following_lines"]))

    report = {
        "schema_version": 1,
        "session_slug": args.session_slug,
        "documents": documents,
        "human_review_completed": False,
        "automatic_database_write": False,
        "automatic_publish": False
    }

    args.output.parent.mkdir(
        parents=True, exist_ok=True
    )

    with args.output.open("x", encoding="utf-8") as f:
        json.dump(
            report, f,
            ensure_ascii=False, indent=2
        )

    print("\n保存先:", args.output)

if __name__ == "__main__":
    main()
