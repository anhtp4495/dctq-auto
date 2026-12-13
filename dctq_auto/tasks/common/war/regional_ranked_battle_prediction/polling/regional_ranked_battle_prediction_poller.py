"""Poller nhận diện theo từng nhãn của Tranh Bá Khu Vực - Dự đoán."""

from dataclasses import replace

from dctq_auto.config.constants import (
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_LOI_VAO,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT_TRO_UY,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_HOI_THANH,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_BANG_THANH_LONG,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_BANG_BACH_HO,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_BANG_CHU_TUOC,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_BANG_HUYEN_VU,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_BANG_KE_TIEP,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_CHON_DU_DOAN1,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_CHON_DU_DOAN2,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_TRO_UY,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_DA_TRO_UY,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_XAC_NHAN_TRO_UY,
)
from dctq_auto.tasks.common.battle.battle_utils import match, match_all, screen_bgr
from dctq_auto.tasks.common.poller.base_poller import BasePoller
from dctq_auto.vision.template_store import get_templates


_ENTRY_TEMPLATE = _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_LOI_VAO
_ENTRY_EXIT_TRIGGER_TEMPLATE = _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT
_PREDICTION_TEMPLATE = _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN
_TABLE_TEMPLATES = {
    "Thanh Long": _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_BANG_THANH_LONG,
    "Bạch Hổ": _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_BANG_BACH_HO,
    "Chu Tước": _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_BANG_CHU_TUOC,
    "Huyền Vũ": _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_BANG_HUYEN_VU,
}
_NEXT_TABLE_TEMPLATE = _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_BANG_KE_TIEP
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
    *_TABLE_TEMPLATES.values(),
    _NEXT_TABLE_TEMPLATE,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_CHON_DU_DOAN1,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_CHON_DU_DOAN2,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_TRO_UY,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_DA_TRO_UY,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_XAC_NHAN_TRO_UY,
)


class RegionalRankedBattlePredictionPoller(BasePoller):
    """Chỉ nhận diện template thuộc nhãn hiện tại; không thực hiện thao tác."""

    name = "Tranh Bá Khu Vực - Dự đoán"

    def __init__(self):
        super().__init__()
        self.templates = get_templates(_ALL_TEMPLATES)

    def _match(self, screen, template_name, context, *, template=None):
        return match(
            screen,
            template if template is not None else self.templates.get(template_name),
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
            cached_target_rect = context.get("target_prediction_rect")
            if cached_target_rect is not None:
                targeted_template = replace(
                    self.templates.get(_PREDICTION_TEMPLATE),
                    search_rect=cached_target_rect,
                )
                cached_target_match = self._match(
                    screen,
                    _PREDICTION_TEMPLATE,
                    context,
                    template=targeted_template,
                )
                prediction_matches = (
                    [cached_target_match] if cached_target_match is not None else []
                )
            else:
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

        if state == "table_selection":
            table_matches = {}
            for table_name, template_name in _TABLE_TEMPLATES.items():
                result = self._match(screen, template_name, context)
                if result is not None:
                    table_matches[table_name] = result
            next_match = self._match(screen, _NEXT_TABLE_TEMPLATE, context)
            return {
                "table_matches": table_matches,
                "next_match": next_match,
            }

        if state == "prediction_seen":
            target_rect = context.get("target_prediction_rect")
            if target_rect is not None:
                targeted_template = replace(
                    self.templates.get(_PREDICTION_TEMPLATE),
                    search_rect=target_rect,
                )
                target_match = self._match(
                    screen,
                    _PREDICTION_TEMPLATE,
                    context,
                    template=targeted_template,
                )
                return {"target_match": target_match}

            prediction_matches = match_all(
                screen,
                self.templates.get(_PREDICTION_TEMPLATE),
                account=context["account"],
                log=context["log"],
                max_matches=8,
            )
            return {"prediction_matches": prediction_matches}

        if state == "prediction_result":
            choice_match = None
            choice_template = context.get("choice_template")
            if not context.get("choice_clicked", False) and choice_template:
                choice_match = self._match(screen, choice_template, context)
            tro_uy_match = self._match(
                screen, _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_TRO_UY, context
            )
            da_tro_uy_match = self._match(
                screen, _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_DA_TRO_UY, context
            )
            xac_nhan_tro_uy_match = self._match(
                screen,
                _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_XAC_NHAN_TRO_UY,
                context,
            )
            return {
                "choice_match": choice_match,
                "tro_uy_match": tro_uy_match,
                "da_tro_uy_match": da_tro_uy_match,
                "xac_nhan_tro_uy_match": xac_nhan_tro_uy_match,
            }

        if state == "exiting":
            exit_matches = {}
            for template_name in _EXIT_TEMPLATES:
                result = self._match(screen, template_name, context)
                if result is not None:
                    exit_matches[template_name] = result
            return {"exit_matches": exit_matches}

        raise ValueError(f"Nhãn polling không hợp lệ: {state}")
