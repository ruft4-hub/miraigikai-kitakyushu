import argparse
import hashlib
import json
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit, urldefrag
from urllib.request import (
    Request, build_opener, HTTPRedirectHandler
)

HOSTS = {
    "www.city.kitakyushu.lg.jp",
    "ssl.city.kitakyushu.lg.jp"
}

MAX_BYTES = 50 * 1024 * 1024

KNOWN_DOCUMENTS = {
    "https://www.city.kitakyushu.lg.jp/files/001227673.pdf",
    "https://www.city.kitakyushu.lg.jp/files/001227681.pdf",
    "https://www.city.kitakyushu.lg.jp/files/001232635.pdf",
    "https://www.city.kitakyushu.lg.jp/files/001240664.pdf"
}

def official_pdf(url):
    p = urlsplit(url)

    return (
        p.scheme == "https"
        and p.hostname in HOSTS
        and p.username is None
        and p.password is None
        and p.port in {None, 443}
        and p.path.lower().endswith(".pdf")
    )

class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(
        self, req, fp, code, msg, headers, newurl
    ):
        if not official_pdf(newurl):
            raise ValueError("許可されていない転送先")

        return super().redirect_request(
            req, fp, code, msg, headers, newurl
        )

def fetch_pdf(url):
    if not official_pdf(url):
        raise ValueError("公式PDF以外は取得禁止")

    opener = build_opener(SafeRedirect())

    req = Request(url, headers={
        "User-Agent": "Miraigikai-Kitakyushu-Monitor/0.1"
    })

    digest = hashlib.sha256()
    size = 0

    with opener.open(req, timeout=30) as response:
        if response.status != 200:
            raise ValueError("HTTPステータス異常")

        if not official_pdf(response.geturl()):
            raise ValueError("取得先URL異常")

        first = response.read(8)

        if not first.startswith(b"%PDF-"):
            raise ValueError("PDF形式ではありません")

        digest.update(first)
        size += len(first)

        while True:
            chunk = response.read(1024 * 1024)

            if not chunk:
                break

            size += len(chunk)

            if size > MAX_BYTES:
                raise ValueError("取得サイズ上限超過")

            digest.update(chunk)

    return {
        "url": url,
        "sha256": digest.hexdigest(),
        "bytes": size
    }

def compare(previous, current):
    old = {
        r["url"]: r["sha256"] for r in previous
    }

    new = {
        r["url"]: r["sha256"] for r in current
    }

    return {
        "added": sorted(new.keys() - old.keys()),
        "removed": sorted(old.keys() - new.keys()),
        "modified": sorted(
            u for u in old.keys() & new.keys()
            if old[u] != new[u]
        )
    }

def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--links", type=Path, required=True)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--output", type=Path, required=True)

    args = parser.parse_args()

    assert not args.output.exists()

    links = json.loads(
        args.links.read_text(encoding="utf-8")
    )

    assert links["automatic_publish"] is False
    assert links["automatic_database_write"] is False

    urls = set(KNOWN_DOCUMENTS)

    session_pdfs = set()

    for source in links["sources"]:
        if source["id"] != "current_session":
            continue

        for item in source["links"]:
            url = urldefrag(item["url"])[0]

            if official_pdf(url):
                session_pdfs.add(url)

    urls.update(session_pdfs)

    print("9月定例会の既知PDF:", len(KNOWN_DOCUMENTS))
    print("12月定例会ページのPDF:", len(session_pdfs))
    print("PDF監視対象:", len(urls))

    assert 0 < len(urls) <= 30

    previous = []

    if args.previous:
        old = json.loads(
            args.previous.read_text(encoding="utf-8")
        )

        previous = old["documents"]

    documents = []

    for url in sorted(urls):
        row = fetch_pdf(url)
        documents.append(row)

        print(
            url.rsplit("/", 1)[-1],
            "| PDF取得OK |",
            row["bytes"], "bytes"
        )

        time.sleep(1)

    changes = (
        compare(previous, documents)
        if args.previous else None
    )

    result = {
        "schema_version": 1,
        "checked_at": datetime.now().astimezone().isoformat(),
        "documents": documents,
        "changes": changes,
        "automatic_publish": False,
        "automatic_database_write": False
    }

    with args.output.open("x", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print("保存先:", args.output)
    print("PDF監視処理: OK")

    if changes is not None:
        print("新規:", len(changes["added"]))
        print("削除:", len(changes["removed"]))
        print("変更:", len(changes["modified"]))

if __name__ == "__main__":
    main()
