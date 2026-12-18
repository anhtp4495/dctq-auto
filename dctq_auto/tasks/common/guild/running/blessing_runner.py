"""Runner Cầu vận."""

import logging
import time

from dctq_auto.config.constants import (
    _TEMPLATE_QUAN_DOAN_CAU_VAN,
    _TEMPLATE_QUAN_DOAN_CO_THE_CAU_VAN,
    _TEMPLATE_QUAN_DOAN_HET_LUOT_CAU_VAN1,
    _TEMPLATE_QUAN_DOAN_HET_LUOT_CAU_VAN2,
    _TEMPLATE_QUAN_DOAN_THOAT_MAN_HINH_CAU_VAN,
)
from dctq_auto.tasks.common.battle.battle_utils import click_match
from dctq_auto.vision.template_store import get_templates


_POLL_TIMEOUT_SECONDS = 60


class BlessingRunner:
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
            _TEMPLATE_QUAN_DOAN_CAU_VAN,
            _TEMPLATE_QUAN_DOAN_CO_THE_CAU_VAN,
            _TEMPLATE_QUAN_DOAN_HET_LUOT_CAU_VAN1,
            _TEMPLATE_QUAN_DOAN_HET_LUOT_CAU_VAN2,
            _TEMPLATE_QUAN_DOAN_THOAT_MAN_HINH_CAU_VAN,
        )
        context["templates"] = get_templates(template_names)
        context["state"] = "entry"
        deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS

        while True:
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
                log(f"[{account.display_name}] Tác vụ Cầu vận đã dừng theo yêu cầu.")
                return False

            observation = self.poller.poll(context)
            if observation is None:
                return False

            if context["state"] == "entry":
                entry_match = observation.get("entry_match")
                if entry_match is not None:
                    x, y = click_match(device, entry_match)
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Cầu vận] "
                        f"Click lối vào Cầu vận tại ({x}, {y})."
                    )
                    context["state"] = "bless"
                continue

            if context["state"] == "bless":
                if (
                    observation.get("no_turns_1") is not None
                    or observation.get("no_turns_2") is not None
                ):
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Cầu vận] "
                        "Đã hết lượt Cầu vận; chuyển sang thoát màn hình."
                    )
                    context["state"] = "exiting"
                    continue

                can_bless = observation.get("can_bless")
                if can_bless is not None:
                    x, y = click_match(device, can_bless)
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Cầu vận] "
                        f"Click trung điểm Cầu vận tại ({x}, {y})."
                    )
                continue

            if context["state"] == "exiting":
                close_match = observation.get("close_blessing_screen")
                if close_match is not None:
                    x, y = click_match(device, close_match)
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Cầu vận] "
                        f"Click trung điểm nút thoát màn hình tại ({x}, {y})."
                    )
                    continue

                self.poller.finish(context, "success", "Đã hoàn thành")
                log(
                    f"[{account.display_name}] [Quân đoàn] [Cầu vận] "
                    "Đã thoát màn hình Cầu vận."
                )
                return True

            raise ValueError(f"State Cầu vận không hợp lệ: {context['state']}")
