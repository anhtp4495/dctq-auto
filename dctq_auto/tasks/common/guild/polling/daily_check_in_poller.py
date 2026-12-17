"""Poller báo danh theo các state entry và check_in."""

from dctq_auto.config.constants import (
    _STEP_QUAN_DOAN_BAO_DANH,
    _TEMPLATE_QUAN_DOAN_DA_BAO_DANH,
    _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
)
from dctq_auto.tasks.common.battle.battle_utils import match, screen_bgr
from dctq_auto.tasks.common.poller import BasePoller
from dctq_auto.vision.template_matching import TemplateMatch


class DailyCheckInPoller(BasePoller):
    poll_interval = 0.8
    step_id = _STEP_QUAN_DOAN_BAO_DANH
    category_key = "bao_danh"

    def check(self, context) -> dict:
        state = context["state"]
        if state == "entry":
            template = context["templates"].get(_TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH)
            if template is None:
                raise ValueError(
                    f"Thiếu template {_TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH}"
                )

            screen = screen_bgr(context["device"])
            entry_match = match(
                screen,
                template,
                account=context["account"],
                log=context["log"],
            )
            return {"entry_match": entry_match}

        if state == "check_in":
            template = context["templates"].get(_TEMPLATE_QUAN_DOAN_DA_BAO_DANH)
            if template is None:
                raise ValueError(
                    f"Thiếu template {_TEMPLATE_QUAN_DOAN_DA_BAO_DANH}"
                )

            screen = screen_bgr(context["device"])
            checked_in = match(
                screen,
                template,
                account=context["account"],
                log=context["log"],
            )
            if checked_in is not None:
                return {
                    "checked_in": checked_in,
                    "not_checked_in": None,
                }

            search_top, search_left, search_right, search_bottom = template.search_rect
            not_checked_in = TemplateMatch(
                search_top,
                search_left,
                search_right,
                search_bottom,
                1.0,
            )
            return {
                "checked_in": None,
                "not_checked_in": not_checked_in,
            }

        raise ValueError(f"State Báo danh không hợp lệ: {state}")
