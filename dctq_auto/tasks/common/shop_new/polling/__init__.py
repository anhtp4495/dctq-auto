"""Factory khởi tạo poller cho các shop mới."""

from dctq_auto.config.constants import (
    _STEP_CUA_HANG_THAN_BI,
    _STEP_CUA_HANG_THAN_BINH,
)
from dctq_auto.tasks.common.shop_new.polling.divine_weapon_shop_poller import DivineWeaponShopPoller
from dctq_auto.tasks.common.shop_new.polling.mystic_shop_poller import MysticShopPoller

__all__ = [
    "DivineWeaponShopPoller",
    "MysticShopPoller",
    "create_pollers",
]


_POLLERS_BY_STEP = {
    _STEP_CUA_HANG_THAN_BI: MysticShopPoller,
    _STEP_CUA_HANG_THAN_BINH: DivineWeaponShopPoller,
}


def create_pollers(context):
    """Tạo poller theo step ID và trả về ánh xạ step -> poller."""
    return {
        step_id: poller_type()
        for step_id, poller_type in _POLLERS_BY_STEP.items()
        if step_id in context["steps"]
    }
