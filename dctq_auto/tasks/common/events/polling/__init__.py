"""Factory khởi tạo các poller cho sự kiện dùng chung."""

from dctq_auto.config.constants import (
    _STEP_SU_KIEN_NOEL_NHIEM_VU_HANG_NGAY,
    _STEP_SU_KIEN_SA_BAN_DIEN_VO,
    _STEP_SU_KIEN_TANG_QUA_HANG_NGAY,
)
from dctq_auto.tasks.common.events.polling.military_terrain_model_poller import (
    MilitaryTerrainModelPoller,
)
from dctq_auto.tasks.common.events.polling.daily_gift_poller import (
    DailyGiftPoller,
)
from dctq_auto.tasks.common.events.polling.noel_daily_mission_poller import (
    NoelDailyMissionPoller,
)

__all__ = [
    "DailyGiftPoller",
    "MilitaryTerrainModelPoller",
    "NoelDailyMissionPoller",
    "create_pollers",
]


_POLLERS_BY_STEP = {
    _STEP_SU_KIEN_SA_BAN_DIEN_VO: MilitaryTerrainModelPoller,
    _STEP_SU_KIEN_NOEL_NHIEM_VU_HANG_NGAY: NoelDailyMissionPoller,
    _STEP_SU_KIEN_TANG_QUA_HANG_NGAY: DailyGiftPoller,
}


def create_pollers(context):
    """Tạo poller cho các step Sự kiện được chọn."""
    return [
        poller_type()
        for step_id, poller_type in _POLLERS_BY_STEP.items()
        if step_id in context["steps"]
    ]
