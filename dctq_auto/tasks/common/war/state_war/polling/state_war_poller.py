"""Poller chỉ nhận diện trạng thái của luồng Quốc chiến."""

from dctq_auto.config.constants import (
    _TEMPLATE_MAIN_TRUONG_THANH,
    _TEMPLATE_QUOC_CHIEN_LOI_VAO,
    _TEMPLATE_QUOC_CHIEN_TAT_HUONG_DAN,
    _TEMPLATE_QUOC_CHIEN_CHON_TAT_HUONG_DAN,
    _TEMPLATE_QUOC_CHIEN_THANH_PHAI_CHIEN_DAU1,
    _TEMPLATE_QUOC_CHIEN_THANH_PHAI_CHIEN_DAU2,
    _TEMPLATE_QUOC_CHIEN_HANH_QUAN_THANH_PHAI_CHIEN_DAU,
    _TEMPLATE_QUOC_CHIEN_DEN_THANH_PHAI_CHIEN_DAU,
    _TEMPLATE_QUOC_CHIEN_TAN_CONG,
    _TEMPLATE_QUOC_CHIEN_XUAT_CHIEN,
    _TEMPLATE_QUOC_CHIEN_KHONG_CO_THANH_PHAI_CHIEN_DAU,
    _TEMPLATE_QUOC_CHIEN_CON_0_LUOT,
    _TEMPLATE_QUOC_CHIEN_CON_1_LUOT,
    _TEMPLATE_QUOC_CHIEN_CON_2_LUOT,
    _TEMPLATE_QUOC_CHIEN_CHIEN_BAO,
    _TEMPLATE_QUOC_CHIEN_CHIEN_BAO_CA_NHAN,
    _TEMPLATE_QUOC_CHIEN_DEN_THANH_DA_CHIEN_DAU,
    _TEMPLATE_QUOC_CHIEN_CHIEN_DAU_THANH_1_SAO_CO_THE_TAN_CONG,
    _TEMPLATE_QUOC_CHIEN_CHIEN_DAU_THANH_2_SAO_CO_THE_TAN_CONG,
    _TEMPLATE_QUOC_CHIEN_CHIEN_DAU_THANH_CO_THE_TAN_CONG,
    _TEMPLATE_QUOC_CHIEN_THOAT,
    _TEMPLATE_QUOC_CHIEN_HOI_THANH,
)
from dctq_auto.tasks.common.battle.battle_utils import match, match_all, screen_bgr
from dctq_auto.tasks.common.poller.base_poller import BasePoller
from dctq_auto.vision.template_store import get_templates


_BATTLE_TEMPLATES = (
    _TEMPLATE_QUOC_CHIEN_TAT_HUONG_DAN,
    _TEMPLATE_QUOC_CHIEN_CHON_TAT_HUONG_DAN,
    _TEMPLATE_QUOC_CHIEN_THANH_PHAI_CHIEN_DAU1,
    _TEMPLATE_QUOC_CHIEN_THANH_PHAI_CHIEN_DAU2,
    _TEMPLATE_QUOC_CHIEN_HANH_QUAN_THANH_PHAI_CHIEN_DAU,
    _TEMPLATE_QUOC_CHIEN_KHONG_CO_THANH_PHAI_CHIEN_DAU,
)
_PRIMARY_MARCHING_TEMPLATES = (
    _TEMPLATE_QUOC_CHIEN_HANH_QUAN_THANH_PHAI_CHIEN_DAU,
    _TEMPLATE_QUOC_CHIEN_KHONG_CO_THANH_PHAI_CHIEN_DAU,
)
_REMAINING_TURN_TEMPLATES = (
    _TEMPLATE_QUOC_CHIEN_CON_0_LUOT,
    _TEMPLATE_QUOC_CHIEN_CON_1_LUOT,
    _TEMPLATE_QUOC_CHIEN_CON_2_LUOT,
)
_PRE_SCOUTING_0_TEMPLATES = (
    _TEMPLATE_QUOC_CHIEN_TAN_CONG,
    _TEMPLATE_QUOC_CHIEN_DEN_THANH_PHAI_CHIEN_DAU,
    _TEMPLATE_QUOC_CHIEN_XUAT_CHIEN,
    _TEMPLATE_QUOC_CHIEN_HANH_QUAN_THANH_PHAI_CHIEN_DAU,
)
_PRE_SCOUTING_1_TEMPLATES = (
    _TEMPLATE_QUOC_CHIEN_TAN_CONG,
    _TEMPLATE_QUOC_CHIEN_XUAT_CHIEN,
    _TEMPLATE_QUOC_CHIEN_DEN_THANH_DA_CHIEN_DAU,
    _TEMPLATE_QUOC_CHIEN_CHIEN_BAO_CA_NHAN,
    _TEMPLATE_QUOC_CHIEN_CHIEN_BAO,
)
_PRE_SCOUTING_2_TEMPLATES = (
    _TEMPLATE_QUOC_CHIEN_CHIEN_DAU_THANH_1_SAO_CO_THE_TAN_CONG,
    _TEMPLATE_QUOC_CHIEN_CHIEN_DAU_THANH_2_SAO_CO_THE_TAN_CONG,
    _TEMPLATE_QUOC_CHIEN_CHIEN_DAU_THANH_CO_THE_TAN_CONG,
)
_EXIT_TEMPLATES = (
    _TEMPLATE_QUOC_CHIEN_THOAT,
    _TEMPLATE_QUOC_CHIEN_HOI_THANH,
)
_ALL_TEMPLATES = (
    _TEMPLATE_QUOC_CHIEN_LOI_VAO,
    *_BATTLE_TEMPLATES,
    *_REMAINING_TURN_TEMPLATES,
    *_PRE_SCOUTING_0_TEMPLATES,
    *_PRE_SCOUTING_1_TEMPLATES,
    *_PRE_SCOUTING_2_TEMPLATES,
    *_EXIT_TEMPLATES,
    _TEMPLATE_MAIN_TRUONG_THANH,
)


