"""Poller nhận diện và thu Trưng thu thuế trong các khung giờ quy định."""

from dctq_auto.config.constants import (
    _STEP_TRUNG_THU_THUE,
    _TEMPLATE_CHUA_CHON_PHUC_LOI,
    _TEMPLATE_CHUA_CHON_TRUNG_THU_THUE,
    _TEMPLATE_DA_TRUNG_THU_THUE,
    _TEMPLATE_DANG_CHON_PHUC_LOI,
    _TEMPLATE_DANG_CHON_TRUNG_THU_THUE,
    _TEMPLATE_MAIN_HOAT_DONG,
    _TEMPLATE_TRUNG_THU_THUE,
    _TEMPLATE_TRUNG_THU_THUE_AN_CHO_TRONG_DE_THOAT,
)
from dctq_auto.config.step_registry import get_clone_step_registry
from dctq_auto.tasks.common.battle.battle_utils import match, screen_bgr
from dctq_auto.tasks.common.poller import BasePoller
from dctq_auto.vision.template_store import get_templates


class CollectTributePoller(BasePoller):
    """Nhận diện lối vào và trạng thái thu Trưng thu thuế."""

    name = get_clone_step_registry().get_label(_STEP_TRUNG_THU_THUE)
    category_key = "collect_tribute"
    ENTRY_TEMPLATE_NAMES = (
        _TEMPLATE_DANG_CHON_TRUNG_THU_THUE,
        _TEMPLATE_CHUA_CHON_TRUNG_THU_THUE,
        _TEMPLATE_DANG_CHON_PHUC_LOI,
        _TEMPLATE_CHUA_CHON_PHUC_LOI,
        _TEMPLATE_MAIN_HOAT_DONG,
    )

    def __init__(self):
        super().__init__()
        self._templates = get_templates((
            *self.ENTRY_TEMPLATE_NAMES,
            _TEMPLATE_TRUNG_THU_THUE,
            _TEMPLATE_DA_TRUNG_THU_THUE,
            _TEMPLATE_TRUNG_THU_THUE_AN_CHO_TRONG_DE_THOAT,
        ))

    def check(self, context) -> dict | None:
        """Nhận diện các template dùng để vào màn hình Trưng thu thuế."""
        state = context["state"]
        if state == "exiting":
            return None
        if state == "entry":
            account = context["account"]
            log = context["log"]
            screen = screen_bgr(context["device"])
            entry_matches = {}
            for template_name in self.ENTRY_TEMPLATE_NAMES:
                template = self._templates.get(template_name)
                if template is None:
                    continue
                found = match(screen, template, account=account, log=log)
                if found is not None:
                    entry_matches[template_name] = found
            return {"entry_matches": entry_matches}

        if state == "collect":
            account = context["account"]
            log = context["log"]
            screen = screen_bgr(context["device"])
            collect_matches = {}
            for template_name in (
                _TEMPLATE_TRUNG_THU_THUE,
                _TEMPLATE_DA_TRUNG_THU_THUE,
                _TEMPLATE_TRUNG_THU_THUE_AN_CHO_TRONG_DE_THOAT,
            ):
                template = self._templates.get(template_name)
                if template is None:
                    continue
                found = match(screen, template, account=account, log=log)
                if found is not None:
                    collect_matches[template_name] = found
            return {"collect_matches": collect_matches}

        raise ValueError(f"State Trưng thu thuế không hợp lệ: {state}")
