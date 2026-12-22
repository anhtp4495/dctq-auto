"""Các poller nhận diện trạng thái trong nhóm Hoạt động - Phúc lợi."""

from dctq_auto.config.constants import (
    _STEP_DIEM_DANH,
    _STEP_HOAT_DONG_PHUC_LOI_GIFFCODE,
    _STEP_QUOC_VAN,
    _STEP_TRUNG_THU_THUE,
)
from dctq_auto.tasks.common.activity.perk.polling.giftcode_poller import (
    GiftcodePoller,
)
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
    _STEP_TRUNG_THU_THUE: CollectTributePoller,
    _STEP_HOAT_DONG_PHUC_LOI_GIFFCODE: GiftcodePoller,
}


def create_pollers(step: str, context):
    """Tạo poller tương ứng với step đã được Clone flow chọn."""
    poller_class = _POLLERS_BY_STEP.get(step)
    return [poller_class()] if poller_class is not None else []