class StateWarPoller(BasePoller):
    """Chỉ quét template thuộc state hiện tại; không click hay điều phối."""

    name = "Quốc chiến"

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
        state = context["state"]
        try:
            screen = screen_bgr(context["device"])
        except Exception as exc:
            context["log"](
                f"[{context['account'].display_name}] "
                f"Không chụp được màn hình Quốc chiến: {exc}"
            )
            return None

        if state == "entry":
            return {
                "entry_match": self._match(
                    screen, _TEMPLATE_QUOC_CHIEN_LOI_VAO, context
                )
            }

        if state == "marching":
            marching_matches = {}
            for template_name in _BATTLE_TEMPLATES:
                found = self._match(screen, template_name, context)
                if found is not None:
                    marching_matches[template_name] = found

            remaining_turn_matches = {}
            if context.get("scan_remaining_turns"):
                for template_name in _REMAINING_TURN_TEMPLATES:
                    found = self._match(screen, template_name, context)
                    if found is not None:
                        remaining_turn_matches[template_name] = found

            return {
                "marching_matches": marching_matches,
                "remaining_turn_matches": remaining_turn_matches,
            }

        if state == "pre_scouting_0":
            matches = {}
            for template_name in _PRE_SCOUTING_0_TEMPLATES:
                found = self._match(screen, template_name, context)
                if found is not None:
                    matches[template_name] = found
            return {"pre_scouting_0_matches": matches}

        if state == "battle":
            return {"battle_matches": {}}

        if state == "pre_scouting_1":
            matches = {}
            for template_name in _PRE_SCOUTING_1_TEMPLATES:
                found = self._match(screen, template_name, context)
                if found is not None:
                    matches[template_name] = found
            return {"pre_scouting_1_matches": matches}

        if state == "pre_scouting_2":
            city_matches = {}
            for template_name in _PRE_SCOUTING_2_TEMPLATES:
                city_matches[template_name] = match_all(
                    screen,
                    self.templates.get(template_name),
                    account=context["account"],
                    log=context["log"],
                    max_matches=5,
                )
            return {"city_matches": city_matches}

        if state == "scouting":
            return {"scouting_matches": {}}

        if state == "exiting":
            exit_matches = {}
            for template_name in _EXIT_TEMPLATES:
                found = self._match(screen, template_name, context)
                if found is not None:
                    exit_matches[template_name] = found
            main_match = self._match(
                screen, _TEMPLATE_MAIN_TRUONG_THANH, context
            )
            return {
                "exit_matches": exit_matches,
                "main_match": main_match,
            }

        raise ValueError(f"Nhãn polling Quốc chiến không hợp lệ: {state}")
