"""Poller nhận diện bàn cờ mini game Tranh đoạt lương lăng."""

import time

from dctq_auto.config.constants import (
    _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_BAT_DAU,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_LOI_VAO,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_AI_KE_TIEP,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_NHAN_THUONG_1,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_NHAN_THUONG_2,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_NHAN_THUONG_3,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_TRO_VE,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_AN_CHO_TRONG_DE_THOAT,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_DA_HOAN_THANH,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_CHUA_CHON_NGAY_LE,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_TRANG_THAI_LAT_4X4,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_TRANG_THAI_LAT_3X3,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_BANG_4X4,
    _TEMPLATE_TRANH_DOAT_LUONG_LANG_BANG_3X3,
    _TEMPLATE_CHUA_CHON_PHUC_LOI,
    _TEMPLATE_MAIN_HOAT_DONG,
)
from dctq_auto.config.step_registry import get_clone_step_registry
from dctq_auto.tasks.common.battle.battle_utils import match, match_all, screen_bgr
from dctq_auto.tasks.common.poller import BasePoller
from dctq_auto.vision.template_matching import match_template
from dctq_auto.vision.template_store import get_templates


class LightsOutPoller(BasePoller):
    """Chỉ nhận diện template theo state; không thao tác trên thiết bị."""

    log_poll_timing = True

    step_id = _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG
    name = get_clone_step_registry().get_label(step_id)
    states = ("entry", "classifying", "solving", "playing", "reward", "exiting")

    ENTRY_TEMPLATES = {
        "loi_vao_hoat_dong": _TEMPLATE_MAIN_HOAT_DONG,
        "chua_chon_ngay_le": _TEMPLATE_TRANH_DOAT_LUONG_LANG_CHUA_CHON_NGAY_LE,
        "loi_vao": _TEMPLATE_TRANH_DOAT_LUONG_LANG_LOI_VAO,
        "bat_dau": _TEMPLATE_TRANH_DOAT_LUONG_LANG_BAT_DAU,
        "bang_4x4": _TEMPLATE_TRANH_DOAT_LUONG_LANG_BANG_4X4,
        "bang_3x3": _TEMPLATE_TRANH_DOAT_LUONG_LANG_BANG_3X3,
        "da_hoan_thanh": _TEMPLATE_TRANH_DOAT_LUONG_LANG_DA_HOAN_THANH,
    }
    BOARD_TEMPLATES = {
        4: {
            "board": _TEMPLATE_TRANH_DOAT_LUONG_LANG_BANG_4X4,
            "lat": _TEMPLATE_TRANH_DOAT_LUONG_LANG_TRANG_THAI_LAT_4X4,
        },
        3: {
            "board": _TEMPLATE_TRANH_DOAT_LUONG_LANG_BANG_3X3,
            "lat": _TEMPLATE_TRANH_DOAT_LUONG_LANG_TRANG_THAI_LAT_3X3,
        },
    }

    def __init__(self):
        super().__init__()
        names = (
            *self.ENTRY_TEMPLATES.values(),
            *(
                template_name
                for templates in self.BOARD_TEMPLATES.values()
                for template_name in templates.values()
            ),
            _TEMPLATE_TRANH_DOAT_LUONG_LANG_AI_KE_TIEP,
            _TEMPLATE_TRANH_DOAT_LUONG_LANG_NHAN_THUONG_1,
            _TEMPLATE_TRANH_DOAT_LUONG_LANG_NHAN_THUONG_2,
            _TEMPLATE_TRANH_DOAT_LUONG_LANG_NHAN_THUONG_3,
            _TEMPLATE_TRANH_DOAT_LUONG_LANG_TRO_VE,
            _TEMPLATE_TRANH_DOAT_LUONG_LANG_AN_CHO_TRONG_DE_THOAT,
            _TEMPLATE_TRANH_DOAT_LUONG_LANG_DA_HOAN_THANH,
            _TEMPLATE_TRANH_DOAT_LUONG_LANG_CHUA_CHON_NGAY_LE,
            _TEMPLATE_CHUA_CHON_PHUC_LOI,
        )
        self.templates = get_templates(names)

    def start(self, context) -> None:
        """Khởi tạo tiến trình mini game với tổng ba bước."""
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
            f"[{context['account'].display_name}] [Tranh đoạt lương lăng] "
            f"Template {template_name}: {time.perf_counter() - started:.3f}s."
        )
        return result

    def _board_size(self, screen, context):
        """Nhận diện loại bàn cờ trước khi dựng ma trận."""
        for size, names in self.BOARD_TEMPLATES.items():
            if self._match(screen, names["board"], context) is not None:
                return size
        return None

    def _board(self, screen, context, size):
        """Chia search_rect thành lưới; ô khớp template lật, còn lại là úp."""
        names = self.BOARD_TEMPLATES[size]
        template = self.templates.get(names["lat"])
        if template is None or template.search_rect is None:
            return []

        top, left, right, bottom = map(int, template.search_rect)
        cell_width = (right - left) / size
        cell_height = (bottom - top) / size
        flipped = set()

        matching_started = time.perf_counter()
        matches = match_all(
            screen, template, account=context["account"],
            log=context["log"], max_matches=size * size,
        )
        context["log"](
            f"[{context['account'].display_name}] [Tranh đoạt lương lăng] "
            f"Nhận diện các ô đã lật ({size}x{size}): "
            f"{time.perf_counter() - matching_started:.3f}s."
        )
        for found in matches:
            center_x = (found.left + found.right) / 2
            center_y = (found.top + found.bottom) / 2
            col = int((center_x - left) / cell_width)
            row = int((center_y - top) / cell_height)
            if 0 <= row < size and 0 <= col < size:
                flipped.add((row, col))

        cells = []
        for row in range(size):
            for col in range(size):
                cells.append({
                    "status": "lat" if (row, col) in flipped else "up",
                    "center": (
                        round(left + (col + 0.5) * cell_width),
                        round(top + (row + 0.5) * cell_height),
                    ),
                })
        return cells

    def _cell_status(self, screen, context, size):
        """Chỉ matching template lật trong ô vừa click để xác nhận thay đổi."""
        template = self.templates.get(self.BOARD_TEMPLATES[size]["lat"])
        if template is None or template.search_rect is None:
            return None

        row, col = context["verify_cell"]
        top, left, right, bottom = map(int, template.search_rect)
        cell_width = (right - left) / size
        cell_height = (bottom - top) / size
        cell_left = round(left + col * cell_width)
        cell_right = round(left + (col + 1) * cell_width)
        cell_top = round(top + row * cell_height)
        cell_bottom = round(top + (row + 1) * cell_height)
        region = screen[cell_top:cell_bottom, cell_left:cell_right]
        if region.size == 0:
            return None

        matching_started = time.perf_counter()
        found = match_template(
            region,
            template.image,
            threshold=template.threshold,
            method=template.method,
            search_rect=(0, 0, region.shape[1], region.shape[0]),
            grayscale=template.grayscale,
        )
        context["log"](
            f"[{context['account'].display_name}] [Tranh đoạt lương lăng] "
            f"Matching ô ({row + 1};{col + 1}): "
            f"{time.perf_counter() - matching_started:.3f}s."
        )
        status = "lat" if found is not None else "up"
        context["log"](
            f"[{context['account'].display_name}] [Tranh đoạt lương lăng] "
            f"Xác nhận ô ({row + 1};{col + 1}): {status}."
        )
        return status

    def check(self, context) -> dict | None:
        state = context["state"]
        if state not in self.states:
            raise ValueError(f"State Tranh đoạt lương lăng không hợp lệ: {state}")

        account = context["account"]
        capture_started = time.perf_counter()
        try:
            screen = screen_bgr(context["device"])
            context["log"](
                f"[{account.display_name}] [Tranh đoạt lương lăng] "
                f"Thời gian chụp màn hình: "
                f"{time.perf_counter() - capture_started:.3f}s."
            )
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

        if state == "classifying":
            return {"board_size": self._board_size(screen, context)}

        if state in ("solving", "playing"):
            size = context.get("board_size")
            if size not in self.BOARD_TEMPLATES:
                return {"cells": []}
            if state == "playing":
                observation = {
                    "cell_status": (
                        self._cell_status(screen, context, size)
                        if context.get("verify_cell") is not None
                        else None
                    ),
                    "ai_ke_tiep": self._match(
                        screen, _TEMPLATE_TRANH_DOAT_LUONG_LANG_AI_KE_TIEP, context
                    ),
                    "tro_ve": self._match(
                        screen, _TEMPLATE_TRANH_DOAT_LUONG_LANG_TRO_VE, context
                    ),
                }
                return observation
            return {"cells": self._board(screen, context, size)}

        if state == "reward":
            return {
                "ai_ke_tiep": self._match(
                    screen, _TEMPLATE_TRANH_DOAT_LUONG_LANG_AI_KE_TIEP, context
                ),
                "nhan_thuong1": self._match(
                    screen, _TEMPLATE_TRANH_DOAT_LUONG_LANG_NHAN_THUONG_1, context
                ),
                "nhan_thuong2": self._match(
                    screen, _TEMPLATE_TRANH_DOAT_LUONG_LANG_NHAN_THUONG_2, context
                ),
                "nhan_thuong3": self._match(
                    screen, _TEMPLATE_TRANH_DOAT_LUONG_LANG_NHAN_THUONG_3, context
                ),
                "tro_ve": self._match(
                    screen, _TEMPLATE_TRANH_DOAT_LUONG_LANG_TRO_VE, context
                ),
                "an_cho_trong_de_thoat": self._match(
                    screen, _TEMPLATE_TRANH_DOAT_LUONG_LANG_AN_CHO_TRONG_DE_THOAT, context
                ),
            }

        return {
            "da_hoan_thanh": self._match(
                screen, _TEMPLATE_TRANH_DOAT_LUONG_LANG_DA_HOAN_THANH, context
            ),
            "an_cho_trong_de_thoat": self._match(
                screen, _TEMPLATE_TRANH_DOAT_LUONG_LANG_AN_CHO_TRONG_DE_THOAT, context
            ),
        }
