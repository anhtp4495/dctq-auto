"""Runner điều khiển các tác vụ Quân đoàn dựa trên observation từ Poller."""

from dctq_auto.tasks.common.guild.polling import (
    DailyCheckInPoller, LuckyBagPoller, RationsPoller,
    KnbPoller, BlessingPoller, BossRewardPoller,
)
from .runner_utils import (
    _run_rations_poller,
    _run_knb_poller,
    _run_remaining_poller,
)


class RationsRunner:
    def __init__(self, poller):
        self.poller = poller

    def run(self, context):
        return _run_rations_poller(self.poller, context)


class KnbRunner:
    def __init__(self, poller):
        self.poller = poller

    def run(self, context):
        return _run_knb_poller(self.poller, context)


class DailyCheckInRunner:
    def __init__(self, poller):
        self.poller = poller

    def run(self, context):
        return _run_remaining_poller(self.poller, context)


class LuckyBagRunner:
    def __init__(self, poller):
        self.poller = poller

    def run(self, context):
        return _run_remaining_poller(self.poller, context)


class BlessingRunner:
    def __init__(self, poller):
        self.poller = poller

    def run(self, context):
        return _run_remaining_poller(self.poller, context)


class BossRewardRunner:
    def __init__(self, poller):
        self.poller = poller

    def run(self, context):
        return _run_remaining_poller(self.poller, context)


_RUNNERS_BY_POLLER = {
    RationsPoller: RationsRunner,
    KnbPoller: KnbRunner,
    DailyCheckInPoller: DailyCheckInRunner,
    LuckyBagPoller: LuckyBagRunner,
    BlessingPoller: BlessingRunner,
    BossRewardPoller: BossRewardRunner,
}


def create_runner(poller):
    runner_type = _RUNNERS_BY_POLLER.get(type(poller))
    if runner_type is None:
        raise ValueError(f"Chưa có Runner cho {type(poller).__name__}")
    return runner_type(poller)
