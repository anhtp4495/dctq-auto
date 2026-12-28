"""Runner khung state machine cho shop Thần Binh."""

import time


_POLL_TIMEOUT_SECONDS = 30


class DivineWeaponShopRunner:
    """Chuyển state tuần tự tới exiting; chưa thao tác UI khi chưa có template."""

    def __init__(self, poller):
        self.poller = poller

    def run(self, context) -> bool:
        account = context["account"]
        worker = context["worker"]
        context["state"] = "entering"
        deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS
        state_transitions = {
            "entering": "classifying",
            "classifying": "exiting",
            "exiting": "done",
        }

        while context["state"] != "done":
            if time.monotonic() >= deadline:
                self.poller.finish(context, "failed", "Quá thời gian xử lý shop Thần Binh")
                context["log"](
                    f"[{account.display_name}] Quá thời gian xử lý [Cửa hàng Thần Binh]."
                )
                return False

            if not worker._wait_if_paused():
                self.poller.finish(context, "stopped", "Đã dừng")
                context["log"](
                    f"[{account.display_name}] Đã dừng khi xử lý [Cửa hàng Thần Binh]."
                )
                return False

            observation = self.poller.poll(context)
            if observation is None:
                return False

            context["state"] = state_transitions[context["state"]]

        self.poller.finish(context, "skipped", "Chưa có template và thao tác shop Thần Binh")
        context["log"](
            f"[{account.display_name}] Đã đi hết state của [Cửa hàng Thần Binh] "
            "tới exiting; chưa có template/thao tác nên chưa mua vật phẩm."
        )
        return False
