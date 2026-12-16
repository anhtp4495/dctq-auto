"""Compatibility base for daily mission poller workflows."""

import logging

from dctq_auto.tasks.common.poller import BasePoller


class BaseDailyMissionPoller(BasePoller):
    """Retain the progress naming and lifecycle logs used by daily missions."""

    poll_interval = 1.0

    def start(self, context) -> None:
        logging.getLogger("dctq_auto.poller").log_format(
            logging.INFO,
            context["worker"]._serial or "unknown-device",
            context["account"].display_name,
            context.get("label", self.category_key),
            "Bắt đầu",
        )

    def _ensure_progress(self, context) -> None:
        context.setdefault(
            "progress_name",
            f"Nhiệm vụ hằng ngày - {context.get('label', self.category_key)}",
        )
        super()._ensure_progress(context)

    def finish(self, context, status: str, message: str) -> None:
        context["log_poller_lifecycle"] = True
        super().finish(context, status, message)
