"""PipelineContext and BaseAgent -- the backbone of the agent pipeline."""

import time
import traceback
from abc import ABC, abstractmethod

from utils.logger import setup_logger


class PipelineContext(dict):
    """Shared context passed through every agent in the pipeline.

    Inherits from ``dict`` so it can carry arbitrary extra keys, while
    pre-seeding the six keys that the standard pipeline relies on.
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.setdefault("data", {})
        self.setdefault("params", {})
        self.setdefault("kpis", {})
        self.setdefault("push_result", {})
        self.setdefault("report_path", None)
        self.setdefault("report_config", {})


class BaseAgent(ABC):
    """Abstract base class for all pipeline agents.

    Sub-classes must implement :meth:`execute`.
    """

    def __init__(self, name: str):
        self.name = name
        self.logger = setup_logger(f"agent.{name}")

    @abstractmethod
    def execute(self, context: PipelineContext) -> PipelineContext:
        """Perform the agent's work and return the (possibly mutated) context."""
        ...

    def run(self, context: PipelineContext) -> PipelineContext:
        """Execute with timing, logging, and error handling.

        * Logs ``[name] Started`` at INFO level.
        * Logs ``[name] Completed in X.XXs`` on success.
        * Logs the full traceback at ERROR level on failure, then re-raises.
        """
        self.logger.info("[%s] 开始执行", self.name)
        start = time.perf_counter()
        try:
            result = self.execute(context)
            elapsed = time.perf_counter() - start
            self.logger.info("[%s] 执行完成，耗时 %.2f 秒", self.name, elapsed)
            return result
        except Exception:
            elapsed = time.perf_counter() - start
            self.logger.error(
                "[%s] 执行失败，耗时 %.2f 秒:\n%s",
                self.name,
                elapsed,
                traceback.format_exc(),
            )
            raise
