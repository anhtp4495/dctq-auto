"""Poller nhận diện trạng thái mini game Nối đường ống nước."""

import time

from dctq_auto.config.constants import (
    _STEP_NGAY_LE_NOI_DUONG_ONG_NUOC,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_THANG,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_XOAY_CUNG_CHIEU,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_XOAY_NGUOC_CHIEU,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_LOI_VAO,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_BAT_DAU,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_AI_KE_TIEP,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_NHAN_THUONG_1,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_NHAN_THUONG_2,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_NHAN_THUONG_3,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_TRO_VE,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_AN_CHO_TRONG_DE_THOAT,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_DA_HOAN_THANH,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_CHUA_CHON_NGAY_LE,
    _TEMPLATE_MAIN_HOAT_DONG,
)
from dctq_auto.config.step_registry import get_clone_step_registry
from dctq_auto.tasks.common.battle.battle_utils import match, screen_bgr
from dctq_auto.tasks.common.poller import BasePoller
from dctq_auto.vision.template_store import get_templates


class PipePuzzlePoller(BasePoller):
    """Chỉ nhận diện trạng thái và dựng tọa độ các ô; không thao tác thiết bị."""

    log_poll_timing = True

    step_id = _STEP_NGAY_LE_NOI_DUONG_ONG_NUOC
    name = get_clone_step_registry().get_label(step_id)
    states = ("entry", "classifying", "solving", "playing", "reward", "exiting")

    ENTRY_TEMPLATES = {
        "loi_vao_hoat_dong": _TEMPLATE_MAIN_HOAT_DONG,
        "chua_chon_ngay_le": _TEMPLATE_TRANH_DOAT_LUONG_LANG_CHUA_CHON_NGAY_LE,
        "loi_vao": _TEMPLATE_TRANH_DOAT_LUONG_LANG_LOI_VAO,
        "bat_dau": _TEMPLATE_TRANH_DOAT_LUONG_LANG_BAT_DAU,
        "da_hoan_thanh": _TEMPLATE_TRANH_DOAT_LUONG_LANG_DA_HOAN_THANH,
        "duong_ong_thang": _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_THANG,
    }
    REWARD_TEMPLATES = {
        "ai_ke_tiep": _TEMPLATE_TRANH_DOAT_LUONG_LANG_AI_KE_TIEP,
        "nhan_thuong1": _TEMPLATE_TRANH_DOAT_LUONG_LANG_NHAN_THUONG_1,
        "nhan_thuong2": _TEMPLATE_TRANH_DOAT_LUONG_LANG_NHAN_THUONG_2,
        "nhan_thuong3": _TEMPLATE_TRANH_DOAT_LUONG_LANG_NHAN_THUONG_3,
        "tro_ve": _TEMPLATE_TRANH_DOAT_LUONG_LANG_TRO_VE,
        "an_cho_trong_de_thoat": _TEMPLATE_TRANH_DOAT_LUONG_LANG_AN_CHO_TRONG_DE_THOAT,
    }

    def __init__(self):
        super().__init__()
        self.templates = get_templates((
            *self.ENTRY_TEMPLATES.values(),
            *self.REWARD_TEMPLATES.values(),
            _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_THANG,
            _TEMPLATE_NOI_DUONG_ONG_NUOC_XOAY_CUNG_CHIEU,
            _TEMPLATE_NOI_DUONG_ONG_NUOC_XOAY_NGUOC_CHIEU,
        ))

    def start(self, context) -> None:
        """Khởi tạo tiến trình ba bước như LightsOutPoller."""
        super().start(context)
        self._ensure_progress(context)
        context["worker"].UpdateProcessInfo(self._progress_id, 0, 3)

    def _match(self, screen, template_name, context):
        template = self.templates.get(template_name)
        if template is None:
            return None
        started = time.perf_counter()
        result = match(
            screen, template,
            account=context["account"], log=context["log"],
        )
        context["log"](
            f"[{context['account'].display_name}] [Nối đường ống nước] "
            f"Template {template_name}: {time.perf_counter() - started:.3f}s."
        )
        return result

    def _create_board(self, context, n):
        """Chia search_rect thành lưới n×n, trả về danh sách ô theo hàng."""
        template = self.templates.get(_TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_THANG)
        if template is None or template.search_rect is None:
            context["log"](
                f"[{context['account'].display_name}] [Nối đường ống nước] "
                "Không tải được template đường ống thẳng hoặc search_rect."
            )
            return []

        top, left, right, bottom = map(int, template.search_rect)
        if right <= left or bottom <= top:
            context["log"](
                f"[{context['account'].display_name}] [Nối đường ống nước] "
                f"search_rect không hợp lệ: {template.search_rect}."
            )
            return []

        cell_width = (right - left) / n
        cell_height = (bottom - top) / n
        cells = []
        for row in range(n):
            for col in range(n):
                cell_left = round(left + col * cell_width)
                cell_right = round(left + (col + 1) * cell_width)
                cell_top = round(top + row * cell_height)
                cell_bottom = round(top + (row + 1) * cell_height)
                cell = {
                    "row": row,
                    "col": col,
                    "rect": (cell_top, cell_left, cell_right, cell_bottom),
                    "center": (
                        round((cell_left + cell_right) / 2),
                        round((cell_top + cell_bottom) / 2),
                    ),
                }
                cells.append(cell)
                context["log"](
                    f"[{context['account'].display_name}] [Nối đường ống nước] "
                    f"Ô ({row + 1};{col + 1}): rect={cell['rect']}, "
                    f"center={cell['center']}."
                )
        context["log"](
            f"[{context['account'].display_name}] [Nối đường ống nước] "
            f"Đã khởi tạo {len(cells)} ô ({n}x{n})."
        )
        return cells

    def check(self, context) -> dict | None:
        state = context["state"]
        if state not in self.states:
            raise ValueError(f"State Nối đường ống nước không hợp lệ: {state}")

        account = context["account"]
        started = time.perf_counter()
        try:
            screen = screen_bgr(context["device"])
        except Exception as exc:
            context["log"](
                f"[{account.display_name}] [Nối đường ống nước] "
                f"Không chụp được màn hình: {exc}"
            )
            return None
        context["log"](
            f"[{account.display_name}] [Nối đường ống nước] "
            f"Thời gian chụp màn hình: {time.perf_counter() - started:.3f}s."
        )

        if state == "entry":
            return {
                key: self._match(screen, template_name, context)
                for key, template_name in self.ENTRY_TEMPLATES.items()
            }

        if state == "classifying":
            # Tạm thời bàn cờ luôn là 10×10; thuật toán nhận diện n sẽ bổ sung sau.
            return {"n": 10}

        if state == "solving":
            return {"cells": self._create_board(context, context.get("board_size", 10))}

        if state == "playing":
            return {
                "ai_ke_tiep": self._match(
                    screen, _TEMPLATE_TRANH_DOAT_LUONG_LANG_AI_KE_TIEP, context
                ),
                "tro_ve": self._match(
                    screen, _TEMPLATE_TRANH_DOAT_LUONG_LANG_TRO_VE, context
                ),
                "xoay_cung_chieu_kim_dong_ho": self._match(
                    screen,
                    _TEMPLATE_NOI_DUONG_ONG_NUOC_XOAY_CUNG_CHIEU,
                    context,
                ),
                "xoay_nguoc_chieu_kim_dong_ho": self._match(
                    screen,
                    _TEMPLATE_NOI_DUONG_ONG_NUOC_XOAY_NGUOC_CHIEU,
                    context,
                ),
            }

        if state == "reward":
            return {
                key: self._match(screen, template_name, context)
                for key, template_name in self.REWARD_TEMPLATES.items()
            }

        return {
            "da_hoan_thanh": self._match(
                screen, _TEMPLATE_TRANH_DOAT_LUONG_LANG_DA_HOAN_THANH, context
            ),
            "an_cho_trong_de_thoat": self._match(
                screen, _TEMPLATE_TRANH_DOAT_LUONG_LANG_AN_CHO_TRONG_DE_THOAT, context
            ),
        }
