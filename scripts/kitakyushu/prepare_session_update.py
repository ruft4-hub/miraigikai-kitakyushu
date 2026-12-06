import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from datetime import datetime

def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--session-slug", required=True)
    parser.add_argument("--sources", type=Path, required=True)
    parser.add_argument("--pdf-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)

    args = parser.parse_args()

    scripts = Path(__file__).resolve().parent
    root = args.output_dir.resolve()

    root.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    destination = root / ("session-update-" + stamp)

    assert not destination.exists()

    with tempfile.TemporaryDirectory(
        prefix=".pending-", dir=root
    ) as tmp:
        work = Path(tmp)

        inspection = work / "inspection.json"
        candidates = work / "candidates.json"

        subprocess.run([
            sys.executable, "-B", "-u",
            str(scripts / "inspect_session_sources.py"),
            "--pdf-dir", str(args.pdf_dir.resolve()),
            "--session-slug", args.session_slug,
            "--output", str(inspection)
        ], check=True)

        subprocess.run([
            sys.executable, "-B", "-u",
            str(scripts / "prepare_session_candidates.py"),
            "--inspection", str(inspection),
            "--sources", str(args.sources.resolve()),
            "--pdf-dir", str(args.pdf_dir.resolve()),
            "--output", str(candidates)
        ], check=True)

        result = json.loads(
            candidates.read_text(encoding="utf-8")
        )

        assert result["session_slug"] == args.session_slug
        assert result["automatic_database_write"] is False
        assert result["automatic_publish"] is False

        report = {
            "schema_version": 1,
            "session_slug": args.session_slug,
            "status": "pending_human_review",
            "candidate_count": len(result["candidates"]),
            "manual_review_count": len(
                result["manual_review_queue"]
            ),
            "session_coverage_complete": False,
            "database_import_authorized": False,
            "automatic_publish": False
        }

        with (work / "report.json").open(
            "x", encoding="utf-8"
        ) as f:
            json.dump(
                report, f,
                ensure_ascii=False, indent=2
            )

        work.rename(destination)

    print("\n=== 更新準備完了 ===")
    print("議案候補:", report["candidate_count"])
    print("手動確認対象:", report["manual_review_count"])
    print("保存先:", destination)
    print("状態: 人間による確認待ち")
    print("DB書き込み・自動公開: なし")

if __name__ == "__main__":
    main()
