import argparse
import fcntl
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from datetime import datetime

def load(path):
    return json.loads(path.read_text(encoding="utf-8"))

def save(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def notify_review_required(report, test=False):
    if report["status"] != "review_required":
        return None

    message = (
        "更新通知の動作確認です。"
        if test else
        "公式資料に更新がありました。更新レポートを確認してください。"
    )

    try:
        subprocess.run([
            "/usr/bin/osascript",
            "-e",
            'display notification "' + message
            + '" with title "みらい議会＠北九州市"'
        ], check=True, timeout=15)

        print("macOSへの通知要求: OK")
        return True

    except (OSError, subprocess.SubprocessError) as e:
        print("通知要求失敗:", str(e), file=sys.stderr)
        return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--initial-links", type=Path, required=True)
    parser.add_argument("--initial-documents", type=Path, required=True)
    args = parser.parse_args()

    config = args.config.resolve()
    root = config.parent
    scripts = Path(__file__).resolve().parent

    runs = root / "runs"
    runs.mkdir(exist_ok=True)

    with (root / "monitor.lock").open("a") as lock:
        fcntl.flock(
            lock, fcntl.LOCK_EX | fcntl.LOCK_NB
        )

        completed = sorted(
            p for p in runs.glob("run-*")
            if p.is_dir()
        )

        if completed:
            previous = completed[-1]
            old_links = previous / "links.json"
            old_documents = previous / "documents.json"

            assert (previous / "report.json").is_file()
        else:
            old_links = args.initial_links.resolve()
            old_documents = args.initial_documents.resolve()

        assert old_links.is_file()
        assert old_documents.is_file()

        for path in [config, old_links, old_documents]:
            data = load(path)
            assert data["automatic_publish"] is False
            assert data["automatic_database_write"] is False

        stamp = datetime.now().strftime(
            "%Y%m%d-%H%M%S-%f"
        )

        destination = runs / ("run-" + stamp)

        assert not destination.exists()

        with tempfile.TemporaryDirectory(
            prefix=".pending-", dir=runs
        ) as tmp:
            work = Path(tmp)

            links = work / "links.json"
            documents = work / "documents.json"

            subprocess.run([
                sys.executable, "-B", "-u",
                str(scripts / "monitor_sources.py"),
                "--config", str(config),
                "--previous", str(old_links),
                "--output", str(links)
            ], check=True)

            subprocess.run([
                sys.executable, "-B", "-u",
                str(scripts / "monitor_documents.py"),
                "--links", str(links),
                "--previous", str(old_documents),
                "--output", str(documents)
            ], check=True)

            ldata = load(links)
            ddata = load(documents)

            for data in [ldata, ddata]:
                assert data["automatic_publish"] is False
                assert data["automatic_database_write"] is False

            link_changes = ldata["changes"]
            pdf_changes = ddata["changes"]

            counts = {
                "html_changed": sum(
                    x["html_changed"] for x in link_changes
                ),
                "links_added": sum(
                    len(x["added"]) for x in link_changes
                ),
                "links_removed": sum(
                    len(x["removed"]) for x in link_changes
                ),
                "pdf_added": len(pdf_changes["added"]),
                "pdf_removed": len(pdf_changes["removed"]),
                "pdf_modified": len(pdf_changes["modified"])
            }

            changed = any(counts.values())

            report = {
                "schema_version": 1,
                "checked_at": datetime.now().astimezone().isoformat(),
                "status": (
                    "review_required" if changed
                    else "no_changes"
                ),
                "counts": counts,
                "link_changes": link_changes,
                "pdf_changes": pdf_changes,
                "previous_links": str(old_links),
                "previous_documents": str(old_documents),
                "automatic_publish": False,
                "automatic_database_write": False
            }

            save(work / "report.json", report)

            work.rename(destination)

        print("\n=== 更新レポート ===")

        labels = {
            "html_changed": "HTML変更",
            "links_added": "新規リンク",
            "links_removed": "削除リンク",
            "pdf_added": "新規PDF",
            "pdf_removed": "監視対象外PDF",
            "pdf_modified": "変更PDF"
        }

        for key, value in counts.items():
            print(labels[key] + ":", value)

        print(
            "判定:",
            "要確認" if changed else "更新なし"
        )

        print("レポート:", destination / "report.json")
        print("一括監視処理: OK")
        notify_review_required(report)
        print("DB書き込み・自動公開: なし")

if __name__ == "__main__":
    main()
