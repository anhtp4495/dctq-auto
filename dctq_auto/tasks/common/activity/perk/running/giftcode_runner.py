"""Runner khung cho tác vụ Giftcode trong Hoạt động - Phúc lợi."""

import logging
import time


_POLL_TIMEOUT_SECONDS = 60


class GiftcodeRunner:
    """Điều phối state, timeout và vòng đời polling cho Giftcode."""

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
        poller_logger = logging.getLogger("dctq_auto.poller")
        context["state"] = "entry"
        deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS

        while True:
            if context["state"] == "exiting":
                self.poller.finish(context, "success", "Đã hoàn thành")
                return True

            if time.monotonic() >= deadline:
                poller_logger.log_format(
                    logging.ERROR,
                    serial,
                    account.display_name,
                    context["label"],
                    f"Kết thúc: failed - quá thời gian polling {_POLL_TIMEOUT_SECONDS} giây",
                )
                context["state"] = "exiting"
                deadline = float("inf")
                continue

            if not worker._wait_if_paused():
                log(
                    f"[{account.display_name}] "
                    f"{context['label']} đã dừng theo yêu cầu."
                )
                return False

            observation = self.poller.poll(context)
            if observation is None:
                return False

            current_state = context["state"]

            if current_state == "entry":
                # TODO: Thay bằng logic xử lý state entry.
                context["state"] = "battle"
            elif current_state == "battle":
                # TODO: Thay bằng logic xử lý state battle.
                context["state"] = "reward"
            elif current_state == "reward":
                # TODO: Thay bằng logic xử lý state reward.
                context["state"] = "exiting"
            elif current_state == "exiting":
                self.poller.finish(context, "success", "Đã hoàn thành")
                return True
            else:
                raise ValueError(
                    f"State Giftcode không hợp lệ: {current_state}"
                )

            poller_logger.log_format(
                logging.INFO,
                serial,
                account.display_name,
                context["label"],
                f"Chuyển state: {current_state} -> {context['state']}",
            )
