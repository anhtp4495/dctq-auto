"""Runner báo danh Quân đoàn."""

import logging
import time

from dctq_auto.config.constants import (
    _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
    _TEMPLATE_QUAN_DOAN_DA_BAO_DANH,
)
from dctq_auto.tasks.common.battle.battle_utils import click_match
from dctq_auto.vision.template_store import get_templates


_POLL_TIMEOUT_SECONDS = 60


class DailyCheckInRunner:
    def __init__(self, poller):
        self.poller = poller

    def run(self, context):
        account = context["account"]
        log = context["log"]
        worker = context["worker"]
        device = context["device"]
        serial = (
            getattr(device, "_serial", None)
            or getattr(worker, "_serial", None)
            or "unknown-device"
        )
        poller_logger = logging.getLogger("dctq_auto.guild")
        template_names = (
            _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
            _TEMPLATE_QUAN_DOAN_DA_BAO_DANH,
        )
        context["templates"] = get_templates(template_names)
        context["state"] = "entry"
        deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS

        while True:
            if context["state"] == "exiting":
                self.poller.finish(context, "success", "Đã hoàn thành")
                return True

            if time.monotonic() >= deadline:
                poller_logger.log_format(
                    logging.ERROR,
                    serial,
                    account.display_name,
                    context["label"],
                    f"Kết thúc: failed - quá thời gian polling {_POLL_TIMEOUT_SECONDS} giây",
                )
                context["state"] = "exiting"
                continue

            if not worker._wait_if_paused():
                log(f"[{account.display_name}] Tác vụ Báo danh đã dừng theo yêu cầu.")
                return False

            observation = self.poller.poll(context)
            if observation is None:
                return False

            if context["state"] == "entry":
                if observation.get("entry_match") is not None:
                    context["state"] = "check_in"
                continue

            if context["state"] == "check_in":
                checked_in = observation.get("checked_in")
                if checked_in is not None:
                    x, y = click_match(device, checked_in)
                    log(
                        f"[{account.display_name}] Click trung điểm Báo danh tại ({x}, {y})."
                    )
                    context["state"] = "exiting"
                    continue

                not_checked_in = observation.get("not_checked_in")
                if not_checked_in is not None:
                    x, y = click_match(device, not_checked_in)
                    log(
                        f"[{account.display_name}] Click trung điểm search_rect "
                        f"template chưa báo danh tại ({x}, {y})."
                    )
