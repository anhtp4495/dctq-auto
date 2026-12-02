"""Factory khởi tạo poller cho các sự kiện dùng chung."""

from dctq_auto.config.constants import _STEP_SU_KIEN_SA_BAN_DIEN_VO
from dctq_auto.tasks.common.events.polling.military_terrain_model_poller import (
    MilitaryTerrainModelPoller,
)


def create_poller(step: str, context):
    """Khởi tạo poller tương ứng với step sự kiện."""
    if step == _STEP_SU_KIEN_SA_BAN_DIEN_VO:
        return MilitaryTerrainModelPoller()

    raise ValueError(f"Chưa đăng ký poller cho step sự kiện: {step}")
