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

            current_state = context["state"]

            if current_state == "entry":
                context["state"] = "battle"
            elif current_state == "battle":
                context["state"] = "reward"
            elif current_state == "reward":
                context["state"] = "exiting"
            elif current_state == "exiting":
                self.poller.finish(context, "success", "Đã hoàn thành")
                return True
            else:
                raise ValueError(
                    f"State Anh hùng liệt truyện không hợp lệ: {current_state}"
                )

            poller_logger.log_format(
                logging.INFO,
                serial,
                account.display_name,
                context["label"],
                f"Chuyển state: {current_state} -> {context['state']}",
            )
