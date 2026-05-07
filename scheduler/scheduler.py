"""Scheduler -- runs report pipelines on cron schedules."""

import os
import glob

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from orchestrator import PipelineOrchestrator
from utils.config import load_yaml, get_template_vars
from utils.logger import setup_logger

logger = setup_logger("scheduler")

# Module-level storage for configs loaded once at startup.
_databases_config = None
_channels_config = None
_template_dir = None
_output_dir = None


def run_report_job(report_config_path: str) -> None:
    """Load a report config and run the full pipeline.

    This function is called by the scheduler for each report job.

    Args:
        report_config_path: Path to the report YAML config file.
    """
    global _databases_config, _channels_config, _template_dir, _output_dir

    try:
        report_config = load_yaml(report_config_path)
        logger.info("Running scheduled report: %s", report_config.get("report_name", report_config_path))

        orchestrator = PipelineOrchestrator(
            report_config=report_config,
            databases_config=_databases_config,
            channels_config=_channels_config,
            template_dir=_template_dir,
            output_dir=_output_dir,
        )
        context = orchestrator.run()
        logger.info(
            "Report '%s' completed. Output: %s",
            report_config.get("report_name"),
            context.get("report_path"),
        )
    except Exception:
        logger.exception("Failed to run scheduled report: %s", report_config_path)


def start_scheduler(
    reports_dir: str = "config/reports",
    databases_config_path: str = "config/databases.yaml",
    channels_config_path: str = "config/push_channels.yaml",
    template_dir: str = "templates",
    output_dir: str = "output",
) -> None:
    """Start the blocking scheduler that runs report pipelines on cron schedules.

    Loads database and channel configs once, then iterates over all YAML files
    in *reports_dir* to register cron-triggered jobs.

    Args:
        reports_dir: Directory containing report YAML config files.
        databases_config_path: Path to the databases YAML config.
        channels_config_path: Path to the push channels YAML config.
        template_dir: Directory containing Jinja2 report templates.
        output_dir: Directory for generated report files.
    """
    global _databases_config, _channels_config, _template_dir, _output_dir

    # Load shared configs once.
    _databases_config = load_yaml(databases_config_path)
    _channels_config = load_yaml(channels_config_path)
    _template_dir = template_dir
    _output_dir = output_dir

    scheduler = BlockingScheduler(timezone="Asia/Shanghai")

    # Discover all report config YAML files.
    pattern = os.path.join(reports_dir, "*.yaml")
    report_files = sorted(glob.glob(pattern))

    if not report_files:
        logger.warning("No report configs found in '%s'", reports_dir)
        return

    for report_path in report_files:
        report_config = load_yaml(report_path)
        report_name = report_config.get("report_name", os.path.basename(report_path))
        cron_expr = report_config.get("schedule")

        if not cron_expr:
            logger.warning("Report '%s' has no 'schedule' field, skipping", report_name)
            continue

        # Parse 5-field cron: minute hour day month day_of_week
        parts = cron_expr.strip().split()
        if len(parts) != 5:
            logger.error(
                "Report '%s' has invalid cron expression '%s' (expected 5 fields), skipping",
                report_name,
                cron_expr,
            )
            continue

        trigger = CronTrigger(
            minute=parts[0],
            hour=parts[1],
            day=parts[2],
            month=parts[3],
            day_of_week=parts[4],
            timezone="Asia/Shanghai",
        )

        scheduler.add_job(
            run_report_job,
            trigger=trigger,
            args=[report_path],
            id=f"report_{report_name}",
            name=report_name,
            replace_existing=True,
        )
        logger.info("Scheduled report '%s' with cron '%s'", report_name, cron_expr)

    logger.info("Starting scheduler with %d job(s)", len(scheduler.get_jobs()))

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler stopped by user")
