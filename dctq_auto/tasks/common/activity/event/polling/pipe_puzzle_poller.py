"""Poller nhận diện trạng thái mini game Nối đường ống nước."""

import time

from dctq_auto.config.constants import (
    _STEP_NGAY_LE_NOI_DUONG_ONG_NUOC,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_THANG,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_BANG_4X4,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_BANG_4X5,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_BANG_5X5,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_4X4,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_4X5,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_5X5,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_XOAY_CUNG_CHIEU,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_XOAY_NGUOC_CHIEU,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_LOI_VAO,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_BAT_DAU,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_AI_KE_TIEP,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_NHAN_THUONG_1,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_NHAN_THUONG_2,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_NHAN_THUONG_3,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_TRO_VE,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_AN_CHO_TRONG_DE_THOAT,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_DA_HOAN_THANH,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_CHUA_CHON_NGAY_LE,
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
    states = ("entry", "pre_classifying", "classifying", "solving", "playing", "reward", "exiting")

    ENTRY_TEMPLATES = {
        "loi_vao_hoat_dong": _TEMPLATE_MAIN_HOAT_DONG,
        "chua_chon_ngay_le": _TEMPLATE_NOI_DUONG_ONG_NUOC_CHUA_CHON_NGAY_LE,
        "loi_vao": _TEMPLATE_NOI_DUONG_ONG_NUOC_LOI_VAO,
        "bat_dau": _TEMPLATE_NOI_DUONG_ONG_NUOC_BAT_DAU,
        "da_hoan_thanh": _TEMPLATE_NOI_DUONG_ONG_NUOC_DA_HOAN_THANH,
        "duong_ong_thang": _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_THANG,
    }
    REWARD_TEMPLATES = {
        "ai_ke_tiep": _TEMPLATE_NOI_DUONG_ONG_NUOC_AI_KE_TIEP,
        "nhan_thuong1": _TEMPLATE_NOI_DUONG_ONG_NUOC_NHAN_THUONG_1,
        "nhan_thuong2": _TEMPLATE_NOI_DUONG_ONG_NUOC_NHAN_THUONG_2,
        "nhan_thuong3": _TEMPLATE_NOI_DUONG_ONG_NUOC_NHAN_THUONG_3,
        "tro_ve": _TEMPLATE_NOI_DUONG_ONG_NUOC_TRO_VE,
        "an_cho_trong_de_thoat": _TEMPLATE_NOI_DUONG_ONG_NUOC_AN_CHO_TRONG_DE_THOAT,
    }

    def __init__(self):
        super().__init__()
        self.templates = get_templates((
            *self.ENTRY_TEMPLATES.values(),
            *self.REWARD_TEMPLATES.values(),
            _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_THANG,
            _TEMPLATE_NOI_DUONG_ONG_NUOC_BANG_4X4,
            _TEMPLATE_NOI_DUONG_ONG_NUOC_BANG_4X5,
            _TEMPLATE_NOI_DUONG_ONG_NUOC_BANG_5X5,
            _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_4X4,
            _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_4X5,
            _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_5X5,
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

        if state == "pre_classifying":
            return {
                "bang_4x4": self._match(
                    screen, _TEMPLATE_NOI_DUONG_ONG_NUOC_BANG_4X4, context
                ),
                "bang_4x5": self._match(
                    screen, _TEMPLATE_NOI_DUONG_ONG_NUOC_BANG_4X5, context
                ),
                "bang_5x5": self._match(
                    screen, _TEMPLATE_NOI_DUONG_ONG_NUOC_BANG_5X5, context
                ),
            }

        if state in ("classifying", "solving"):
            return {"screen": screen}

        if state == "playing":
            return {
                "ai_ke_tiep": self._match(
                    screen, _TEMPLATE_NOI_DUONG_ONG_NUOC_AI_KE_TIEP, context
                ),
                "tro_ve": self._match(
                    screen, _TEMPLATE_NOI_DUONG_ONG_NUOC_TRO_VE, context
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
                screen, _TEMPLATE_NOI_DUONG_ONG_NUOC_DA_HOAN_THANH, context
            ),
            "an_cho_trong_de_thoat": self._match(
                screen, _TEMPLATE_NOI_DUONG_ONG_NUOC_AN_CHO_TRONG_DE_THOAT, context
            ),
        }
