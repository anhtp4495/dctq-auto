"""Factory khởi tạo poller cho các sự kiện dùng chung."""

from dctq_auto.config.constants import (
    _STEP_SU_KIEN_SA_BAN_DIEN_VO,
    _STEP_SU_KIEN_TANG_QUA_HANG_NGAY,
)
from dctq_auto.tasks.common.events.polling.military_terrain_model_poller import (
    MilitaryTerrainModelPoller,
)
from dctq_auto.tasks.common.events.polling.daily_gift_poller import (
    DailyGiftPoller,
)


def create_poller(step: str, context):
    """Khởi tạo poller tương ứng với step sự kiện."""
    if step == _STEP_SU_KIEN_SA_BAN_DIEN_VO:
        return MilitaryTerrainModelPoller()
    if step == _STEP_SU_KIEN_TANG_QUA_HANG_NGAY:
        return DailyGiftPoller()

    raise ValueError(f"Chưa đăng ký poller cho step sự kiện: {step}")
