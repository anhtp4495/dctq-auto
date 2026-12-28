"""Factory khởi tạo các poller cho nhóm cửa hàng mới."""

from dctq_auto.config.constants import _STEP_CUA_HANG_THAN_BI
from dctq_auto.tasks.common.shop_new.polling.mystic_shop_poller import MysticShopPoller

__all__ = [
    "MysticShopPoller",
    "create_pollers",
]


_POLLERS_BY_STEP = {
    _STEP_CUA_HANG_THAN_BI: MysticShopPoller,
}


def create_pollers(context):
    """Tạo poller cho các step cửa hàng mới được chọn."""
    return [
        poller_type()
        for step_id, poller_type in _POLLERS_BY_STEP.items()
        if step_id in context["steps"]
    ]
