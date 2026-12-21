"""Điều khiển thao tác trong sự kiện Tặng quà hằng ngày."""

import time

from dctq_auto.tasks.common.battle.battle_utils import click_match


_POLL_TIMEOUT_SECONDS = 180


def run(worker, account, device, log, poller) -> bool:
    """Nhận quà trong thời gian polling rồi thoát sự kiện."""
    context = {
        "worker": worker,
        "account": account,
        "device": device,
        "log": log,
        "label": "Tặng quà hằng ngày",
        "state": "waiting_entry",
    }
    deadline = None

    log(f"[{account.display_name}] [Tặng quà hằng ngày] Bắt đầu xử lý.")

    while True:
        if (
            context["state"] == "mien_phi"
            and deadline is not None
            and time.monotonic() >= deadline
        ):
            context["state"] = "exiting"
            log(
                f"[{account.display_name}] [Tặng quà hằng ngày] "
                "Đã hết thời gian polling; chuyển sang thoát sự kiện."
            )

        observation = poller.poll(context)
        if observation is None:
            log(
                f"[{account.display_name}] [Tặng quà hằng ngày] "
                "Không lấy được trạng thái màn hình."
            )
            return False

        if context["state"] == "waiting_entry":
            found = observation.get("tang_qua_hang_ngay")
            if found is None:
                continue

            context["state"] = "mien_phi"
            deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS
            log(
                f"[{account.display_name}] [Tặng quà hằng ngày] "
                "Đã vào sự kiện; bắt đầu quét nhận quà."
            )
            continue

        if context["state"] == "mien_phi":
            for key in ("an_cho_trong_de_thoat", "tang_qua_hang_ngay"):
                found = observation.get(key)
                if found is None:
                    continue

                x, y = click_match(device, found)
                log(
                    f"[{account.display_name}] [Tặng quà hằng ngày] "
                    f"Click {key} tại ({x}, {y})."
                )
            continue

        if context["state"] == "exiting":
            if observation.get("main_hoat_dong") is not None:
                poller.finish(context, "success", "Hoàn thành")
                log(
                    f"[{account.display_name}] [Tặng quà hằng ngày] "
                    "Đã xác nhận thoát về màn hình Hoạt động."
                )
                return True

            found = observation.get("thoat")
            if found is not None:
                x, y = click_match(device, found)
                log(
                    f"[{account.display_name}] [Tặng quà hằng ngày] "
                    f"Click Thoát tại ({x}, {y})."
                )
