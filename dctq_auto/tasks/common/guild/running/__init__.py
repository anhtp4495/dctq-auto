"""Các Runner tương ứng với từng Poller Quân đoàn."""

from dctq_auto.tasks.common.guild.polling import (
    DailyCheckInPoller,
    LuckyBagPoller,
    RationsPoller,
    KnbPoller,
    BlessingPoller,
    BossRewardPoller,
)
from .daily_check_in_runner import DailyCheckInRunner
from .lucky_bag_runner import LuckyBagRunner
from .rations_runner import RationsRunner
from .knb_runner import KnbRunner
from .blessing_runner import BlessingRunner
from .boss_reward_runner import BossRewardRunner


_RUNNERS_BY_POLLER = {
    DailyCheckInPoller: DailyCheckInRunner,
    LuckyBagPoller: LuckyBagRunner,
    RationsPoller: RationsRunner,
    KnbPoller: KnbRunner,
    BlessingPoller: BlessingRunner,
    BossRewardPoller: BossRewardRunner,
}


def create_runner(poller):
    runner_type = _RUNNERS_BY_POLLER.get(type(poller))
    if runner_type is None:
        raise ValueError(f"Chưa có Runner cho {type(poller).__name__}")
    return runner_type(poller)


__all__ = [
    "BlessingRunner",
    "BossRewardRunner",
    "DailyCheckInRunner",
    "KnbRunner",
    "LuckyBagRunner",
    "RationsRunner",
    "create_runner",
]
