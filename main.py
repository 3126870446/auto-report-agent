"""自动化报表生成系统 - 主入口"""

import argparse
import os
import sys
import webbrowser

# 确保项目根目录可导入
_project_root = os.path.dirname(os.path.abspath(__file__))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from demo.init_demo_db import init_demo_db
from orchestrator import run_report
from scheduler.scheduler import start_scheduler


def main() -> None:
    """解析命令行参数并执行相应操作。"""
    parser = argparse.ArgumentParser(description="自动化报表生成系统")
    parser.add_argument(
        "--report",
        type=str,
        help="报表配置文件名（不含扩展名），如 daily_sales",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="初始化演示数据库后运行",
    )
    parser.add_argument(
        "--serve",
        action="store_true",
        help="启动定时调度服务",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="生成报表后自动在浏览器中打开",
    )
    args = parser.parse_args()

    if args.demo:
        init_demo_db()

    if args.serve:
        start_scheduler()
    else:
        if not args.report:
            parser.error("未使用 --serve 时必须指定 --report 参数")

        report_config_path = os.path.join("config", "reports", f"{args.report}.yaml")
        if not os.path.exists(report_config_path):
            print(f"报表配置文件不存在: {report_config_path}")
            return

        context = run_report(report_config_path)
        report_path = context.get("report_path")
        if report_path:
            print(f"报表已生成: {report_path}")
            if args.open:
                webbrowser.open(f"file://{os.path.abspath(report_path)}")
        else:
            print("报表生成完成，但未产生输出文件。")


if __name__ == "__main__":
    main()
