"""Runner nhận thưởng Boss Quân đoàn."""

import logging
import time

from dctq_auto.config.constants import (
    _TEMPLATE_QUAN_DOAN_BOSS_MAN_HINH_CHINH,
    _TEMPLATE_QUAN_DOAN_BOSS_QUAN_DOAN,
    _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
    _TEMPLATE_QUAN_DOAN_BOSS_MAN_HINH_NHAN_THUONG,
    _TEMPLATE_QUAN_DOAN_BOSS_CHUA_NHAN_THUONG,
    _TEMPLATE_QUAN_DOAN_BOSS_NHAN_THUONG,
    _TEMPLATE_QUAN_DOAN_BOSS_THOAT_MAN_HINH_NHAN_THUONG,
    _TEMPLATE_QUAN_DOAN_BOSS_THOAT_MAN_HINH_BOSS,
)
from dctq_auto.config.button_positions import ButtonPositions
from dctq_auto.tasks.common.battle.battle_utils import click_match, swipe
from dctq_auto.vision.template_store import get_templates


_POLL_TIMEOUT_SECONDS = 60
_MAX_REWARD_SWIPES = 2


class BossRewardRunner:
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
            _TEMPLATE_QUAN_DOAN_BOSS_MAN_HINH_CHINH,
            _TEMPLATE_QUAN_DOAN_BOSS_QUAN_DOAN,
            _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
            _TEMPLATE_QUAN_DOAN_BOSS_MAN_HINH_NHAN_THUONG,
            _TEMPLATE_QUAN_DOAN_BOSS_CHUA_NHAN_THUONG,
            _TEMPLATE_QUAN_DOAN_BOSS_NHAN_THUONG,
            _TEMPLATE_QUAN_DOAN_BOSS_THOAT_MAN_HINH_NHAN_THUONG,
            _TEMPLATE_QUAN_DOAN_BOSS_THOAT_MAN_HINH_BOSS,
        )
        context["templates"] = get_templates(template_names)
        context["state"] = "entry"
        reward_swipe_count = 0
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
                log(f"[{account.display_name}] Nhận thưởng Boss đã dừng theo yêu cầu.")
                return False

            observation = self.poller.poll(context)
            if observation is None:
                return False

            state = context["state"]

            if state == "entry":
                if observation.get("boss_main") is not None:
                    context["state"] = "reward_entrance"
                    continue

                guild_boss_entry = observation.get("guild_boss_entry")
                if guild_boss_entry is not None:
                    x, y = click_match(device, guild_boss_entry)
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Boss] "
                        f"Click trung điểm lối vào Boss tại ({x}, {y})."
                    )
                    continue

                if observation.get("guild_main") is not None:
                    start = ButtonPositions().get("quan_doan", "item_2")
                    end = ButtonPositions().get("quan_doan", "item_1")
                    swipe(device, start, end, account=account, log=log, duration_ms=500)
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Boss] "
                        "Vuốt màn hình chính Quân đoàn để tìm lối vào Boss."
                    )
                continue

            if state == "reward_entrance":
                if observation.get("reward_screen") is not None:
                    reward_swipe_count = 0
                    context["state"] = "reward"
                    continue

                reward_available = observation.get("reward_available")
                if reward_available is not None:
                    x, y = click_match(device, reward_available)
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Boss] "
                        f"Click trung điểm nút chưa nhận thưởng tại ({x}, {y})."
                    )
                    continue

                context["state"] = "exiting"
                continue

            if state == "reward":
                claim_reward = observation.get("claim_reward")
                if claim_reward is not None:
                    x, y = click_match(device, claim_reward)
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Boss] "
                        f"Click trung điểm nhận thưởng tại ({x}, {y})."
                    )
                    continue

                if reward_swipe_count < _MAX_REWARD_SWIPES:
                    start = ButtonPositions().get("quan_doan", "boss_item_2")
                    end = ButtonPositions().get("quan_doan", "boss_item_1")
                    swipe(device, start, end, account=account, log=log, duration_ms=500)
                    reward_swipe_count += 1
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Boss] "
                        "Vuốt danh sách thưởng "
                        f"({reward_swipe_count}/{_MAX_REWARD_SWIPES})."
                    )
                    continue

                context["state"] = "reward_entrance"
                continue

            if state == "exiting":
                exit_reward = observation.get("exit_reward")
                exit_boss = observation.get("exit_boss")
                close_match = exit_reward if exit_reward is not None else exit_boss
                if close_match is not None:
                    x, y = click_match(device, close_match)
                    log(
                        f"[{account.display_name}] [Quân đoàn] [Boss] "
                        f"Click trung điểm nút thoát tại ({x}, {y})."
                    )
                    continue

                self.poller.finish(context, "success", "Đã hoàn thành")
                log(
                    f"[{account.display_name}] [Quân đoàn] [Boss] "
                    "Đã thoát các màn hình nhận thưởng Boss."
                )
                return True

            raise ValueError(f"State nhận thưởng Boss không hợp lệ: {state}")
