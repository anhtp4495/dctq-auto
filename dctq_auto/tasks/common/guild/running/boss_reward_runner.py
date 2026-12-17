"""Runner nhận thưởng Boss Quân đoàn."""

from .runner_utils import _run_remaining_poller


class BossRewardRunner:
    def __init__(self, poller):
        self.poller = poller

    def run(self, context):
        return _run_remaining_poller(self.poller, context)
