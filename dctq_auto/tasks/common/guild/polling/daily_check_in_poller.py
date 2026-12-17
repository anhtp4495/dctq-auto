"""Poller báo danh theo các state entry, check_in và exiting."""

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

    state_by_template = {
        _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH: "entry",
        _TEMPLATE_QUAN_DOAN_DA_BAO_DANH: "check_in",
    }

    def check(self, context) -> dict | str:
        state = context["state"]
        if state == "entry":
            template = context["templates"].get(_TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH)
            if template is None:
                raise ValueError(
                    f"Thiếu template {_TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH}"
                )
            screen = screen_bgr(context["device"])
            match_result = match(
                screen,
                template,
                account=context["account"],
                log=context["log"],
            )
            if match_result is not None:
                return {
                    "state": "check_in",
                    "template_name": _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
                    "template": template,
                    "match": match_result,
                }
            return {"state": "entry", "template_name": None, "match": None}

        if state == "check_in":
            template = context["templates"].get(_TEMPLATE_QUAN_DOAN_DA_BAO_DANH)
            if template is None:
                raise ValueError(
                    f"Thiếu template {_TEMPLATE_QUAN_DOAN_DA_BAO_DANH}"
                )

            screen = screen_bgr(context["device"])
            match_result = match(
                screen,
                template,
                account=context["account"],
                log=context["log"],
            )
            if match_result is not None:
                return {
                    "state": "exiting",
                    "template_name": _TEMPLATE_QUAN_DOAN_DA_BAO_DANH,
                    "template": template,
                    "match": match_result,
                }

            search_top, search_left, search_right, search_bottom = template.search_rect
            return {
                "state": "check_in",
                "template_name": _TEMPLATE_QUAN_DOAN_DA_BAO_DANH,
                "template": template,
                "match": TemplateMatch(
                    search_top,
                    search_left,
                    search_right,
                    search_bottom,
                    1.0,
                ),
            }

        if state == "exiting":
            context["log"](
                f"[{context['account'].display_name}] Đã báo danh thành công!"
            )
            return "completed"

        raise ValueError(f"State Báo danh không hợp lệ: {state}")
