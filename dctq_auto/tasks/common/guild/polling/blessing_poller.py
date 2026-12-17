"""Poller Cầu vận theo các state entry, bless và exiting."""

from dctq_auto.config.constants import (
    _STEP_QUAN_DOAN_CAU_VAN,
    _TEMPLATE_QUAN_DOAN_CAU_VAN,
    _TEMPLATE_QUAN_DOAN_CO_THE_CAU_VAN,
    _TEMPLATE_QUAN_DOAN_HET_LUOT_CAU_VAN1,
    _TEMPLATE_QUAN_DOAN_HET_LUOT_CAU_VAN2,
    _TEMPLATE_QUAN_DOAN_THOAT_MAN_HINH_CAU_VAN,
)
from dctq_auto.tasks.common.battle.battle_utils import match, screen_bgr
from dctq_auto.tasks.common.poller import BasePoller


class BlessingPoller(BasePoller):
    poll_interval = 0.8
    step_id = _STEP_QUAN_DOAN_CAU_VAN
    category_key = "cau_van"

    def check(self, context) -> dict:
        state = context["state"]
        if state == "entry":
            template = context["templates"].get(_TEMPLATE_QUAN_DOAN_CAU_VAN)
            if template is None:
                raise ValueError(f"Thiếu template {_TEMPLATE_QUAN_DOAN_CAU_VAN}")

            screen = screen_bgr(context["device"])
            entry_match = match(
                screen,
                template,
                account=context["account"],
                log=context["log"],
            )
            return {"entry_match": entry_match}

        if state == "bless":
            screen = screen_bgr(context["device"])
            template_matches = {}
            for template_name, result_key in (
                (_TEMPLATE_QUAN_DOAN_CO_THE_CAU_VAN, "can_bless"),
                (_TEMPLATE_QUAN_DOAN_HET_LUOT_CAU_VAN1, "no_turns_1"),
                (_TEMPLATE_QUAN_DOAN_HET_LUOT_CAU_VAN2, "no_turns_2"),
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

        if state == "exiting":
            template = context["templates"].get(
                _TEMPLATE_QUAN_DOAN_THOAT_MAN_HINH_CAU_VAN
            )
            if template is None:
                raise ValueError(
                    f"Thiếu template {_TEMPLATE_QUAN_DOAN_THOAT_MAN_HINH_CAU_VAN}"
                )

            screen = screen_bgr(context["device"])
            close_match = match(
                screen,
                template,
                account=context["account"],
                log=context["log"],
            )
            return {"close_blessing_screen": close_match}

        raise ValueError(f"State Cầu vận không hợp lệ: {state}")
