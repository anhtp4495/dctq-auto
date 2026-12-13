"""Poller nhận diện dự đoán và trạng thái thoát Tranh Bá Khu Vực."""

from dctq_auto.config.constants import (
    _TEMPLATE_MAIN_TRUONG_THANH,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_HOI_THANH,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_LOI_VAO,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT_TRO_UY,
)
from dctq_auto.tasks.common.battle.battle_utils import match, match_all, screen_bgr
from dctq_auto.tasks.common.poller.base_poller import BasePoller
from dctq_auto.vision.template_store import get_templates


_EXIT_TEMPLATES = (
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT_TRO_UY,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_HOI_THANH,
)
_PREDICTION_TEMPLATE = _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN
_ENTRY_TEMPLATE = _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_LOI_VAO
_MAIN_TEMPLATE = _TEMPLATE_MAIN_TRUONG_THANH
_ALL_TEMPLATES = (*_EXIT_TEMPLATES, _ENTRY_TEMPLATE, _PREDICTION_TEMPLATE, _MAIN_TEMPLATE)


class RegionalRankedBattlePredictionPoller(BasePoller):
    """Chỉ nhận diện; mọi thao tác click do task runner thực hiện."""

    name = "Tranh Bá Khu Vực - Dự đoán"

    def __init__(self):
        super().__init__()
        self.templates = get_templates(_ALL_TEMPLATES)
        self.started = False

    def check(self, context) -> dict | None:
        """Quét Dự đoán và các nút thoát, không thực hiện thao tác trên màn hình."""
        try:
            screen = screen_bgr(context["device"])
        except Exception as exc:
            context["log"](
                f"[{context['account'].display_name}] "
                f"Không chụp được màn hình Tranh Bá: {exc}"
            )
            return None

        prediction_matches = match_all(
            screen,
            self.templates.get(_PREDICTION_TEMPLATE),
            account=context["account"],
            log=context["log"],
            max_matches=8,
        )

        entry_match = match(
            screen,
            self.templates.get(_ENTRY_TEMPLATE),
            account=context["account"],
            log=context["log"],
        )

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

        if prediction_matches or exit_matches:
            self.started = True

        main_match = match(
            screen,
            self.templates.get(_MAIN_TEMPLATE),
            account=context["account"],
            log=context["log"],
        )

        return {
            "started": self.started,
            "prediction_matches": prediction_matches,
            "entry_match": entry_match,
            "exit_matches": exit_matches,
            "main_detected": main_match is not None,
        }
