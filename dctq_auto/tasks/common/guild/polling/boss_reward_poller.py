"""Poller nhận thưởng Boss theo các state entry, reward_entrance, reward và exiting."""

from dctq_auto.config.constants import (
    _STEP_QUAN_DOAN_NHAN_THUONG_BOSS,
    _TEMPLATE_QUAN_DOAN_BOSS_MAN_HINH_CHINH,
    _TEMPLATE_QUAN_DOAN_BOSS_QUAN_DOAN,
    _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
    _TEMPLATE_QUAN_DOAN_BOSS_MAN_HINH_NHAN_THUONG,
    _TEMPLATE_QUAN_DOAN_BOSS_CHUA_NHAN_THUONG,
    _TEMPLATE_QUAN_DOAN_BOSS_NHAN_THUONG,
    _TEMPLATE_QUAN_DOAN_BOSS_THOAT_MAN_HINH_NHAN_THUONG,
    _TEMPLATE_QUAN_DOAN_BOSS_THOAT_MAN_HINH_BOSS,
)
from dctq_auto.tasks.common.battle.battle_utils import match, screen_bgr
from dctq_auto.tasks.common.poller import BasePoller


class BossRewardPoller(BasePoller):
    poll_interval = 0.8
    step_id = _STEP_QUAN_DOAN_NHAN_THUONG_BOSS
    category_key = "boss_reward"

    def check(self, context) -> dict:
        state = context["state"]
        screen = screen_bgr(context["device"])

        if state == "entry":
            template_matches = {}
            for template_name, result_key in (
                (_TEMPLATE_QUAN_DOAN_BOSS_MAN_HINH_CHINH, "boss_main"),
                (_TEMPLATE_QUAN_DOAN_BOSS_QUAN_DOAN, "guild_boss_entry"),
                (_TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH, "guild_main"),
            ):
                template = context["templates"].get(template_name)
                if template is None:
                    raise ValueError(f"Thiếu template {template_name}")
                template_matches[result_key] = match(
                    screen,
                    template,
                    account=context["account"],
                    log=context["log"],
                )
            return template_matches

        if state == "reward_entrance":
            template_matches = {}
            for template_name, result_key in (
                (_TEMPLATE_QUAN_DOAN_BOSS_MAN_HINH_NHAN_THUONG, "reward_screen"),
                (_TEMPLATE_QUAN_DOAN_BOSS_CHUA_NHAN_THUONG, "reward_available"),
            ):
                template = context["templates"].get(template_name)
                if template is None:
                    raise ValueError(f"Thiếu template {template_name}")
                template_matches[result_key] = match(
                    screen,
                    template,
                    account=context["account"],
                    log=context["log"],
                )
            return template_matches

        if state == "reward":
            template = context["templates"].get(_TEMPLATE_QUAN_DOAN_BOSS_NHAN_THUONG)
            if template is None:
                raise ValueError(
                    f"Thiếu template {_TEMPLATE_QUAN_DOAN_BOSS_NHAN_THUONG}"
                )
            return {
                "claim_reward": match(
                    screen,
                    template,
                    account=context["account"],
                    log=context["log"],
                )
            }

        if state == "exiting":
            template_matches = {}
            for template_name, result_key in (
                (_TEMPLATE_QUAN_DOAN_BOSS_THOAT_MAN_HINH_NHAN_THUONG, "exit_reward"),
                (_TEMPLATE_QUAN_DOAN_BOSS_THOAT_MAN_HINH_BOSS, "exit_boss"),
            ):
                template = context["templates"].get(template_name)
                if template is None:
                    raise ValueError(f"Thiếu template {template_name}")
                template_matches[result_key] = match(
                    screen,
                    template,
                    account=context["account"],
                    log=context["log"],
                )
            return template_matches

        raise ValueError(f"State nhận thưởng Boss không hợp lệ: {state}")
