"""Run the friend workflow from the daily mission flow."""

import time

from dctq_auto.config.constants import (
    _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_LOI_VAO,
    _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_MIEN_PHI,
    _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_THOAT,
    _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_XA_GIAO,
)
from dctq_auto.tasks.common.battle.battle_utils import click_match
from dctq_auto.tasks.common.close_knowned_dialog import close_knowned_dialog
from dctq_auto.tasks.common.reward_daily_mission.polling.friend_poller import FriendPoller


_POLL_TIMEOUT_SECONDS = 20


def run(worker, account, device, log, process_id: str | None = None) -> bool:
    """Chạy Xã giao -> Bạn bè -> Tặng tim -> Thoát."""
    context = {
        "worker": worker,
        "account": account,
        "device": device,
        "log": log,
        "label": "Bạn bè",
        "process_id": process_id,
    }
    try:
        poller = FriendPoller()
    except Exception as exc:
        log(
            f"[{account.display_name}] [Nhiệm vụ hằng ngày] [Bạn bè] "
            f"Không tạo được poller: {exc}"
        )
        return False

    state = "entry"
    context["state"] = state
    deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS
    poller.start(context)

    while True:
        if state != "exiting" and time.monotonic() >= deadline:
            log(
                f"[{account.display_name}] [Nhiệm vụ hằng ngày] [Bạn bè] "
                f"Quá {_POLL_TIMEOUT_SECONDS} giây; chuyển sang state exiting."
            )
            state = "exiting"
            context["state"] = state

        observation = poller.poll(context)
        if observation is None:
            return False

        if state == "exiting":
            closed = close_knowned_dialog(
                worker,
                account,
                device,
                context.get("ocr_client"),
                log,
                observation["screen"],
            )
            if closed:
                log(
                    f"[{account.display_name}] [Nhiệm vụ hằng ngày] [Bạn bè] "
                    "Đã đóng dialog và hoàn tất thoát Bạn bè."
                )
                poller.finish(context, "success", "Đã hoàn thành")
                return True
            continue

        if state == "entry":
            template_name = observation["template_name"]
            match_result = observation["match"]
            if match_result is None:
                continue

            if template_name == _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_XA_GIAO:
                action_key = "xa_giao"
                action_label = "Xã giao"
            elif template_name == _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_LOI_VAO:
                action_key = "loi_vao"
                action_label = "Lối vào Bạn bè"
            elif template_name in (
                _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_MIEN_PHI,
                _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_THOAT,
            ):
                state = "mien_phi"
                context["state"] = state
                continue
            else:
                raise ValueError(
                    f"Template Bạn bè không hợp lệ trong state entry: {template_name}"
                )

            x, y = click_match(device, match_result)
            log(
                f"[{account.display_name}] [Nhiệm vụ hằng ngày] [Bạn bè] "
                f"Click {action_label} tại ({x}, {y})."
            )
            poller.record_action(action_key, context)
            continue

        if state == "mien_phi":
            match_result = observation["match"]
            if match_result is None:
                continue

            template_name = observation["template_name"]
            action_label = (
                "Tặng tim"
                if template_name == _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_MIEN_PHI
                else "Thoát Bạn bè"
            )
            x, y = click_match(device, match_result)
            log(
                f"[{account.display_name}] [Nhiệm vụ hằng ngày] [Bạn bè] "
                f"Click {action_label} tại ({x}, {y}); chuyển sang state exiting."
            )
            poller.record_action(
                "mien_phi"
                if template_name == _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_MIEN_PHI
                else "thoat",
                context,
            )
            state = "exiting"
            context["state"] = state
            continue

        raise ValueError(f"State Bạn bè không hợp lệ: {state}")
