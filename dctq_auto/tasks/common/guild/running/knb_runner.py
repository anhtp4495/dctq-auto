"""Runner đóng góp KNB."""

from .runner_utils import _run_knb_poller


class KnbRunner:
    def __init__(self, poller):
        self.poller = poller

    def run(self, context):
        return _run_knb_poller(self.poller, context)
