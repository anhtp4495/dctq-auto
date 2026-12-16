"""Poller nhận diện lối vào Lãnh địa chiến trong màn hình Quân đoàn."""

from dctq_auto.config.constants import (
    _STEP_QUAN_DOAN_LANH_DIA_CHIEN_MUU_KE,
    _TEMPLATE_QUAN_DOAN_LANH_DIA_CHIEN,
)
from dctq_auto.tasks.common.poller import BasePoller
from dctq_auto.tasks.common.battle.battle_utils import find_first_matching_template


class TerritoryWarTacticsPoller(BasePoller):
    """Nhận diện điểm vào Lãnh địa chiến; chưa xử lý thao tác Mưu kế."""

    poll_interval = 0.8
    step_id = _STEP_QUAN_DOAN_LANH_DIA_CHIEN_MUU_KE
    category_key = "territory_war_tactics"
    state_by_template = {
        _TEMPLATE_QUAN_DOAN_LANH_DIA_CHIEN: "territory_war_entry",
    }

    def check(self, context) -> dict:
        found = find_first_matching_template(
            context["device"], context["templates"], tuple(self.state_by_template),
            account=context["account"], log=context["log"],
        )
        template, matched = found if found is not None else (None, None)
        template_name = template.id if template is not None else None
        return {
            "category": self.category_key,
            "state": self.state_by_template.get(template_name, "not_found"),
            "template_name": template_name,
            "template": template,
            "match": matched,
        }
