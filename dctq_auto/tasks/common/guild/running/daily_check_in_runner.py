"""Runner báo danh Quân đoàn."""

from .runner_utils import _run_daily_check_in_poller


class DailyCheckInRunner:
    def __init__(self, poller):
        self.poller = poller

    def run(self, context):
        return _run_daily_check_in_poller(self.poller, context)
