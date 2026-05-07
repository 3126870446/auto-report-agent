"""Tests for agents.base module (PipelineContext and BaseAgent)."""

import logging
from unittest.mock import patch

import pytest

from agents.base import BaseAgent, PipelineContext


# ---------------------------------------------------------------------------
# PipelineContext tests
# ---------------------------------------------------------------------------


class TestPipelineContext:
    """Tests for the PipelineContext class."""

    def test_pipeline_context_init(self):
        """Default keys are initialised with expected empty / None values."""
        ctx = PipelineContext()

        assert "data" in ctx
        assert isinstance(ctx["data"], dict)
        assert ctx["data"] == {}

        assert "params" in ctx
        assert isinstance(ctx["params"], dict)
        assert ctx["params"] == {}

        assert "kpis" in ctx
        assert isinstance(ctx["kpis"], dict)
        assert ctx["kpis"] == {}

        assert "push_result" in ctx
        assert isinstance(ctx["push_result"], dict)
        assert ctx["push_result"] == {}

        assert "report_path" in ctx
        assert ctx["report_path"] is None

        assert "report_config" in ctx
        assert isinstance(ctx["report_config"], dict)
        assert ctx["report_config"] == {}

    def test_pipeline_context_setdefault(self):
        """setdefault should leave an existing value unchanged and insert the default otherwise."""
        ctx = PipelineContext()

        # Pre-existing key -- should not be overwritten
        ctx["data"]["source"] = "db"
        result = ctx.setdefault("data", {"other": True})
        assert result == {"source": "db"}
        assert ctx["data"] == {"source": "db"}

        # New key
        result = ctx.setdefault("extra", 42)
        assert result == 42
        assert ctx["extra"] == 42

    def test_pipeline_context_is_dict(self):
        """PipelineContext is a proper dict subclass."""
        ctx = PipelineContext()
        assert isinstance(ctx, dict)

        ctx["custom_key"] = "custom_value"
        assert ctx["custom_key"] == "custom_value"

    def test_pipeline_context_kwargs(self):
        """Kwargs passed to the constructor are available in the context."""
        ctx = PipelineContext(data={"rows": [1, 2]}, params={"k": "v"})
        assert ctx["data"] == {"rows": [1, 2]}
        assert ctx["params"] == {"k": "v"}


# ---------------------------------------------------------------------------
# Dummy agent for testing BaseAgent
# ---------------------------------------------------------------------------


class DummyAgent(BaseAgent):
    """Concrete subclass used purely for testing."""

    def execute(self, context: PipelineContext) -> PipelineContext:
        context["dummy_ran"] = True
        return context


class FailingAgent(BaseAgent):
    """Agent whose execute always raises."""

    def execute(self, context: PipelineContext) -> PipelineContext:  # noqa: D401
        raise RuntimeError("boom")


# ---------------------------------------------------------------------------
# BaseAgent tests
# ---------------------------------------------------------------------------


class TestBaseAgent:
    """Tests for the BaseAgent abstract base class."""

    def test_base_agent_execute(self):
        """DummyAgent.execute is called and context is passed through."""
        agent = DummyAgent(name="dummy")
        ctx = PipelineContext()
        result = agent.run(ctx)

        assert result is ctx
        assert ctx["dummy_ran"] is True

    def test_base_agent_logs(self):
        """Constructor creates a logger with the expected name."""
        agent = DummyAgent(name="test_agent")
        assert isinstance(agent.logger, logging.Logger)
        assert agent.logger.name == "agent.test_agent"

    def test_base_agent_run_logs_start_and_complete(self):
        """run() emits INFO logs for start and completion."""
        agent = DummyAgent(name="timed")
        ctx = PipelineContext()

        with patch.object(agent.logger, "info") as mock_info:
            agent.run(ctx)

        messages = [call.args[0] for call in mock_info.call_args_list]
        assert any("Started" in m for m in messages), f"Missing 'Started' in {messages}"
        assert any("Completed" in m for m in messages), f"Missing 'Completed' in {messages}"

    def test_base_agent_run_logs_error_and_reraises(self):
        """run() logs the exception and re-raises it."""
        agent = FailingAgent(name="failing")
        ctx = PipelineContext()

        with patch.object(agent.logger, "error") as mock_error:
            with pytest.raises(RuntimeError, match="boom"):
                agent.run(ctx)

        mock_error.assert_called_once()
        error_msg = mock_error.call_args[0][0]
        assert "Failed" in error_msg or "failed" in error_msg
