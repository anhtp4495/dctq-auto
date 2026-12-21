"""Runner điều phối sự kiện Tặng quà hằng ngày."""

import time

from dctq_auto.tasks.common.battle.battle_utils import click_match


_POLL_TIMEOUT_SECONDS = 180


class DailyGiftRunner:
    def __init__(self, poller):
        self.poller = poller

    def run(self, context) -> bool:
        """Quét nhận quà liên tục, chỉ thoát sự kiện khi hết timeout."""
        account = context["account"]
        device = context["device"]
        log = context["log"]
        context["state"] = "entry"
        deadline = None

        log(f"[{account.display_name}] [Tặng quà hằng ngày] Bắt đầu xử lý.")

        while True:
            if (
                context["state"] == "mien_phi"
                and deadline is not None
                and time.monotonic() >= deadline
            ):
                context["state"] = "exiting"
                log(
                    f"[{account.display_name}] [Tặng quà hằng ngày] "
                    "Đã hết thời gian polling; chuyển sang thoát sự kiện."
                )

            observation = self.poller.poll(context)
            if observation is None:
                return False

            state = context["state"]

            if state == "entry":
                if observation.get("tang_qua_hang_ngay") is None and observation.get("main_hoat_dong") is not None:
                    context["state"] = "exiting"
                    continue

                if observation.get("tang_qua_hang_ngay") is None:
                    continue

                context["state"] = "mien_phi"
                deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS
                log(
                    f"[{account.display_name}] [Tặng quà hằng ngày] "
                    "Đã vào sự kiện; bắt đầu quét nhận quà."
                )
                continue

            if state == "mien_phi":
                for key in ("an_cho_trong_de_thoat", "tang_qua_hang_ngay"):
                    found = observation.get(key)
                    if found is None:
                        continue

                    x, y = click_match(device, found)
                    log(
                        f"[{account.display_name}] [Tặng quà hằng ngày] "
                        f"Click {key} tại ({x}, {y})."
                    )
                context["state"] = "exiting"
                continue

            if state == "exiting":
                if observation.get("main_hoat_dong") is not None:
                    self.poller.finish(context, "success", "Hoàn thành")
                    log(
                        f"[{account.display_name}] [Tặng quà hằng ngày] "
                        "Đã xác nhận thoát về màn hình Hoạt động."
                    )
                    return True

                found = observation.get("thoat") or observation.get("an_cho_trong_de_thoat")
                if found is not None:
                    x, y = click_match(device, found)
                    log(
                        f"[{account.display_name}] [Tặng quà hằng ngày] "
                        f"Click Thoát tại ({x}, {y})."
                    )
                continue

            raise ValueError(
                f"State Tặng quà hằng ngày không hợp lệ: {state}"
            )
