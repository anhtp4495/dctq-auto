"""Runner điều hướng vào tab Tiệm thần bí."""

import time

from dctq_auto.tasks.common.battle.battle_utils import click_match


_POLL_TIMEOUT_SECONDS = 30


class MysticShopRunner:
    """State machine mở lần lượt tab Hệ thống và Tiệm thần bí."""

    def __init__(self, poller):
        self.poller = poller

    def run(self, context) -> bool:
        account = context["account"]
        worker = context["worker"]
        device = context["device"]
        log = context["log"]
        context["state"] = "system_tab"
        deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS

        while context["state"] != "done":
            if time.monotonic() >= deadline:
                self.poller.finish(context, "failed", "Quá thời gian mở Tiệm thần bí")
                log(f"[{account.display_name}] Quá thời gian mở [Tiệm thần bí].")
                return False

            if not worker._wait_if_paused():
                self.poller.finish(context, "stopped", "Đã dừng")
                log(f"[{account.display_name}] Đã dừng khi mở [Tiệm thần bí].")
                return False

            observation = self.poller.poll(context)
            if observation is None:
                return False

            found = observation.get("unselected_tab")
            if found is not None:
                x, y = click_match(device, found)
                tab_name = (
                    "Cửa hàng hệ thống"
                    if context["state"] == "system_tab"
                    else "Tiệm thần bí"
                )
                log(
                    f"[{account.display_name}] Click tab [{tab_name}] "
                    f"tại ({x}, {y})."
                )
                continue

            if context["state"] == "system_tab":
                context["state"] = "mystic_tab"
                continue

            context["state"] = "done"

        self.poller.finish(context, "skipped", "Chỉ điều hướng; chưa cấu hình mua vật phẩm")
        log(
            f"[{account.display_name}] Đã xác nhận tab [Tiệm thần bí]. "
            "Chưa thực hiện mua vật phẩm vì chưa có danh sách/quy tắc mua."
        )
        return False
