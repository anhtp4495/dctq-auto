"""Thực hiện nhận thưởng nhiệm vụ hằng ngày."""

import time

from dctq_auto.tasks.common.battle.battle_utils import click_match, swipe
from dctq_auto.tasks.common.reward_daily_mission.polling.daily_mission_reward_poller import (
    DailyMissionRewardPoller,
)


_POLL_TIMEOUT_SECONDS = 180


def run(worker, account, device, log, process_id: str | None = None) -> bool:
    """Mở giao diện, nhận thưởng các mốc và thoát khỏi nhiệm vụ hằng ngày."""
    context = {
        "worker": worker,
        "account": account,
        "device": device,
        "log": log,
        "label": "Nhận Thưởng - Nhiệm vụ hằng ngày",
        "process_id": process_id,
    }
    try:
        poller = DailyMissionRewardPoller()
    except Exception as exc:
        log(
            f"[{account.display_name}] [Nhiệm vụ hằng ngày] "
            f"Không tạo được poller: {exc}"
        )
        return False

    deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS
    while True:
        if (time.monotonic() >= deadline and poller.stage not in ("wait_exit", "wait_main")):
            poller.stage = "wait_exit"

        observation = poller.poll(context)
        if observation is None:
            return False

        if poller.stage == "entry":
            found = observation.get("main_entry")
            if found is None:
                continue
            x, y = click_match(device, found)
            log(
                f"[{account.display_name}] [Nhiệm vụ hằng ngày] "
                f"Click Nhiệm vụ hằng ngày tại ({x}, {y})."
            )
            poller.stage = "wait_entry"
            continue

        if poller.stage == "wait_entry":
            found = observation.get("entry")
            if found is not None:
                x, y = click_match(device, found)
                log(
                    f"[{account.display_name}] [Nhiệm vụ hằng ngày] "
                    f"Click Lối vào tại ({x}, {y})."
                )
                poller.record_action("loi_vao", context)
                poller.stage = "collect_rewards"
                continue

            main_entry = observation.get("main_entry")
            if main_entry is not None:
                x, y = click_match(device, main_entry)
                log(
                    f"[{account.display_name}] [Nhiệm vụ hằng ngày] "
                    "Chưa thấy Lối vào; click lại Nhiệm vụ hằng ngày "
                    f"tại ({x}, {y})."
                )
            continue

        if poller.stage in ("collect_rewards", "recheck_rewards"):
            reward = observation.get("reward")
            if reward is not None:
                x, y = click_match(device, reward)
                log(
                    f"[{account.display_name}] [Nhiệm vụ hằng ngày] "
                    f"Click Nhận thưởng tại ({x}, {y})."
                )
                poller.record_action("nhan_thuong", context)
                continue

            swipe_points = observation.get("swipe")
            if swipe_points is not None:
                start, end = swipe_points
                swipe(device, start, end, account=account, log=log)
                log(
                    f"[{account.display_name}] [Nhiệm vụ hằng ngày] "
                    "Đã vuốt danh sách nhận thưởng; kiểm tra lại."
                )
                poller.stage = "recheck_rewards"
                continue

            milestones = observation.get("milestones")
            if milestones is None:
                continue
            for action_key, milestone in milestones:
                x, y = click_match(device, milestone)
                log(
                    f"[{account.display_name}] [Nhiệm vụ hằng ngày] "
                    f"Click {action_key} tại ({x}, {y})."
                )
                poller.record_action(action_key, context)
            poller.stage = "wait_exit"
            continue

        if poller.stage == "wait_exit":
            found = observation.get("exit")
            if found is None:
                poller.stage = "wait_main"
                continue
            x, y = click_match(device, found)
            log(
                f"[{account.display_name}] [Nhiệm vụ hằng ngày] "
                f"Click Thoát tại ({x}, {y})."
            )
            poller.record_action("thoat", context)
            continue

        if poller.stage == "wait_main":
            found_exit_other = observation.get("exit_other")
            if found_exit_other is not None:
                x, y = click_match(device, found_exit_other)
                log(f"[{account.display_name}] [Nhiệm vụ hằng ngày] Click Thoát màn hình khác tại ({x}, {y}).")
                continue

            if observation.get("main_entry") is None:
                continue
            log(
                f"[{account.display_name}] [Nhiệm vụ hằng ngày] "
                "Đã xác nhận quay về màn hình chính."
            )

            if time.monotonic() >= deadline:
                poller.finish(context, "failed", f"Quá thời gian polling tối đa {_POLL_TIMEOUT_SECONDS} s")
                return False

            poller.finish(context, "success", "Đã hoàn thành")
            return True

    log(
        f"[{account.display_name}] [Nhiệm vụ hằng ngày] "
        f"Quá thời gian polling tối đa {_POLL_TIMEOUT_SECONDS} s."
    )
    poller.finish(context, "failed", f"Quá thời gian polling tối đa {_POLL_TIMEOUT_SECONDS} s")
    return False
