"""Runner nhận Túi phúc Quân đoàn."""

import logging
import time

from dctq_auto.config.constants import (
    _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
    _TEMPLATE_QUAN_DOAN_MAN_HINH_NHAN_TUI_PHUC,
    _TEMPLATE_QUAN_DOAN_CHUA_NHAN_TUI_PHUC,
    _TEMPLATE_QUAN_DOAN_DA_NHAN_TUI_PHUC,
    _TEMPLATE_QUAN_DOAN_TUI_PHUC_KNB,
    _TEMPLATE_QUAN_DOAN_TUI_PHUC_TRUONG_THANH,
    _TEMPLATE_QUAN_DOAN_TUI_PHUC_TUONG,
    _TEMPLATE_QUAN_DOAN_TUI_PHUC_CHI_TIET,
    _TEMPLATE_QUAN_DOAN_DONG_MAN_HINH_TUI_PHUC,
)
from dctq_auto.tasks.common.battle.battle_utils import click_match
from dctq_auto.vision.template_store import get_templates


_POLL_TIMEOUT_SECONDS = 60


class LuckyBagRunner:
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
            _TEMPLATE_QUAN_DOAN_MAN_HINH_NHAN_TUI_PHUC,
            _TEMPLATE_QUAN_DOAN_CHUA_NHAN_TUI_PHUC,
            _TEMPLATE_QUAN_DOAN_DA_NHAN_TUI_PHUC,
            _TEMPLATE_QUAN_DOAN_TUI_PHUC_KNB,
            _TEMPLATE_QUAN_DOAN_TUI_PHUC_TRUONG_THANH,
            _TEMPLATE_QUAN_DOAN_TUI_PHUC_TUONG,
            _TEMPLATE_QUAN_DOAN_TUI_PHUC_CHI_TIET,
            _TEMPLATE_QUAN_DOAN_DONG_MAN_HINH_TUI_PHUC,
            _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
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
                deadline = float("inf")
                continue

            if not worker._wait_if_paused():
                log(f"[{account.display_name}] Túi phúc đã dừng theo yêu cầu.")
                return False

            observation = self.poller.poll(context)
            if observation is None:
                return False

            state = context["state"]

            if state == "entry":
                receive_screen = observation.get("receive_screen")
                if receive_screen is not None:
                    context["state"] = "receive_knb"
                    continue

                entry_luckybag = observation.get("not_received") or observation.get("received")
                if entry_luckybag is not None:
                    x, y = click_match(device, entry_luckybag)
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Túi phúc] "
                        f"Click trung điểm lối vào Túi phúc tại ({x}, {y})."
                    )
                continue

            if state in {"receive_knb", "receive_weapon", "receive_champion"}:
                receive_key_by_state = {
                    "receive_knb": ("tui_phuc_knb", "receive_weapon"),
                    "receive_weapon": ("tui_phuc_truong_thanh", "receive_champion"),
                    "receive_champion": ("tui_phuc_tuong", "exiting"),
                }
                receive_key, next_state = receive_key_by_state[state]
                receive_match = observation.get(receive_key)
                if receive_match is not None:
                    x, y = click_match(device, receive_match)
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Túi phúc] "
                        f"Click nhận {receive_key} tại ({x}, {y})."
                    )
                    context["state"] = next_state
                    continue

                detail_match = observation.get("chi_tiet")
                if detail_match is not None:
                    x, y = click_match(device, detail_match)
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Túi phúc] "
                        f"Click trung điểm Chi tiết tại ({x}, {y})."
                    )
                    continue

                close_match = observation.get("dong_man_hinh_tui_phuc")
                if close_match is not None:
                    x, y = click_match(device, close_match)
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Túi phúc] "
                        f"Click trung điểm đóng màn hình Túi phúc tại ({x}, {y})."
                    )
                continue

            if state == "exiting":
                if observation.get("guild_main") is not None:
                    self.poller.finish(context, "success", "Đã hoàn thành")
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Túi phúc] "
                        "Đã trở về màn hình chính Quân đoàn."
                    )
                    return True

                close_match = observation.get("dong_man_hinh_tui_phuc")
                if close_match is not None:
                    x, y = click_match(device, close_match)
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Túi phúc] "
                        f"Click trung điểm đóng màn hình Túi phúc tại ({x}, {y})."
                    )
                    continue
                continue

            raise ValueError(f"State Túi phúc không hợp lệ: {state}")
