"""Runner Cầu vận."""

from .runner_utils import _run_blessing_poller


class BlessingRunner:
    def __init__(self, poller):
        self.poller = poller

    def run(self, context):
        return _run_blessing_poller(self.poller, context)
