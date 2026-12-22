"""Các runner điều phối stage cho từng tác vụ Phúc lợi."""

from dctq_auto.tasks.common.activity.perk.running.giftcode_runner import (
    GiftcodeRunner,
)
from dctq_auto.tasks.common.activity.perk.running.daily_check_in_runner import (
    DailyCheckInRunner,
)
from dctq_auto.tasks.common.activity.perk.running.collect_tribute_runner import (
    CollectTributeRunner,
)
from dctq_auto.tasks.common.activity.perk.running.national_fortune_gift_runner import (
    NationalFortuneGiftRunner,
)

__all__ = [
    "GiftcodeRunner",
    "CollectTributeRunner",
    "DailyCheckInRunner",
    "GiftcodeRunner",
    "NationalFortuneGiftRunner",
]
