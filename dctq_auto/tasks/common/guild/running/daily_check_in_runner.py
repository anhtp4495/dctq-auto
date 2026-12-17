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
            if not worker._wait_if_paused():
                log(f"[{account.display_name}] Tác vụ Báo danh đã dừng theo yêu cầu.")
                return False

            observation = self.poller.poll(context)
            if observation is None:
                return False
            if observation == "completed":
                return True
            if observation.get("transitioned"):
                continue

            if context["state"] == "check_in":
                if observation.get("match") is not None:
                    x, y = click_match(context["device"], observation["match"])
                    log(
                        f"[{account.display_name}] Click trung điểm search_rect "
                        f"template đã báo danh tại ({x}, {y})."
                    )
                    context["state"] = "exiting"
                continue

            if context["state"] == "exiting":
                raise ValueError(
                    "Poller Báo danh trả observation thay vì completed "
                    "trong state exiting."
                )

        log(
            f"[{account.display_name}] [Quân đoàn] [Báo danh] "
            "Quá thời gian polling tối đa 3 phút; giữ nguyên step."
        )
        return False
