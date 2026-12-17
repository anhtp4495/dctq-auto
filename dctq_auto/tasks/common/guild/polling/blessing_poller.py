"""Poller Cầu vận: chỉ nhận diện các trạng thái của tác vụ."""

from dctq_auto.config.constants import (
    _STEP_QUAN_DOAN_CAU_VAN,
    _TEMPLATE_QUAN_DOAN_CAU_VAN,
    _TEMPLATE_QUAN_DOAN_CO_THE_CAU_VAN,
    _TEMPLATE_QUAN_DOAN_HET_LUOT_CAU_VAN1,
    _TEMPLATE_QUAN_DOAN_HET_LUOT_CAU_VAN2,
    _TEMPLATE_QUAN_DOAN_THOAT_MAN_HINH_CAU_VAN,
    _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
)
from dctq_auto.tasks.common.poller import BasePoller
from dctq_auto.tasks.common.battle.battle_utils import find_first_matching_template


class BlessingPoller(BasePoller):
    poll_interval = 0.8
    step_id = _STEP_QUAN_DOAN_CAU_VAN

    category_key = "cau_van"
    state_by_template = {
        _TEMPLATE_QUAN_DOAN_CAU_VAN: "entry",
        _TEMPLATE_QUAN_DOAN_CO_THE_CAU_VAN: "can_bless",
        _TEMPLATE_QUAN_DOAN_HET_LUOT_CAU_VAN1: "no_turns_1",
        _TEMPLATE_QUAN_DOAN_HET_LUOT_CAU_VAN2: "no_turns_2",
        _TEMPLATE_QUAN_DOAN_THOAT_MAN_HINH_CAU_VAN: "exit_blessing",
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
            "entry", "can_bless", "exit_blessing"
        }
        observation["completed"] = observation["state"] == "guild_main"
        return observation
