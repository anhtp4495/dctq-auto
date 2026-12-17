"""Runner đóng góp Lương thảo."""

from .runner_utils import _run_rations_poller


class RationsRunner:
    def __init__(self, poller):
        self.poller = poller

    def run(self, context):
        return _run_rations_poller(self.poller, context)
