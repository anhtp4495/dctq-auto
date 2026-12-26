"""Poller nhận diện trạng thái chọn tab trong Cửa hàng thần bí."""

from dctq_auto.config.constants import (
    _TEMPLATE_CUA_HANG_HE_THONG_CHUA_CHON,
    _TEMPLATE_CUA_HANG_TIEM_THAN_BI_CHUA_CHON,
)
from dctq_auto.tasks.common.battle.battle_utils import match, screen_bgr
from dctq_auto.tasks.common.poller import BasePoller
from dctq_auto.vision.template_store import get_templates


class MysticShopPoller(BasePoller):
    """Chỉ nhận diện hai tab điều hướng; mọi thao tác click thuộc runner."""

    poll_interval = 0.8
    category_key = "shop_mystic"

    def __init__(self):
        super().__init__()
        self.loaded_templates = get_templates((
            _TEMPLATE_CUA_HANG_HE_THONG_CHUA_CHON,
            _TEMPLATE_CUA_HANG_TIEM_THAN_BI_CHUA_CHON,
        ))
        missing = [
            name for name in (
                _TEMPLATE_CUA_HANG_HE_THONG_CHUA_CHON,
                _TEMPLATE_CUA_HANG_TIEM_THAN_BI_CHUA_CHON,
            )
            if self.loaded_templates.get(name) is None
        ]
        if missing:
            raise ValueError(f"Thiếu template Cửa hàng thần bí: {', '.join(missing)}")

    def check(self, context) -> dict | None:
        state = context["state"]
        template_name = {
            "system_tab": _TEMPLATE_CUA_HANG_HE_THONG_CHUA_CHON,
            "mystic_tab": _TEMPLATE_CUA_HANG_TIEM_THAN_BI_CHUA_CHON,
        }.get(state)
        if template_name is None:
            raise ValueError(f"State Cửa hàng thần bí không hợp lệ: {state}")

        screen = screen_bgr(context["device"])
        found = match(
            screen,
            self.loaded_templates[template_name],
            account=context["account"],
            log=context["log"],
        )
        return {"unselected_tab": found}
