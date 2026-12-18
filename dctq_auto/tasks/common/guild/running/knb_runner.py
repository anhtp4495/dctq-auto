"""Runner đóng góp KNB."""

import logging
import time

from dctq_auto.config.constants import (
    _STEP_QUAN_DOAN_DONG_GOP_KNB,
    _TEMPLATE_QUAN_DOAN_CHUA_DU_DIEU_KIEN_DONG_GOP_KNB,
    _TEMPLATE_QUAN_DOAN_DONG_GOP_10_KNB,
    _TEMPLATE_QUAN_DOAN_DONG_GOP_20_KNB,
    _TEMPLATE_QUAN_DOAN_DONG_GOP_KNB,
    _TEMPLATE_QUAN_DOAN_DONG_MAN_HINH_GOP_KNB,
    _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
)
from dctq_auto.tasks.common.battle.battle_utils import click_match
from dctq_auto.vision.template_store import get_templates


_POLL_TIMEOUT_SECONDS = 60
MAX_DONATE = 3


class KnbRunner:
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
            _TEMPLATE_QUAN_DOAN_CHUA_DU_DIEU_KIEN_DONG_GOP_KNB,
            _TEMPLATE_QUAN_DOAN_DONG_GOP_10_KNB,
            _TEMPLATE_QUAN_DOAN_DONG_GOP_20_KNB,
            _TEMPLATE_QUAN_DOAN_DONG_GOP_KNB,
            _TEMPLATE_QUAN_DOAN_DONG_MAN_HINH_GOP_KNB,
        )
        context["templates"] = get_templates(template_names)
        context["state"] = "entry"
        donate_count = 0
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
                deadline = float("inf")
                continue

            if not worker._wait_if_paused():
                log(f"[{account.display_name}] Đóng góp KNB đã dừng theo yêu cầu.")
                return False

            observation = self.poller.poll(context)
            if observation is None:
                return False

            if context["state"] == "entry":
                if observation.get("entry_match") is not None:
                    context["state"] = "donate"
                continue

            if context["state"] == "donate":
                if observation.get("insufficient_conditions") is not None:
                    log(
                        f"[{account.display_name}] [Quân đoàn] [KNB] "
                        "Không đủ điều kiện đóng góp; chuyển sang thoát màn hình."
                    )
                    context["state"] = "exiting"
                    continue

                if donate_count >= MAX_DONATE:
                    context["state"] = "exiting"
                    continue

                entry_donate = observation.get("entry_donate")
                if entry_donate is not None:
                    x, y = click_match(device, entry_donate)
                    donate_count += 1
                    log(
                        f"[{account.display_name}] [Quân đoàn] [KNB] "
                        f"Click trung điểm nút đóng góp tại ({x}, {y}); "
                        f"lần {donate_count}/{MAX_DONATE}."
                    )
                    continue

                donate_match = observation.get("donate")
                if donate_match is not None:
                    x, y = click_match(device, donate_match)
                    log(
                        f"[{account.display_name}] [Quân đoàn] [KNB] "
                        f"Click trung điểm nút xác nhận tại ({x}, {y}); "
                        f"lần {donate_count}/{MAX_DONATE}."
                    )
                    continue
                log(
                    f"[{account.display_name}] [Quân đoàn] [KNB] "
                    f"Số KNB yêu cầu vượt quá 10, 20; chuyển sang state exiting."
                )
                context["state"] = "exiting"
                continue

            if context["state"] == "exiting":
                close_match = observation.get("close_donation_screen")
                if close_match is None:
                    self.poller.finish(context, "success", "Đã hoàn thành")
                    log(f"[{account.display_name}] [Quân đoàn] [KNB] đóng góp hoàn tất.")
                    return True

                x, y = click_match(device, close_match)
                log(
                    f"[{account.display_name}] [Quân đoàn] [KNB] "
                    f"Click trung điểm nút đóng màn hình đóng góp tại ({x}, {y})."
                )
                continue

            raise ValueError(
                f"State đóng góp KNB không hợp lệ: {context['state']}"
            )
