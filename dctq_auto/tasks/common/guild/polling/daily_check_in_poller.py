from dctq_auto.config.constants import _STEP_QUAN_DOAN_BAO_DANH
"""Poller báo danh: phân biệt đã báo danh, chưa báo danh và màn hình Quân đoàn."""

from dctq_auto.config.constants import (
    _TEMPLATE_QUAN_DOAN_CHUA_BAO_DANH,
    _TEMPLATE_QUAN_DOAN_DA_BAO_DANH,
    _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
)
from dctq_auto.tasks.common.poller import BasePoller
from dctq_auto.tasks.common.battle.battle_utils import find_first_matching_template


class DailyCheckInPoller(BasePoller):
    poll_interval = 0.8
    step_id = _STEP_QUAN_DOAN_BAO_DANH

    category_key = "bao_danh"
    state_by_template = {
        _TEMPLATE_QUAN_DOAN_CHUA_BAO_DANH: "not_checked_in",
        _TEMPLATE_QUAN_DOAN_DA_BAO_DANH: "checked_in",
        _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH: "guild_main",
    }

    def check(self, context) -> dict:
        found = find_first_matching_template(
            context["device"], context["templates"], context["template_names"],
            account=context["account"], log=context["log"],
        )
        template, matched = found if found is not None else (None, None)
        template_name = template.id if template is not None else None
        observation = {
            "category": self.category_key,
            "state": self.state_by_template.get(template_name, "not_found"),
            "template_name": template_name,
            "template": template,
            "match": matched,
        }
        observation["requires_action"] = observation["state"] == "not_checked_in"
        observation["completed"] = observation["state"] in {"checked_in", "guild_main"}
        return observation
