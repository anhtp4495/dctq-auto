"""Poller đóng góp Lương thảo theo các state entry, donate và exiting."""

from dctq_auto.config.constants import (
    _STEP_QUAN_DOAN_DONG_GOP_LUONG_THAO,
    _TEMPLATE_QUAN_DOAN_CHUA_DONG_GOP_LUONG_THAO,
    _TEMPLATE_QUAN_DOAN_DA_DONG_GOP_LUONG_THAO,
    _TEMPLATE_QUAN_DOAN_LAY_THEM_LUONG_THAO_KNB,
    _TEMPLATE_QUAN_DOAN_XAC_NHAN_DUNG_NHANH,
    _TEMPLATE_QUAN_DOAN_LUONG_THAO_DONG_GOP,
    _TEMPLATE_QUAN_DOAN_DONG_MAN_HINH_DONG_GOP_LUONG_THAO,
    _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
)
from dctq_auto.tasks.common.battle.battle_utils import match, screen_bgr
from dctq_auto.tasks.common.poller import BasePoller


class RationsPoller(BasePoller):
    poll_interval = 0.8
    step_id = _STEP_QUAN_DOAN_DONG_GOP_LUONG_THAO
    category_key = "dong_gop_luong_thao"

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

        if state == "donate":
            screen = screen_bgr(context["device"])
            template_matches = {}
            for template_name, result_key in (
                (_TEMPLATE_QUAN_DOAN_CHUA_DONG_GOP_LUONG_THAO, "not_donated"),
                (_TEMPLATE_QUAN_DOAN_DA_DONG_GOP_LUONG_THAO, "donated"),
                (_TEMPLATE_QUAN_DOAN_LUONG_THAO_DONG_GOP, "donate"),
                (_TEMPLATE_QUAN_DOAN_LAY_THEM_LUONG_THAO_KNB, "buy_rations"),
                (_TEMPLATE_QUAN_DOAN_XAC_NHAN_DUNG_NHANH, "confirm_stop_quickly"),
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

        if state == "post_donate":
            screen = screen_bgr(context["device"])
            confirm_stop_quickly = context["templates"].get(
                _TEMPLATE_QUAN_DOAN_XAC_NHAN_DUNG_NHANH
            )

            confirm_stop_quickly_match = match(
                screen,
                confirm_stop_quickly,
                account=context["account"],
                log=context["log"],
            )
            return {
                "confirm_stop_quickly": confirm_stop_quickly_match,
            }

        if state == "exiting":
            screen = screen_bgr(context["device"])
            close_template = context["templates"].get(
                _TEMPLATE_QUAN_DOAN_DONG_MAN_HINH_DONG_GOP_LUONG_THAO
            )
            donated_template = context["templates"].get(
                _TEMPLATE_QUAN_DOAN_DA_DONG_GOP_LUONG_THAO
            )
            if close_template is None:
                raise ValueError(
                    "Thiếu template "
                    f"{_TEMPLATE_QUAN_DOAN_DONG_MAN_HINH_DONG_GOP_LUONG_THAO}"
                )
            if donated_template is None:
                raise ValueError(
                    f"Thiếu template {_TEMPLATE_QUAN_DOAN_DA_DONG_GOP_LUONG_THAO}"
                )

            close_match = match(
                screen,
                close_template,
                account=context["account"],
                log=context["log"],
            )
            donated_match = match(
                screen,
                donated_template,
                account=context["account"],
                log=context["log"],
            )
            return {
                "close_donation_screen": close_match,
                "donated": donated_match,
            }

        raise ValueError(f"State đóng góp Lương thảo không hợp lệ: {state}")
