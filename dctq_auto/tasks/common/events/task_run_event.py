"""Điều khiển thao tác trong các sự kiện dùng chung."""

import time

from dctq_auto.tasks.common.battle.battle_utils import click_match
from dctq_auto.tasks.common.events.polling.military_terrain_model_poller import (
    MilitaryTerrainModelPoller,
)


_POLL_TIMEOUT_SECONDS = 180


def run(worker, account, device, log) -> bool:
    """Chạy Sa Bàn Diễn Võ và xác nhận thành công khi về màn hình chính."""
    context = {
        "worker": worker,
        "account": account,
        "device": device,
        "log": log,
    }
    try:
        poller = MilitaryTerrainModelPoller()
    except Exception as exc:
        log(f"[{account.display_name}] [Sa bàn diễn võ] Không khởi tạo được poller: {exc}")
        return False

    log(f"[{account.display_name}] [Sa bàn diễn võ] Bắt đầu xử lý.")
    deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS

    while time.monotonic() < deadline:
        if not worker._wait_if_paused():
            log(f"[{account.display_name}] [Sa bàn diễn võ] Đã dừng khi polling.")
            return False

        time.sleep(poller.poll_interval)
        observation = poller.check(context)
        if observation is None:
            log(f"[{account.display_name}] [Sa bàn diễn võ] Không lấy được trạng thái màn hình.")
            return False

        if poller.state == "waiting_main_entry":
            found = observation.get("main_sa_ban_dien_vo")
            if found is None:
                continue
            x, y = click_match(device, found)
            log(
                f"[{account.display_name}] [Sa bàn diễn võ] "
                f"Click lối vào tại ({x}, {y})."
            )
            poller.state = "waiting_entry"
            continue

        if poller.state == "waiting_entry":
            found = observation.get("loi_vao")
            if found is None:
                continue
            x, y = click_match(device, found)
            log(
                f"[{account.display_name}] [Sa bàn diễn võ] "
                f"Click Lối vào tại ({x}, {y})."
            )
            poller.state = "waiting_main"
            continue

        if poller.state == "waiting_main":
            if observation.get("man_hinh_chinh") is None:
                continue

            mien_phi = observation.get("mien_phi")
            if mien_phi is not None:
                x, y = click_match(device, mien_phi)
                log(
                    f"[{account.display_name}] [Sa bàn diễn võ] "
                    f"Click Miễn phí tại ({x}, {y})."
                )
                poller.mien_phi_clicked = True
                continue

            thoat = observation.get("thoat")
            if thoat is not None:
                x, y = click_match(device, thoat)
                log(
                    f"[{account.display_name}] [Sa bàn diễn võ] "
                    f"Click Thoát tại ({x}, {y}); chờ xác nhận quay về màn hình chính."
                )
                poller.state = "waiting_return"
            continue

        if poller.state == "waiting_return":
            if observation.get("main_sa_ban_dien_vo") is None:
                continue
            log(
                f"[{account.display_name}] [Sa bàn diễn võ] "
                "Đã xác nhận quay về màn hình chính. Task thành công."
            )
            return True

    log(
        f"[{account.display_name}] [Sa bàn diễn võ] "
        "Quá thời gian polling tối đa 3 phút; task thất bại."
    )
    return False
