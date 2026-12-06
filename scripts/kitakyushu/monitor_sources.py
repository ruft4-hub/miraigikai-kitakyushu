import argparse
import hashlib
import json
import time
import re
from datetime import datetime
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

HOSTS = {
    "www.city.kitakyushu.lg.jp",
    "ssl.city.kitakyushu.lg.jp"
}

KEYWORDS = re.compile(
    r"議案|定例会|臨時会|会議結果|議決|会議録|"
    r"補正予算|意見書|決議|議会運営委員会"
)

class LinkParser(HTMLParser):
    def __init__(self, base):
        super().__init__()
        self.base = base
        self.href = None
        self.parts = []
        self.links = set()

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.href = dict(attrs).get("href")
            self.parts = []

    def handle_data(self, data):
        if self.href:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag != "a" or not self.href:
            return

        href = self.href.strip()
        label = " ".join("".join(self.parts).split())

        url = urljoin(self.base, href)
        parts = urlsplit(url)

        if (
            not href.startswith("#")
            and parts.scheme in {"http", "https"}
            and (
                KEYWORDS.search(label)
                or (
                    parts.hostname in HOSTS
                    and parts.path.lower().endswith(".pdf")
                )
            )
        ):
            self.links.add((url, label))

        self.href = None
        self.parts = []

def extract_links(html, base):
    parser = LinkParser(base)
    parser.feed(html)
    parser.close()

    return [
        {"url": url, "label": label}
        for url, label in sorted(parser.links)
    ]

def compare(previous, current):
    old = {
        (x["url"], x["label"])
        for x in previous
    }

    new = {
        (x["url"], x["label"])
        for x in current
    }

    return {
        "added": [
            {"url": u, "label": l}
            for u, l in sorted(new - old)
        ],
        "removed": [
            {"url": u, "label": l}
            for u, l in sorted(old - new)
        ]
    }


def official_url(url):
    try:
        parts = urlsplit(url)
        return (
            parts.scheme == "https"
            and parts.hostname in HOSTS
            and parts.username is None
            and parts.password is None
            and parts.port in {None, 443}
        )
    except ValueError:
        return False


class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(
        self, req, fp, code, msg, headers, newurl
    ):
        if not official_url(newurl):
            raise ValueError("許可されていない転送先")

        return super().redirect_request(
            req, fp, code, msg, headers, newurl
        )


def fetch(source):
    url = source["url"]
    parts = urlsplit(url)

    if not official_url(url):
        raise ValueError("監視対象URLが不正です")

    req = Request(url, headers={
        "User-Agent": "Miraigikai-Kitakyushu-Monitor/0.1"
    })

    opener = build_opener(SafeRedirect())

    with opener.open(req, timeout=30) as response:
        final = urlsplit(response.geturl())

        if not official_url(response.geturl()):
            raise ValueError("取得先URLが不正です")

        if response.status != 200:
            raise ValueError("HTTPステータス異常")

        if response.headers.get_content_type() != "text/html":
            raise ValueError("HTML以外の応答")

        raw = response.read(5_000_001)

        if not 0 < len(raw) <= 5_000_000:
            raise ValueError("取得サイズ異常")

        html = raw.decode(
            response.headers.get_content_charset() or "utf-8",
            errors="strict"
        )

        links = extract_links(html, response.geturl())

    if not links:
        raise ValueError("関連リンクが0件です")

    return {
        "id": source["id"],
        "name": source["name"],
        "url": url,
        "checked_at": datetime.now().astimezone().isoformat(),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "links": links
    }

def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--output", type=Path, required=True)

    args = parser.parse_args()

    config = json.loads(
        args.config.read_text(encoding="utf-8")
    )

    assert config["automatic_publish"] is False
    assert config["automatic_database_write"] is False

    assert not args.output.exists()

    sources = config["sources"]

    assert sources
    assert len({s["id"] for s in sources}) == len(sources)

    previous = {}

    if args.previous:
        data = json.loads(
            args.previous.read_text(encoding="utf-8")
        )

        previous = {
            s["id"]: s for s in data["sources"]
        }

        assert {
            (s["id"], s["url"]) for s in sources
        } == {
            (s["id"], s["url"]) for s in previous.values()
        }

    snapshots = []
    changes = []

    for source in sources:
        current = fetch(source)
        snapshots.append(current)

        print(
            source["name"],
            "| HTTP 200 | 関連リンク:",
            len(current["links"])
        )

        if source["id"] in previous:
            old = previous[source["id"]]

            diff = compare(old["links"], current["links"])

            changes.append({
                "id": source["id"],
                "html_changed": old["sha256"] != current["sha256"],
                **diff
            })

            print(
                "  追加:", len(diff["added"]),
                "削除:", len(diff["removed"]),
                "HTML変更:",
                old["sha256"] != current["sha256"]
            )

        time.sleep(1)

    result = {
        "schema_version": 1,
        "checked_at": datetime.now().astimezone().isoformat(),
        "baseline_created": not bool(args.previous),
        "sources": snapshots,
        "changes": changes,
        "automatic_publish": False,
        "automatic_database_write": False
    }

    with args.output.open("x", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print("監視対象:", len(snapshots))
    print("保存先:", args.output)
    print("更新検知処理: OK")
    print("DB書き込み・自動公開: なし")

if __name__ == "__main__":
    main()
