"""Poller nhận diện bàn cờ mini game Tranh đoạt lương lăng."""

from dctq_auto.config.constants import (
    _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_BAT_DAU,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_LOI_VAO,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_NHAN_THUONG,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_THOAT,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_TRANG_THAI_LAT,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_TRANG_THAI_UP,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_GOC_TREN_TRANG_THAI_UP,
    _TEMPLATE_CHUA_CHON_PHUC_LOI,
)
from dctq_auto.config.step_registry import get_clone_step_registry
from dctq_auto.tasks.common.battle.battle_utils import match, match_all, screen_bgr
from dctq_auto.tasks.common.poller import BasePoller
from dctq_auto.vision.template_store import get_templates


class LightsOutPoller(BasePoller):
    """Chỉ nhận diện template theo state; không thao tác trên thiết bị."""

    step_id = _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG
    name = get_clone_step_registry().get_label(step_id)
    states = ("entry", "solving", "playing", "reward", "exiting")

    ENTRY_TEMPLATES = {
        "loi_vao": _TEMPLATE_TRANH_DOAT_LUONG_LANG_LOI_VAO,
        "bat_dau": _TEMPLATE_TRANH_DOAT_LUONG_LANG_BAT_DAU,
        "trang_thai_lat": _TEMPLATE_TRANH_DOAT_LUONG_LANG_TRANG_THAI_LAT,
        "trang_thai_up": _TEMPLATE_TRANH_DOAT_LUONG_LANG_GOC_TREN_TRANG_THAI_UP,
    }
    BOARD_TEMPLATES = {
        "lat": _TEMPLATE_TRANH_DOAT_LUONG_LANG_TRANG_THAI_LAT,
        "up": _TEMPLATE_TRANH_DOAT_LUONG_LANG_GOC_TREN_TRANG_THAI_UP,
    }

    def __init__(self):
        super().__init__()
        names = (
            *self.ENTRY_TEMPLATES.values(),
            *self.BOARD_TEMPLATES.values(),
            _TEMPLATE_TRANH_DOAT_LUONG_LANG_TRANG_THAI_UP,
            _TEMPLATE_TRANH_DOAT_LUONG_LANG_NHAN_THUONG,
            _TEMPLATE_TRANH_DOAT_LUONG_LANG_THOAT,
            _TEMPLATE_CHUA_CHON_PHUC_LOI,
        )
        self.templates = get_templates(names)

    def _match(self, screen, template_name, context):
        template = self.templates.get(template_name)
        if template is None:
            return None
        return match(
            screen, template,
            account=context["account"], log=context["log"],
        )

    def _board(self, screen, context):
        """Quét mọi ô lật/úp; vị trí được xác định từ RECT từng template."""
        cells = []
        for status, template_name in self.BOARD_TEMPLATES.items():
            template = self.templates.get(template_name)
            if template is None:
                continue
            for found in match_all(
                screen, template, account=context["account"],
                log=context["log"], max_matches=16,
            ):
                if status == "up":
                    # Template góc trên chỉ là dải viền; quy đổi về tâm ô
                    # bằng vị trí tương đối của rect trạng thái úp trên ảnh nguồn.
                    anchor_top, anchor_left, _, _ = template.rect
                    up_top, up_left, up_right, up_bottom = self.templates[
                        _TEMPLATE_TRANH_DOAT_LUONG_LANG_TRANG_THAI_UP
                    ].rect
                    center = (
                        round(found.left + (up_left + up_right) / 2 - anchor_left),
                        round(found.top + (up_top + up_bottom) / 2 - anchor_top),
                    )
                else:
                    center = (
                        round((found.left + found.right) / 2),
                        round((found.top + found.bottom) / 2),
                    )
                cells.append({
                    "status": status,
                    "center": center,
                    "match": found,
                })
        cells.sort(key=lambda cell: (cell["center"][1], cell["center"][0]))
        return cells

    def check(self, context) -> dict | None:
        state = context["state"]
        if state not in self.states:
            raise ValueError(f"State Tranh đoạt lương lăng không hợp lệ: {state}")

        account = context["account"]
        try:
            screen = screen_bgr(context["device"])
        except Exception as exc:
            context["log"](
                f"[{account.display_name}] [Tranh đoạt lương lăng] "
                f"Không chụp được màn hình: {exc}"
            )
            return None

        if state == "entry":
            return {
                key: self._match(screen, template_name, context)
                for key, template_name in self.ENTRY_TEMPLATES.items()
            }

        if state in ("solving", "playing"):
            return {"cells": self._board(screen, context)}

        if state == "reward":
            return {
                "nhan_thuong": self._match(
                    screen, _TEMPLATE_TRANH_DOAT_LUONG_LANG_NHAN_THUONG, context
                ),
                "thoat": self._match(
                    screen, _TEMPLATE_TRANH_DOAT_LUONG_LANG_THOAT, context
                ),
            }

        return {
            "chua_chon_phuc_loi": self._match(
                screen, _TEMPLATE_CHUA_CHON_PHUC_LOI, context
            )
        }
