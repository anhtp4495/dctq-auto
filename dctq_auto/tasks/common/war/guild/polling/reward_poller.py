"""Poller nhận diện trạng thái nhận thưởng Đoàn Chiến và Tam Quân."""

from dctq_auto.config.constants import (
    _STEP_CHIEN_TRANH_QUAN_DOAN_NHAN_THUONG,
    _TEMPLATE_CHIEN_TRANH_DOAN_CHIEN_DA_NHAN_THUONG1,
    _TEMPLATE_CHIEN_TRANH_DOAN_CHIEN_DA_NHAN_THUONG2,
    _TEMPLATE_CHIEN_TRANH_DOAN_CHIEN_CHUA_NHAN_THUONG1,
    _TEMPLATE_CHIEN_TRANH_DOAN_CHIEN_CHUA_NHAN_THUONG2,
    _TEMPLATE_CHIEN_TRANH_DOAN_CHIEN_AN_CHO_TRONG_DE_NHAN_THUONG,
    _TEMPLATE_CHIEN_TRANH_DOAN_CHIEN_AN_CHO_TRONG_DE_THOAT,
    _TEMPLATE_CHIEN_TRANH_DOAN_CHIEN_TONG_KET,
    _TEMPLATE_CHIEN_TRANH_DOAN_CHIEN_DONG_TONG_KET,
    _TEMPLATE_CHIEN_TRANH_TAM_QUAN_DA_NHAN_THUONG,
    _TEMPLATE_CHIEN_TRANH_TAM_QUAN_CHUA_NHAN_THUONG,
    _TEMPLATE_CHIEN_TRANH_TAM_QUAN_DONG_TONG_KET,
)
from dctq_auto.tasks.common.battle.battle_utils import find_first_matching_template
from dctq_auto.tasks.common.poller import BasePoller


class GuildWarRewardPoller(BasePoller):
    """Chỉ matching template và trả observation; không click hay điều khiển flow."""

    step_id = _STEP_CHIEN_TRANH_QUAN_DOAN_NHAN_THUONG
    category_key = "guild_war_reward"

    # Ưu tiên phần thưởng chưa nhận để không kết thúc sớm khi trên màn hình
    # đồng thời có cả phần thưởng đã nhận và chưa nhận.
    state_by_template = {
        _TEMPLATE_CHIEN_TRANH_DOAN_CHIEN_CHUA_NHAN_THUONG1: "reward_available",
        _TEMPLATE_CHIEN_TRANH_DOAN_CHIEN_CHUA_NHAN_THUONG2: "reward_available",
        _TEMPLATE_CHIEN_TRANH_TAM_QUAN_CHUA_NHAN_THUONG: "reward_available",
        _TEMPLATE_CHIEN_TRANH_DOAN_CHIEN_DA_NHAN_THUONG1: "reward_claimed",
        _TEMPLATE_CHIEN_TRANH_DOAN_CHIEN_DA_NHAN_THUONG2: "reward_claimed",
        _TEMPLATE_CHIEN_TRANH_TAM_QUAN_DA_NHAN_THUONG: "reward_claimed",
        _TEMPLATE_CHIEN_TRANH_DOAN_CHIEN_AN_CHO_TRONG_DE_NHAN_THUONG: "tap_blank_to_claim",
        _TEMPLATE_CHIEN_TRANH_DOAN_CHIEN_AN_CHO_TRONG_DE_THOAT: "tap_blank_to_exit",
        _TEMPLATE_CHIEN_TRANH_DOAN_CHIEN_DONG_TONG_KET: "close_summary",
        _TEMPLATE_CHIEN_TRANH_DOAN_CHIEN_TONG_KET: "summary_screen",
        _TEMPLATE_CHIEN_TRANH_TAM_QUAN_DONG_TONG_KET: "close_summary",
    }

    template_names = tuple(state_by_template)

    def check(self, context) -> dict:
        found = find_first_matching_template(
            context["device"], context["templates"], context["template_names"],
            account=context["account"], log=context["log"],
        )
        template, matched = found if found is not None else (None, None)
        template_name = template.id if template is not None else None
        template_path = next(
            (
                name
                for name in context["template_names"]
                if context["templates"].get(name) is template
            ),
            None,
        )
        return {
            "category": self.category_key,
            "state": self.state_by_template.get(template_path, "not_found"),
            "template_name": template_name,
            "template": template,
            "match": matched,
        }
