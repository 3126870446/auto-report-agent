"""Pipeline Orchestrator -- chains all agents together into a single pipeline."""

import os

from agents.base import PipelineContext
from agents.data_cleaner import DataCleaner
from agents.data_fetcher import DataFetcher
from agents.push_sender import PushSender
from agents.report_generator import ReportGenerator
from utils.config import get_template_vars, load_yaml
from utils.logger import setup_logger

logger = setup_logger("orchestrator")


class PipelineOrchestrator:
    """Orchestrates the full report pipeline by running agents in sequence.

    Pipeline order:
        1. DataFetcher   -- fetch data from databases
        2. DataCleaner   -- apply cleaning rules
        3. ReportGenerator -- compute KPIs, render charts, produce HTML
        4. PushSender    -- deliver the report via push channels
    """

    def __init__(
        self,
        report_config: dict,
        databases_config: dict,
        channels_config: dict,
        template_dir: str = "templates",
        output_dir: str = "output",
    ):
        self.report_config = report_config
        self.template_dir = template_dir
        self.output_dir = output_dir

        # Build the agent list in pipeline order.
        # DataFetcher expects a flat dict mapping db_name -> {"url": ...}
        # The full YAML has a "connections" wrapper, so we extract it here.
        connections = databases_config.get("connections", databases_config)
        self.agents = [
            DataFetcher("data_fetcher", databases_config=connections),
            DataCleaner("data_cleaner"),
            ReportGenerator(
                "report_generator",
                template_dir=template_dir,
                output_dir=output_dir,
            ),
            PushSender("push_sender", channels_config=channels_config),
        ]

    def run(self) -> PipelineContext:
        """Execute the full pipeline and return the final context."""
        params = get_template_vars()
        context = PipelineContext(
            report_config=self.report_config,
            params=params,
        )

        for agent in self.agents:
            logger.info("Running agent: %s", agent.name)
            context = agent.run(context)

        return context


def run_report(
    report_config_path: str,
    databases_config_path: str = "config/databases.yaml",
    channels_config_path: str = "config/push_channels.yaml",
    template_dir: str = "templates",
    output_dir: str = "output",
) -> PipelineContext:
    """Load configs from YAML files, build and run the orchestrator.

    Args:
        report_config_path: Path to the report YAML config.
        databases_config_path: Path to the databases YAML config.
        channels_config_path: Path to the push channels YAML config.
        template_dir: Directory containing Jinja2 templates.
        output_dir: Directory for generated report files.

    Returns:
        The PipelineContext after all agents have run.
    """
    report_config = load_yaml(report_config_path)
    databases_config = load_yaml(databases_config_path)
    channels_config = load_yaml(channels_config_path)

    orchestrator = PipelineOrchestrator(
        report_config=report_config,
        databases_config=databases_config,
        channels_config=channels_config,
        template_dir=template_dir,
        output_dir=output_dir,
    )

    return orchestrator.run()
