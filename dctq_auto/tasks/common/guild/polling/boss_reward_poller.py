from dctq_auto.config.constants import _STEP_QUAN_DOAN_NHAN_THUONG_BOSS
"""Poller Boss: phân loại điều hướng, trạng thái nhận thưởng và thoát màn hình."""

from dctq_auto.config.constants import (
    _TEMPLATE_QUAN_DOAN_BOSS_MAN_HINH_CHINH,
    _TEMPLATE_QUAN_DOAN_BOSS_CHUA_NHAN_THUONG,
    _TEMPLATE_QUAN_DOAN_BOSS_MAN_HINH_NHAN_THUONG,
    _TEMPLATE_QUAN_DOAN_BOSS_LOI_VAO_NHAN_THUONG,
    _TEMPLATE_QUAN_DOAN_BOSS_CHUAN_BI_NHAN_THUONG,
    _TEMPLATE_QUAN_DOAN_BOSS_NHAN_THUONG,
    _TEMPLATE_QUAN_DOAN_BOSS_THOAT_MAN_HINH_NHAN_THUONG,
    _TEMPLATE_QUAN_DOAN_BOSS_THOAT_MAN_HINH_BOSS,
    _TEMPLATE_QUAN_DOAN_BOSS_QUAN_DOAN,
    _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
)
from dctq_auto.tasks.common.poller import BasePoller
from dctq_auto.tasks.common.battle.battle_utils import find_first_matching_template


class BossRewardPoller(BasePoller):
    poll_interval = 0.8
    step_id = _STEP_QUAN_DOAN_NHAN_THUONG_BOSS

    category_key = "boss_reward"
    state_by_template = {
        _TEMPLATE_QUAN_DOAN_BOSS_NHAN_THUONG: "claim_button",
        _TEMPLATE_QUAN_DOAN_BOSS_MAN_HINH_NHAN_THUONG: "reward_screen",
        _TEMPLATE_QUAN_DOAN_BOSS_THOAT_MAN_HINH_NHAN_THUONG: "exit_reward_screen",
        _TEMPLATE_QUAN_DOAN_BOSS_MAN_HINH_CHINH: "boss_main",
        _TEMPLATE_QUAN_DOAN_BOSS_CHUA_NHAN_THUONG: "reward_available_entry",
        _TEMPLATE_QUAN_DOAN_BOSS_LOI_VAO_NHAN_THUONG: "reward_entrance",
        _TEMPLATE_QUAN_DOAN_BOSS_CHUAN_BI_NHAN_THUONG: "ready_to_claim",
        _TEMPLATE_QUAN_DOAN_BOSS_THOAT_MAN_HINH_BOSS: "exit_boss_screen",
        _TEMPLATE_QUAN_DOAN_BOSS_QUAN_DOAN: "guild_boss_entry",
        _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH: "guild_main",
    }

    def check(self, context) -> dict:
        found = find_first_matching_template(
            context["device"], context["templates"], context["template_names"],
            account=context["account"], log=context["log"],
        )
        template, matched = found if found is not None else (None, None)
        template_name = template.id if template is not None else None
        template_key = next(
            (
                name for name, loaded_template in context["templates"].items()
                if loaded_template is template
            ),
            None,
        )
        observation = {
            "category": self.category_key,
            "state": self.state_by_template.get(template_key, "not_found"),
            "template_name": template_name,
            "template": template,
            "match": matched,
        }
        observation["requires_action"] = observation["state"] in {
            "reward_available_entry", "reward_entrance", "claim_button",
            "exit_reward_screen", "exit_boss_screen", "guild_boss_entry",
        }
        observation["completed"] = observation["state"] in {"boss_main", "guild_main"}
        return observation
