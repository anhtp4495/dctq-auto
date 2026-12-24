"""Factory khởi tạo các poller cho sự kiện dùng chung."""

from dctq_auto.config.constants import (
    _STEP_SU_KIEN_NOEL_NHIEM_VU_HANG_NGAY,
    _STEP_SU_KIEN_SA_BAN_DIEN_VO,
    _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG,
)
from dctq_auto.tasks.common.events.polling.military_terrain_model_poller import (
    MilitaryTerrainModelPoller,
)
from dctq_auto.tasks.common.activity.event.polling.lights_out_poller import LightsOutPoller
from dctq_auto.tasks.common.events.polling.noel_daily_mission_poller import (
    NoelDailyMissionPoller,
)

__all__ = [
    "MilitaryTerrainModelPoller",
    "NoelDailyMissionPoller",
    "LightsOutPoller",
    "create_pollers",
]


_POLLERS_BY_STEP = {
    _STEP_SU_KIEN_SA_BAN_DIEN_VO: MilitaryTerrainModelPoller,
    _STEP_SU_KIEN_NOEL_NHIEM_VU_HANG_NGAY: NoelDailyMissionPoller,
    _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG: LightsOutPoller,
}


def create_pollers(context):
    """Tạo poller cho các step Sự kiện được chọn."""
    return [
        poller_type()
        for step_id, poller_type in _POLLERS_BY_STEP.items()
        if step_id in context["steps"]
    ]
