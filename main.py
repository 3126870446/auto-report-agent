"""Auto Report Agent -- main entry point."""

import argparse
import os
import sys
import webbrowser

# Ensure the project root is importable when invoked as `python main.py`.
_project_root = os.path.dirname(os.path.abspath(__file__))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from demo.init_demo_db import init_demo_db
from orchestrator import run_report
from scheduler.scheduler import start_scheduler


def main() -> None:
    """Parse CLI arguments and dispatch to the appropriate action."""
    parser = argparse.ArgumentParser(description="Auto Report Agent")
    parser.add_argument(
        "--report",
        type=str,
        help="Report config filename without extension (e.g. daily_sales)",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Initialize demo SQLite database before running",
    )
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Start the scheduler service",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="Open the generated report in the default browser",
    )
    args = parser.parse_args()

    if args.demo:
        init_demo_db()

    if args.serve:
        start_scheduler()
    else:
        if not args.report:
            parser.error("--report is required when not using --serve")

        report_config_path = os.path.join("config", "reports", f"{args.report}.yaml")
        if not os.path.exists(report_config_path):
            print(f"Report config not found: {report_config_path}")
            return

        context = run_report(report_config_path)
        report_path = context.get("report_path")
        if report_path:
            print(f"Report generated: {report_path}")
            if args.open:
                webbrowser.open(f"file://{os.path.abspath(report_path)}")
        else:
            print("Report generation finished but no output path was produced.")


if __name__ == "__main__":
    main()
