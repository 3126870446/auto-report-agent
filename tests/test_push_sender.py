"""Tests for agents.push_sender module."""

from unittest.mock import MagicMock, patch

import pytest

from agents.base import PipelineContext
from agents.push_sender import PushSender


class TestPushSender:
    """Tests for the PushSender agent."""

    def _make_context(self):
        """Create a PipelineContext with push-relevant data populated."""
        ctx = PipelineContext()
        ctx["report_config"] = {
            "report_name": "Test Sales Report",
            "push": {
                "channel": "wechat_work",
            },
        }
        ctx["params"] = {"today": "2026-05-07"}
        ctx["kpis"] = [
            {"name": "Orders", "value": 25, "display_value": "25"},
            {"name": "GMV", "value": 2500.0, "display_value": "¥2,500.00"},
        ]
        ctx["report_path"] = "/path/to/report.html"
        return ctx

    def _make_channels_config(self):
        """Return a typical channels configuration dict."""
        return {
            "channels": {
                "wechat_work": {
                    "type": "wechat_work",
                    "webhook_url": "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=xxx",
                },
            }
        }

    @patch("agents.push_sender.requests.post")
    def test_push_sender_sends_markdown(self, mock_post):
        """PushSender should POST a markdown payload to WeChat Work and set success=True."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"errcode": 0}
        mock_post.return_value = mock_response

        ctx = self._make_context()
        channels_config = self._make_channels_config()

        agent = PushSender(name="test_push", channels_config=channels_config)
        result = agent.execute(ctx)

        # Verify push_result
        assert result["push_result"]["success"] is True

        # Verify requests.post was called once
        mock_post.assert_called_once()

        # Verify the call arguments
        call_kwargs = mock_post.call_args
        assert call_kwargs[1]["timeout"] == 10

        payload = call_kwargs[1]["json"]
        assert payload["msgtype"] == "markdown"
        content = payload["markdown"]["content"]
        assert "Test Sales Report" in content
        assert "2026-05-07" in content
        assert "Orders" in content
        assert "GMV" in content
        assert "/path/to/report.html" in content

    @patch("agents.push_sender.requests.post")
    def test_push_sender_handles_failure(self, mock_post):
        """PushSender should catch all errors and set success=False without raising."""
        mock_post.side_effect = Exception("Network error")

        ctx = self._make_context()
        channels_config = self._make_channels_config()

        agent = PushSender(name="test_push", channels_config=channels_config)

        # Should NOT raise
        result = agent.execute(ctx)

        assert result["push_result"]["success"] is False

    @patch("agents.push_sender.requests.post")
    def test_push_sender_handles_api_error(self, mock_post):
        """PushSender should treat errcode != 0 as a failure."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"errcode": 93000, "errmsg": "invalid webhook url"}
        mock_post.return_value = mock_response

        ctx = self._make_context()
        channels_config = self._make_channels_config()

        agent = PushSender(name="test_push", channels_config=channels_config)
        result = agent.execute(ctx)

        assert result["push_result"]["success"] is False

    def test_push_sender_no_channel_configured(self):
        """PushSender should handle missing push channel gracefully."""
        ctx = PipelineContext()
        ctx["report_config"] = {"report_name": "Test Report"}
        ctx["params"] = {"today": "2026-05-07"}
        ctx["kpis"] = []
        ctx["report_path"] = "/path/to/report.html"

        channels_config = self._make_channels_config()
        agent = PushSender(name="test_push", channels_config=channels_config)
        result = agent.execute(ctx)

        assert result["push_result"]["success"] is False
        assert result["push_result"]["reason"] == "no channel"

    @patch("agents.push_sender.requests.post")
    def test_push_sender_channel_not_found(self, mock_post):
        """PushSender should handle channel name not found in channels_config."""
        ctx = self._make_context()
        ctx["report_config"]["push"]["channel"] = "nonexistent_channel"

        channels_config = self._make_channels_config()
        agent = PushSender(name="test_push", channels_config=channels_config)
        result = agent.execute(ctx)

        assert result["push_result"]["success"] is False
        mock_post.assert_not_called()
