"""PushSender agent -- delivers reports via configured push channels."""

import traceback

import requests

from agents.base import BaseAgent, PipelineContext


class PushSender(BaseAgent):
    """Agent that sends reports to external channels (e.g. WeChat Work webhook).

    Reads ``report_config`` from the pipeline context for push channel settings,
    looks up the channel in ``channels_config``, and dispatches accordingly.
    Push failures are logged but never raised -- the agent always returns
    a context with ``push_result`` indicating success or failure.
    """

    def __init__(self, name: str, channels_config: dict):
        super().__init__(name)
        self.channels_config = channels_config

    def execute(self, context: PipelineContext) -> PipelineContext:
        # 1. Get push channel name from context
        report_config = context.get("report_config", {})
        push_config = report_config.get("push")
        if not push_config or not push_config.get("channel"):
            self.logger.warning("[%s] No push channel configured", self.name)
            context["push_result"] = {"success": False, "reason": "no channel"}
            return context

        channel_name = push_config["channel"]

        # 2. Look up channel config
        channels = self.channels_config.get("channels", {})
        channel_cfg = channels.get(channel_name)
        if channel_cfg is None:
            self.logger.error(
                "[%s] Channel '%s' not found in channels_config", self.name, channel_name
            )
            context["push_result"] = {"success": False, "reason": "channel not found"}
            return context

        # 3. Dispatch by channel type
        channel_type = channel_cfg.get("type", "")
        try:
            if channel_type == "wechat_work":
                self._send_wechat_work(channel_cfg, context)
            else:
                self.logger.error("[%s] Unsupported channel type: '%s'", self.name, channel_type)
                context["push_result"] = {"success": False, "reason": "unsupported channel type"}
                return context
        except Exception:
            self.logger.error("[%s] Push failed:\n%s", self.name, traceback.format_exc())
            context["push_result"] = {"success": False, "reason": "push failed"}
            return context

        context["push_result"] = {"success": True}
        return context

    # ------------------------------------------------------------------
    # Channel-specific senders
    # ------------------------------------------------------------------

    def _send_wechat_work(self, channel_cfg: dict, context: PipelineContext) -> None:
        """Send a markdown message to a WeChat Work webhook.

        Raises on any failure so the caller can catch and handle uniformly.
        """
        webhook_url = channel_cfg["webhook_url"]

        report_config = context.get("report_config", {})
        report_name = report_config.get("report_name", "Report")
        today = context.get("params", {}).get("today", "")
        kpis = context.get("kpis", [])
        report_path = context.get("report_path", "")

        # Build KPI summary lines
        kpi_lines = []
        for kpi in kpis:
            name = kpi.get("name", "")
            display = kpi.get("display_value", str(kpi.get("value", "")))
            kpi_lines.append(f"> **{name}**: {display}")

        kpi_block = "\n".join(kpi_lines)

        content = f"# {report_name}\n> {today}\n\n{kpi_block}\n\n[View Report]({report_path})"

        payload = {
            "msgtype": "markdown",
            "markdown": {
                "content": content,
            },
        }

        resp = requests.post(webhook_url, json=payload, timeout=10)
        resp_json = resp.json()
        errcode = resp_json.get("errcode", 0)
        if errcode != 0:
            errmsg = resp_json.get("errmsg", "unknown error")
            raise RuntimeError(f"WeChat Work API error {errcode}: {errmsg}")

        self.logger.info("[%s] WeChat Work push succeeded", self.name)
