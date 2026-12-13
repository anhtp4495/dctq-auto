"""Poller nhận diện theo từng nhãn của Tranh Bá Khu Vực - Dự đoán."""

from dctq_auto.config.constants import (
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_LOI_VAO,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT_TRO_UY,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_HOI_THANH,
)
from dctq_auto.tasks.common.battle.battle_utils import match, match_all, screen_bgr
from dctq_auto.tasks.common.poller.base_poller import BasePoller
from dctq_auto.vision.template_store import get_templates


_ENTRY_TEMPLATE = _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_LOI_VAO
_ENTRY_EXIT_TRIGGER_TEMPLATE = _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT
_PREDICTION_TEMPLATE = _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN
_EXIT_TEMPLATES = (
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT_TRO_UY,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_HOI_THANH,
)
_ALL_TEMPLATES = (
    _ENTRY_TEMPLATE,
    _ENTRY_EXIT_TRIGGER_TEMPLATE,
    _PREDICTION_TEMPLATE,
    *_EXIT_TEMPLATES,
)


class RegionalRankedBattlePredictionPoller(BasePoller):
    """Chỉ nhận diện template thuộc nhãn hiện tại; không thực hiện thao tác."""

    name = "Tranh Bá Khu Vực - Dự đoán"

    def __init__(self):
        super().__init__()
        self.templates = get_templates(_ALL_TEMPLATES)

    def _match(self, screen, template_name, context):
        return match(
            screen,
            self.templates.get(template_name),
            account=context["account"],
            log=context["log"],
        )

    def check(self, context) -> dict | None:
        """Chỉ quét nhóm template được quy định cho nhãn hiện tại."""
        state = context["state"]
        try:
            screen = screen_bgr(context["device"])
        except Exception as exc:
            context["log"](
                f"[{context['account'].display_name}] "
                f"Không chụp được màn hình Tranh Bá: {exc}"
            )
            return None

        if state == "entry":
            entry_match = self._match(screen, _ENTRY_TEMPLATE, context)
            prediction_matches = match_all(
                screen,
                self.templates.get(_PREDICTION_TEMPLATE),
                account=context["account"],
                log=context["log"],
                max_matches=8,
            )
            exit_trigger_match = self._match(
                screen, _ENTRY_EXIT_TRIGGER_TEMPLATE, context
            )
            return {
                "entry_match": entry_match,
                "prediction_matches": prediction_matches,
                "exit_trigger_match": exit_trigger_match,
            }

        if state == "prediction_seen":
            prediction_matches = match_all(
                screen,
                self.templates.get(_PREDICTION_TEMPLATE),
                account=context["account"],
                log=context["log"],
                max_matches=8,
            )
            return {"prediction_matches": prediction_matches}

        if state == "exiting":
            exit_matches = {}
            for template_name in _EXIT_TEMPLATES:
                result = self._match(screen, template_name, context)
                if result is not None:
                    exit_matches[template_name] = result
            return {"exit_matches": exit_matches}

        raise ValueError(f"Nhãn polling không hợp lệ: {state}")
