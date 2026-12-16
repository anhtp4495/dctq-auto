"""Poller chỉ nhận diện trạng thái entry và nhận Lễ bao Quốc Vận."""

from dctq_auto.config.constants import (
    _STEP_QUOC_VAN,
    _TEMPLATE_CHUA_CHON_LE_BAO_QUOC_VAN,
    _TEMPLATE_CHUA_CHON_PHUC_LOI,
    _TEMPLATE_DA_NHAN_LE_BAO_MIEN_PHI,
    _TEMPLATE_DANG_CHON_LE_BAO_QUOC_VAN,
    _TEMPLATE_DANG_CHON_PHUC_LOI,
    _TEMPLATE_MAIN_HOAT_DONG,
    _TEMPLATE_NHAN_LE_BAO_MIEN_PHI,
    _TEMPLATE_TAT_THONG_BAO_NHAN_LE_BAO_MIEN_PHI1,
    _TEMPLATE_TAT_THONG_BAO_NHAN_LE_BAO_MIEN_PHI2,
)
from dctq_auto.config.step_registry import get_clone_step_registry
from dctq_auto.tasks.common.battle.battle_utils import match, screen_bgr
from dctq_auto.tasks.common.poller import BasePoller
from dctq_auto.vision.template_store import get_templates


class NationalFortuneGiftPoller(BasePoller):
    """Chỉ quét template theo state do runner truyền trong context."""

    name = get_clone_step_registry().get_label(_STEP_QUOC_VAN)
    ENTRY_TEMPLATE_NAMES = (
        _TEMPLATE_DANG_CHON_LE_BAO_QUOC_VAN,
        _TEMPLATE_CHUA_CHON_LE_BAO_QUOC_VAN,
        _TEMPLATE_DANG_CHON_PHUC_LOI,
        _TEMPLATE_CHUA_CHON_PHUC_LOI,
        _TEMPLATE_MAIN_HOAT_DONG,
    )
    TEMPLATE_NAMES = (
        _TEMPLATE_NHAN_LE_BAO_MIEN_PHI,
        _TEMPLATE_DA_NHAN_LE_BAO_MIEN_PHI,
        _TEMPLATE_TAT_THONG_BAO_NHAN_LE_BAO_MIEN_PHI1,
        _TEMPLATE_TAT_THONG_BAO_NHAN_LE_BAO_MIEN_PHI2,
        _TEMPLATE_DANG_CHON_LE_BAO_QUOC_VAN,
    )
    ALL_TEMPLATE_NAMES = tuple(dict.fromkeys((*ENTRY_TEMPLATE_NAMES, *TEMPLATE_NAMES)))
    STATE_BY_TEMPLATE = {
        _TEMPLATE_NHAN_LE_BAO_MIEN_PHI: "claim_available",
        _TEMPLATE_DA_NHAN_LE_BAO_MIEN_PHI: "claimed",
        _TEMPLATE_TAT_THONG_BAO_NHAN_LE_BAO_MIEN_PHI1: "dismiss_notice",
        _TEMPLATE_TAT_THONG_BAO_NHAN_LE_BAO_MIEN_PHI2: "dismiss_notice",
        _TEMPLATE_DANG_CHON_LE_BAO_QUOC_VAN: "tab_selected",
    }

    def __init__(self):
        super().__init__()
        self.templates = get_templates(self.ALL_TEMPLATE_NAMES)

    def _match_templates(self, screen, names, context):
        matches = {}
        for template_name in names:
            template = self.templates.get(template_name)
            if template is None:
                continue
            found = match(
                screen,
                template,
                account=context["account"],
                log=context["log"],
            )
            if found is None:
                continue
            matches[template_name] = found
        return matches

    def check(self, context) -> dict | None:
        """Trả các template khớp trong state entry hoặc collect."""
        try:
            screen = screen_bgr(context["device"])
        except Exception as exc:
            context["log"](
                f"[{context['account'].display_name}] "
                f"Không chụp được màn hình Quốc Vận: {exc}"
            )
            return None

        state = context["state"]
        if state == "entry":
            return {
                "entry_matches": self._match_templates(
                    screen, self.ENTRY_TEMPLATE_NAMES, context
                )
            }
        if state == "collect":
            return {
                "gift_matches": self._match_templates(
                    screen, self.TEMPLATE_NAMES, context
                )
            }
        raise ValueError(f"State Quốc Vận không hợp lệ: {state}")

    def poll(self, *args):
        """Hỗ trợ poll(context) và giữ chữ ký poll legacy của task_perk."""
        if len(args) == 1 and isinstance(args[0], dict):
            return super().poll(args[0])
        return self._poll_legacy(*args)

    def _poll_legacy(self, screen_bgr, templates, account, log) -> dict:
        """Giao diện tương thích với task_perk cũ."""
        for template_name in self.TEMPLATE_NAMES:
            template = templates.get(template_name)
            if template is None:
                log(
                    f"[{account.display_name}] Không tải được template "
                    f"{template_name}; bỏ qua."
                )
                continue
            found = match(
                screen_bgr, template, account=account, log=log
            )
            if found is None:
                continue
            return {
                "state": self.STATE_BY_TEMPLATE[template_name],
                "template_name": template_name,
                "template": template,
                "match": found,
            }
        return {
            "state": "not_found",
            "template_name": None,
            "template": None,
            "match": None,
        }
