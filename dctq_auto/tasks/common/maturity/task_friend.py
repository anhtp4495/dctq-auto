"""Chạy nhiệm vụ Hảo hữu từ màn hình chính."""

import time

from dctq_auto.tasks.common.battle.battle_utils import click_match
from dctq_auto.tasks.common.maturity.polling.hao_huu_poller import HaoHuuPoller


_POLL_TIMEOUT_SECONDS = 180


def run(worker, account, device, log, process_id: str | None = None) -> bool:
    """Chạy Xã giao -> Bạn bè -> Tặng tim -> Thoát."""
    context = {
        "worker": worker,
        "account": account,
        "device": device,
        "log": log,
        "label": "Hảo hữu",
        "process_id": process_id,
    }
    try:
        poller = HaoHuuPoller()
    except Exception as exc:
        log(
            f"[{account.display_name}] [Nhiệm vụ hằng ngày] [Hảo hữu] "
            f"Không tạo được poller: {exc}"
        )
        return False

    deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        observation = poller.poll(context)
        if observation is None:
            return False

        if poller.waiting_for_exit_closed and observation.get("exit_closed"):
            poller.waiting_for_exit_closed = False
            poller.waiting_for_main = True
            continue

        if poller.waiting_for_main:
            if observation.get("main_maturity") is not None:
                log(
                    f"[{account.display_name}] [Nhiệm vụ hằng ngày] [Hảo hữu] "
                    "Đã xác nhận quay về màn hình Trưởng Thành."
                )
                poller.finish(context, "success", "Đã hoàn thành")
                return True
            continue

        found_templates = observation.get("hao_huu")
        if not found_templates:
            continue

        actions = (
            ("loi_vao", "Lối vào Bạn bè"),
            ("xa_giao", "Xã giao"),
            ("mien_phi", "Tặng tim"),
            ("thoat", "Thoát Bạn bè"),
        )
        for key, label in actions:
            found = found_templates.get(key)
            if found is None:
                continue

            x, y = click_match(device, found)
            log(
                f"[{account.display_name}] [Nhiệm vụ hằng ngày] [Hảo hữu] "
                f"Click {label} tại ({x}, {y})."
            )
            poller.record_action(key, context)
            if key == "xa_giao":
                poller.xa_giao_clicked = True
            elif key == "loi_vao":
                poller.entry_clicked = True
            elif key == "mien_phi":
                poller.waiting_for_exit_button = True
            elif key == "thoat":
                poller.waiting_for_exit_button = False
                poller.waiting_for_exit_closed = True
            break

    log(
        f"[{account.display_name}] [Nhiệm vụ hằng ngày] [Hảo hữu] "
        "Quá thời gian polling tối đa 3 phút."
    )
    poller.finish(context, "failed", "Quá thời gian polling tối đa 3 phút")
    return False
