"""Factory tạo poller cho các sự kiện trong màn hình Hoạt động."""

from dctq_auto.config.constants import (
    _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG,
    _STEP_NGAY_LE_NOI_DUONG_ONG_NUOC,
)
from dctq_auto.tasks.common.activity.event.polling.lights_out_poller import (
    LightsOutPoller,
)
from dctq_auto.tasks.common.activity.event.polling.pipe_puzzle_poller import (
    PipePuzzlePoller,
)


_POLLERS_BY_STEP = {
    _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG: LightsOutPoller,
    _STEP_NGAY_LE_NOI_DUONG_ONG_NUOC: PipePuzzlePoller,
}


def create_poller(step: str, context):
    """Tạo poller tương ứng với step sự kiện được chọn."""
    poller_class = _POLLERS_BY_STEP.get(step)
    return poller_class() if poller_class is not None else None
