"""Poller nhận diện các màn hình Giftcode trong Hoạt động - Phúc lợi."""

from dctq_auto.config.constants import (
    _STEP_HOAT_DONG_PHUC_LOI_GIFFCODE,
    _TEMPLATE_CHUA_CHON_GIFT_CODE,
    _TEMPLATE_DANG_CHON_GIFT_CODE,
    _TEMPLATE_DANG_CHON_PHUC_LOI,
    _TEMPLATE_GIFTCODE_AN_CHO_TRONG_DE_THOAT,
    _TEMPLATE_GIFTCODE_LOI_VAO,
    _TEMPLATE_GIFTCODE_NHAP_MA,
)
from dctq_auto.config.step_registry import get_clone_step_registry
from dctq_auto.tasks.common.battle.battle_utils import match, screen_bgr
from dctq_auto.tasks.common.poller import BasePoller
from dctq_auto.vision.template_store import get_templates


class GiftcodePoller(BasePoller):
    """Chỉ quét template theo state; mọi thao tác do runner thực hiện."""

    name = get_clone_step_registry().get_label(_STEP_HOAT_DONG_PHUC_LOI_GIFFCODE)
    step_id = _STEP_HOAT_DONG_PHUC_LOI_GIFFCODE
    states = ("entry", "reward", "exiting")

    ENTRY_TEMPLATE_NAMES = (
        _TEMPLATE_DANG_CHON_GIFT_CODE,
        _TEMPLATE_CHUA_CHON_GIFT_CODE,
        _TEMPLATE_DANG_CHON_PHUC_LOI,
    )
    REWARD_TEMPLATE_NAMES = (
        _TEMPLATE_GIFTCODE_LOI_VAO,
        _TEMPLATE_GIFTCODE_NHAP_MA,
        _TEMPLATE_GIFTCODE_AN_CHO_TRONG_DE_THOAT,
    )

    def __init__(self):
        super().__init__()
        self.templates = get_templates(
            (*self.ENTRY_TEMPLATE_NAMES, *self.REWARD_TEMPLATE_NAMES)
        )

    def check(self, context) -> dict | None:
        """Trả về các match thuộc state hiện tại, không thao tác thiết bị."""
        state = context["state"]
        if state not in self.states:
            raise ValueError(f"State Giftcode không hợp lệ: {state}")

        account = context["account"]
        log = context["log"]
        try:
            screen = screen_bgr(context["device"])
        except Exception as exc:
            log(
                f"[{account.display_name}] Không chụp được màn hình Giftcode: {exc}"
            )
            return None

        template_names = (
            self.ENTRY_TEMPLATE_NAMES if state == "entry"
            else self.REWARD_TEMPLATE_NAMES
        )
        matches = {}
        for template_name in template_names:
            template = self.templates.get(template_name)
            if template is None:
                continue
            found = match(screen, template, account=account, log=log)
            if found is not None:
                matches[template_name] = found
        return {"matches": matches}
