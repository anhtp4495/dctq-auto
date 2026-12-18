"""Poller Túi phúc theo các state entry, receive và exiting."""

from dctq_auto.config.constants import (
    _STEP_QUAN_DOAN_TUI_PHUC,
    _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
    _TEMPLATE_QUAN_DOAN_MAN_HINH_NHAN_TUI_PHUC,
    _TEMPLATE_QUAN_DOAN_CHUA_NHAN_TUI_PHUC,
    _TEMPLATE_QUAN_DOAN_DA_NHAN_TUI_PHUC,
    _TEMPLATE_QUAN_DOAN_TUI_PHUC_KNB,
    _TEMPLATE_QUAN_DOAN_TUI_PHUC_TRUONG_THANH,
    _TEMPLATE_QUAN_DOAN_TUI_PHUC_TUONG,
    _TEMPLATE_QUAN_DOAN_TUI_PHUC_CHI_TIET,
    _TEMPLATE_QUAN_DOAN_DONG_MAN_HINH_TUI_PHUC,
)
from dctq_auto.tasks.common.battle.battle_utils import match, screen_bgr
from dctq_auto.tasks.common.poller import BasePoller


class LuckyBagPoller(BasePoller):
    poll_interval = 0.8
    step_id = _STEP_QUAN_DOAN_TUI_PHUC
    category_key = "tui_phuc"

    def check(self, context) -> dict:
        state = context["state"]
        screen = screen_bgr(context["device"])

        templates_by_state = {
            "entry": (
                (_TEMPLATE_QUAN_DOAN_MAN_HINH_NHAN_TUI_PHUC, "receive_screen"),
                (_TEMPLATE_QUAN_DOAN_CHUA_NHAN_TUI_PHUC, "not_received"),
                (_TEMPLATE_QUAN_DOAN_DA_NHAN_TUI_PHUC, "received"),
            ),
            "receive_knb": (
                (_TEMPLATE_QUAN_DOAN_TUI_PHUC_KNB, "tui_phuc_knb"),
                (_TEMPLATE_QUAN_DOAN_TUI_PHUC_CHI_TIET, "chi_tiet"),
                (_TEMPLATE_QUAN_DOAN_DONG_MAN_HINH_TUI_PHUC, "dong_man_hinh_tui_phuc"),
            ),
            "receive_weapon": (
                (_TEMPLATE_QUAN_DOAN_TUI_PHUC_TRUONG_THANH, "tui_phuc_truong_thanh"),
                (_TEMPLATE_QUAN_DOAN_TUI_PHUC_CHI_TIET, "chi_tiet"),
                (_TEMPLATE_QUAN_DOAN_DONG_MAN_HINH_TUI_PHUC, "dong_man_hinh_tui_phuc"),
            ),
            "receive_champion": (
                (_TEMPLATE_QUAN_DOAN_TUI_PHUC_TUONG, "tui_phuc_tuong"),
                (_TEMPLATE_QUAN_DOAN_TUI_PHUC_CHI_TIET, "chi_tiet"),
                (_TEMPLATE_QUAN_DOAN_DONG_MAN_HINH_TUI_PHUC, "dong_man_hinh_tui_phuc"),
            ),
            "exiting": (
                (_TEMPLATE_QUAN_DOAN_DONG_MAN_HINH_TUI_PHUC, "dong_man_hinh_tui_phuc"),
                (_TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH, "guild_main"),
            ),
        }
        templates = templates_by_state.get(state)
        if templates is None:
            raise ValueError(f"State Túi phúc không hợp lệ: {state}")

        observations = {}
        for template_name, result_key in templates:
            template = context["templates"].get(template_name)
            if template is None:
                raise ValueError(f"Thiếu template {template_name}")
            observations[result_key] = match(
                screen,
                template,
                account=context["account"],
                log=context["log"],
            )
        return observations
