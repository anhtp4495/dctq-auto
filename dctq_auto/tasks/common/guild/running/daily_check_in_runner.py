"""Runner báo danh Quân đoàn."""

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
        template_names = (
            _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
            _TEMPLATE_QUAN_DOAN_DA_BAO_DANH,
        )
        context["templates"] = get_templates(template_names)
        context["state"] = "entry"
        deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS

        while time.monotonic() < deadline:
            if context["state"] == "exiting":
                return True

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
                if observation.get("checked_in") is not None:
                    context["state"] = "exiting"
                    continue

                not_checked_in = observation.get("not_checked_in")
                if not_checked_in is not None:
                    x, y = click_match(context["device"], not_checked_in)
                    log(
                        f"[{account.display_name}] Click trung điểm search_rect "
                        f"template chưa báo danh tại ({x}, {y})."
                    )

        log(
            f"[{account.display_name}] [Quân đoàn] [Báo danh] "
            "Quá thời gian polling tối đa 3 phút; giữ nguyên step."
        )
        return False
