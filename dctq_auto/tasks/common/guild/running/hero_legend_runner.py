"""Runner khung cho tác vụ Anh hùng liệt truyện Quân đoàn."""

import logging


class HeroLegendRunner:
    """Chạy tuần tự các state khi chưa có template nhận diện."""

    def __init__(self, poller):
        self.poller = poller

    def run(self, context) -> bool:
        account = context["account"]
        log = context["log"]
        worker = context["worker"]
        device = context["device"]
        serial = (
            getattr(device, "_serial", None)
            or getattr(worker, "_serial", None)
            or "unknown-device"
        )
        poller_logger = logging.getLogger("dctq_auto.guild")

        state_transitions = {
            "entry": "battle",
            "battle": "reward",
            "reward": "exiting",
            "exiting": None,
        }
        context["state"] = "entry"

        while True:
            if not worker._wait_if_paused():
                log(
                    f"[{account.display_name}] [Quân đoàn] "
                    "Anh hùng liệt truyện đã dừng theo yêu cầu."
                )
                return False

            observation = self.poller.poll(context)
            if observation is None:
                return False

            state = context["state"]
            next_state = state_transitions.get(state)
            if state not in state_transitions:
                raise ValueError(
                    f"State Anh hùng liệt truyện không hợp lệ: {state}"
                )

            if next_state is None:
                self.poller.finish(context, "success", "Đã hoàn thành")
                return True

            context["state"] = next_state
            poller_logger.log_format(
                logging.INFO,
                serial,
                account.display_name,
                context["label"],
                f"Chuyển state: {state} -> {next_state}",
            )
