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

        if state == "entry":
            receive_screen_template = context["templates"].get(
                _TEMPLATE_QUAN_DOAN_MAN_HINH_NHAN_TUI_PHUC
            )
            not_received_template = context["templates"].get(
                _TEMPLATE_QUAN_DOAN_CHUA_NHAN_TUI_PHUC
            )
            received_template = context["templates"].get(
                _TEMPLATE_QUAN_DOAN_DA_NHAN_TUI_PHUC
            )
            if (
                receive_screen_template is None
                or not_received_template is None
                or received_template is None
            ):
                raise ValueError("Thiếu template màn hình/lối vào Túi phúc")

            return {
                "receive_screen": match(
                    screen,
                    receive_screen_template,
                    account=context["account"],
                    log=context["log"],
                ),
                "not_received": match(
                    screen,
                    not_received_template,
                    account=context["account"],
                    log=context["log"],
                ),
                "received": match(
                    screen,
                    received_template,
                    account=context["account"],
                    log=context["log"],
                ),
            }

        if state == "receive_knb":
            template = context["templates"].get(_TEMPLATE_QUAN_DOAN_TUI_PHUC_KNB)
            if template is None:
                raise ValueError(f"Thiếu template {_TEMPLATE_QUAN_DOAN_TUI_PHUC_KNB}")

            receive_match = match(
                screen, template, account=context["account"], log=context["log"]
            )
            detail_template = context["templates"].get(
                _TEMPLATE_QUAN_DOAN_TUI_PHUC_CHI_TIET
            )
            close_template = context["templates"].get(
                _TEMPLATE_QUAN_DOAN_DONG_MAN_HINH_TUI_PHUC
            )
            if detail_template is None or close_template is None:
                raise ValueError("Thiếu template Chi tiết hoặc đóng màn hình Túi phúc")

            return {
                "tui_phuc_knb": receive_match,
                "chi_tiet": match(
                    screen, detail_template, account=context["account"], log=context["log"]
                ),
                "dong_man_hinh_tui_phuc": match(
                    screen, close_template, account=context["account"], log=context["log"]
                ),
            }

        if state == "receive_weapon":
            template = context["templates"].get(
                _TEMPLATE_QUAN_DOAN_TUI_PHUC_TRUONG_THANH
            )
            if template is None:
                raise ValueError(
                    f"Thiếu template {_TEMPLATE_QUAN_DOAN_TUI_PHUC_TRUONG_THANH}"
                )

            receive_match = match(
                screen, template, account=context["account"], log=context["log"]
            )
            detail_template = context["templates"].get(
                _TEMPLATE_QUAN_DOAN_TUI_PHUC_CHI_TIET
            )
            close_template = context["templates"].get(
                _TEMPLATE_QUAN_DOAN_DONG_MAN_HINH_TUI_PHUC
            )
            if detail_template is None or close_template is None:
                raise ValueError("Thiếu template Chi tiết hoặc đóng màn hình Túi phúc")

            return {
                "tui_phuc_truong_thanh": receive_match,
                "chi_tiet": match(
                    screen, detail_template, account=context["account"], log=context["log"]
                ),
                "dong_man_hinh_tui_phuc": match(
                    screen, close_template, account=context["account"], log=context["log"]
                ),
            }

        if state == "receive_champion":
            template = context["templates"].get(_TEMPLATE_QUAN_DOAN_TUI_PHUC_TUONG)
            if template is None:
                raise ValueError(f"Thiếu template {_TEMPLATE_QUAN_DOAN_TUI_PHUC_TUONG}")

            receive_match = match(
                screen, template, account=context["account"], log=context["log"]
            )
            detail_template = context["templates"].get(
                _TEMPLATE_QUAN_DOAN_TUI_PHUC_CHI_TIET
            )
            close_template = context["templates"].get(
                _TEMPLATE_QUAN_DOAN_DONG_MAN_HINH_TUI_PHUC
            )
            if detail_template is None or close_template is None:
                raise ValueError("Thiếu template Chi tiết hoặc đóng màn hình Túi phúc")

            return {
                "tui_phuc_tuong": receive_match,
                "chi_tiet": match(
                    screen, detail_template, account=context["account"], log=context["log"]
                ),
                "dong_man_hinh_tui_phuc": match(
                    screen, close_template, account=context["account"], log=context["log"]
                ),
            }

        if state == "exiting":
            close_template = context["templates"].get(
                _TEMPLATE_QUAN_DOAN_DONG_MAN_HINH_TUI_PHUC
            )
            guild_main_template = context["templates"].get(
                _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH
            )
            if close_template is None or guild_main_template is None:
                raise ValueError("Thiếu template đóng Túi phúc hoặc màn hình chính Quân đoàn")

            return {
                "dong_man_hinh_tui_phuc": match(
                    screen, close_template, account=context["account"], log=context["log"]
                ),
                "guild_main": match(
                    screen, guild_main_template, account=context["account"], log=context["log"]
                ),
            }

        raise ValueError(f"State Túi phúc không hợp lệ: {state}")
