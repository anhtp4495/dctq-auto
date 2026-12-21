"""Runner điều phối sự kiện Giáng sinh - Nhiệm vụ hằng ngày."""

import time

from dctq_auto.tasks.common.battle.battle_utils import click_match


_POLL_TIMEOUT_SECONDS = 180


class NoelDailyMissionRunner:
    def __init__(self, poller):
        self.poller = poller

    def run(self, context) -> bool:
        """Vào sự kiện, nhận hết quà miễn phí rồi thoát và xác nhận đóng màn hình."""
        account = context["account"]
        device = context["device"]
        log = context["log"]
        deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS

        log(
            f"[{account.display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
            "Bắt đầu xử lý."
        )

        while time.monotonic() < deadline:
            observation = self.poller.poll(context)
            if observation is None:
                log(
                    f"[{account.display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
                    "Không lấy được trạng thái màn hình."
                )
                return False

            if self.poller.state == "waiting_entry":
                if observation.get("man_hinh_chinh") is not None:
                    self.poller.state = "waiting_main"
                    continue

                found = observation.get("loi_vao")
                if found is not None:
                    x, y = click_match(device, found)
                    log(
                        f"[{account.display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
                        f"Click Lối vào tại ({x}, {y})."
                    )
                continue

            if self.poller.state == "waiting_main":
                if observation.get("man_hinh_chinh") is None:
                    continue

                mien_phi = observation.get("mien_phi")
                if mien_phi is not None:
                    x, y = click_match(device, mien_phi)
                    self.poller.record_action("mien_phi", context)
                    log(
                        f"[{account.display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
                        f"Click Miễn phí tại ({x}, {y})."
                    )
                    continue

                thoat = observation.get("thoat")
                if thoat is not None:
                    x, y = click_match(device, thoat)
                    log(
                        f"[{account.display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
                        f"Click Thoát tại ({x}, {y}); chờ đóng màn hình sự kiện."
                    )
                    self.poller.state = "waiting_exit_disappear"
                continue

            if self.poller.state == "waiting_exit_disappear":
                thoat = observation.get("thoat")
                if thoat is not None:
                    x, y = click_match(device, thoat)
                    log(
                        f"[{account.display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
                        f"Click Thoát tại ({x}, {y}); chờ đóng màn hình sự kiện."
                    )
                    continue

                if observation.get("man_hinh_chinh") is not None:
                    continue

                self.poller.finish(context, "success", "Hoàn thành")
                log(
                    f"[{account.display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
                    "Đã xác nhận thoát màn hình sự kiện. Task thành công."
                )
                return True

            raise ValueError(
                f"State Giáng sinh - Nhiệm vụ hằng ngày không hợp lệ: "
                f"{self.poller.state}"
            )

        self.poller.finish(context, "failed", "Quá thời gian polling")
        log(
            f"[{account.display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
            "Quá thời gian polling tối đa 3 phút; task thất bại."
        )
        return False
