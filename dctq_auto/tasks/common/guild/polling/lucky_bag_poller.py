from dctq_auto.config.constants import _STEP_QUAN_DOAN_TUI_PHUC
"""Poller Túi phúc: phân biệt trạng thái nhận, chi tiết và màn hình nhận."""

from dctq_auto.config.constants import (
    _TEMPLATE_QUAN_DOAN_DA_NHAN_TUI_PHUC,
    _TEMPLATE_QUAN_DOAN_CHUA_NHAN_TUI_PHUC,
    _TEMPLATE_QUAN_DOAN_TUI_PHUC_CHI_TIET,
    _TEMPLATE_QUAN_DOAN_MAN_HINH_NHAN_TUI_PHUC,
    _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
)
from dctq_auto.tasks.common.poller import BasePoller
from dctq_auto.tasks.common.battle.battle_utils import find_first_matching_template


class LuckyBagPoller(BasePoller):
    poll_interval = 0.8
    step_id = _STEP_QUAN_DOAN_TUI_PHUC

    category_key = "tui_phuc"
    state_by_template = {
        _TEMPLATE_QUAN_DOAN_DA_NHAN_TUI_PHUC: "already_received",
        _TEMPLATE_QUAN_DOAN_CHUA_NHAN_TUI_PHUC: "not_received",
        _TEMPLATE_QUAN_DOAN_TUI_PHUC_CHI_TIET: "detail",
        _TEMPLATE_QUAN_DOAN_MAN_HINH_NHAN_TUI_PHUC: "receive_screen",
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
            "not_received", "detail", "receive_screen"
        }
        observation["completed"] = observation["state"] in {"already_received", "guild_main"}
        return observation
