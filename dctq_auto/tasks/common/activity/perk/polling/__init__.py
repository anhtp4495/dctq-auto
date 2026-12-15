"""Các poller nhận diện trạng thái trong nhóm Hoạt động - Phúc lợi."""

from datetime import datetime, time

from dctq_auto.config.constants import _STEP_DIEM_DANH, _STEP_QUOC_VAN
from dctq_auto.tasks.common.activity.perk.polling.collect_tribute_poller import (
    CollectTributePoller,
)
from dctq_auto.tasks.common.activity.perk.polling.daily_check_in_poller import (
    DailyCheckInPoller,
)
from dctq_auto.tasks.common.activity.perk.polling.national_fortune_gift_poller import (
    NationalFortuneGiftPoller,
)


_POLLERS_BY_STEP = {
    _STEP_DIEM_DANH: DailyCheckInPoller,
    _STEP_QUOC_VAN: NationalFortuneGiftPoller,
}
_COLLECT_TRIBUTE_WINDOWS = (
    (time(12, 0), time(14, 0)),
    (time(18, 0), time(20, 0)),
    (time(21, 0), time(23, 0)),
)


def create_pollers(step: str, context):
    """Tạo các poller phù hợp với step và khung giờ hiện tại."""
    pollers = []
    poller_class = _POLLERS_BY_STEP.get(step)
    if poller_class is not None:
        pollers.append(poller_class())

    current_time = datetime.now().time()
    is_collect_tribute_time = any(
        start <= current_time < end
        for start, end in _COLLECT_TRIBUTE_WINDOWS
    )
    if len(pollers) > 0 and is_collect_tribute_time:
        pollers.append(CollectTributePoller())

    return pollers
