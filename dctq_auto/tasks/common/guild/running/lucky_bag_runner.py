"""Runner nhận Túi phúc."""

from .runner_utils import _run_lucky_bag_poller


class LuckyBagRunner:
    def __init__(self, poller):
        self.poller = poller

    def run(self, context):
        return _run_lucky_bag_poller(self.poller, context)
