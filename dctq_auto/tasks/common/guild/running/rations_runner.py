"""Runner đóng góp Lương thảo."""

import logging
import time

from dctq_auto.config.constants import (
    _TEMPLATE_QUAN_DOAN_CHUA_DONG_GOP_LUONG_THAO,
    _TEMPLATE_QUAN_DOAN_DA_DONG_GOP_LUONG_THAO,
    _TEMPLATE_QUAN_DOAN_LAY_THEM_LUONG_THAO_KNB,
    _TEMPLATE_QUAN_DOAN_XAC_NHAN_DUNG_NHANH,
    _TEMPLATE_QUAN_DOAN_LUONG_THAO_DONG_GOP,
    _TEMPLATE_QUAN_DOAN_DONG_MAN_HINH_DONG_GOP_LUONG_THAO,
    _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
)
from dctq_auto.tasks.common.battle.battle_utils import click_match
from dctq_auto.vision.template_store import get_templates


_POLL_TIMEOUT_SECONDS = 60


class RationsRunner:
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
            _TEMPLATE_QUAN_DOAN_CHUA_DONG_GOP_LUONG_THAO,
            _TEMPLATE_QUAN_DOAN_DA_DONG_GOP_LUONG_THAO,
            _TEMPLATE_QUAN_DOAN_LAY_THEM_LUONG_THAO_KNB,
            _TEMPLATE_QUAN_DOAN_XAC_NHAN_DUNG_NHANH,
            _TEMPLATE_QUAN_DOAN_LUONG_THAO_DONG_GOP,
            _TEMPLATE_QUAN_DOAN_DONG_MAN_HINH_DONG_GOP_LUONG_THAO,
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
                log(
                    f"[{account.display_name}] "
                    "Đóng góp Lương thảo đã dừng theo yêu cầu."
                )
                return False

            observation = self.poller.poll(context)
            if observation is None:
                return False

            if context["state"] == "entry":
                if observation.get("entry_match") is not None:
                    context["state"] = "donate"
                continue

            if context["state"] == "donate":
                if observation.get("donated") is not None:
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Lương thảo] "
                        "Đã đóng góp Lương thảo; chuyển sang thoát màn hình."
                    )
                    context["state"] = "exiting"
                    continue

                if observation.get("buy_rations") is not None:
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Lương thảo] "
                        "Xuất hiện lựa chọn lấy thêm Lương thảo bằng KNB; "
                        "chuyển sang thoát màn hình."
                    )
                    context["state"] = "exiting"
                    continue

                donate = observation.get("donate")
                if donate is not None:
                    x, y = click_match(device, donate)
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Lương thảo] "
                        f"Click trung điểm xác nhận Đóng góp tại ({x}, {y})."
                    )
                    context["state"] = "post_donate"
                    continue

                not_donated = observation.get("not_donated")
                if not_donated is not None:
                    x, y = click_match(device, not_donated)
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Lương thảo] "
                        f"Click trung điểm nút đóng góp tại ({x}, {y})."
                    )

                confirm_match = observation.get("confirm_stop_quickly")
                if confirm_match is not None:
                    x, y = click_match(device, confirm_match)
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Lương thảo] "
                        f"Click trung điểm xác nhận Dùng nhanh tại ({x}, {y})."
                    )
                continue

            if context["state"] == "post_donate":
                confirm_match = observation.get("confirm_stop_quickly")
                if confirm_match is not None:
                    x, y = click_match(device, confirm_match)
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Lương thảo] "
                        f"Click trung điểm xác nhận Dùng nhanh tại ({x}, {y})."
                    )
                    continue
                context["state"] = "exiting"
                continue

            if context["state"] == "exiting":
                close_match = observation.get("close_donation_screen")
                if close_match is not None:
                    x, y = click_match(device, close_match)
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Lương thảo] "
                        f"Click trung điểm nút đóng màn hình tại ({x}, {y})."
                    )
                    continue

                if observation.get("donated") is not None:
                    self.poller.finish(context, "success", "Đã hoàn thành")
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Lương thảo] "
                        "Đã xác nhận đóng góp và hoàn tất thoát màn hình."
                    )
                    return True

                log(
                    f"[{account.display_name}] [Quân đoàn] [Lương thảo] "
                    "Không tìm thấy nút đóng hoặc trạng thái đã đóng góp."
                )
                return False

            raise ValueError(
                f"State đóng góp Lương thảo không hợp lệ: {context['state']}"
            )
