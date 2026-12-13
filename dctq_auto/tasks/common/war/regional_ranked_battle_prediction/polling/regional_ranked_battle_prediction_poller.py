"""Poller nhận diện trạng thái thoát Tranh Bá Khu Vực - Dự đoán."""

from dctq_auto.config.constants import (
    _TEMPLATE_MAIN_TRUONG_THANH,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_HOI_THANH,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT_TRO_UY,
)
from dctq_auto.tasks.common.battle.battle_utils import match, screen_bgr
from dctq_auto.tasks.common.poller.base_poller import BasePoller
from dctq_auto.vision.template_store import get_templates


_EXIT_TEMPLATES = (
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT_TRO_UY,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_HOI_THANH,
)
_MAIN_TEMPLATE = _TEMPLATE_MAIN_TRUONG_THANH
_ALL_TEMPLATES = (*_EXIT_TEMPLATES, _MAIN_TEMPLATE)


class RegionalRankedBattlePredictionPoller(BasePoller):
    """Nhận diện các nút thoát và xác nhận đã về màn hình Trưởng Thành."""

    name = "Tranh Bá Khu Vực - Dự đoán"

    def __init__(self):
        super().__init__()
        self.templates = get_templates(_ALL_TEMPLATES)

    def check(self, context) -> dict | None:
        """Trả về các nút thoát đang hiện và trạng thái màn hình chính."""
        try:
            screen = screen_bgr(context["device"])
        except Exception as exc:
            context["log"](
                f"[{context['account'].display_name}] "
                f"Không chụp được màn hình khi thoát Tranh Bá: {exc}"
            )
            return None

        exit_matches = {}
        for template_name in _EXIT_TEMPLATES:
            result = match(
                screen,
                self.templates.get(template_name),
                account=context["account"],
                log=context["log"],
            )
            if result is not None:
                exit_matches[template_name] = result

        main_match = match(
            screen,
            self.templates.get(_MAIN_TEMPLATE),
            account=context["account"],
            log=context["log"],
        )

        return {
            "exit_matches": exit_matches,
            "main_detected": main_match is not None,
        }
