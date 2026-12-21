"""Runner điều phối sự kiện Sa Bàn Diễn Võ."""

import time

from dctq_auto.tasks.common.battle.battle_utils import click_match


_POLL_TIMEOUT_SECONDS = 180


class MilitaryTerrainModelRunner:
    def __init__(self, poller):
        self.poller = poller

    def run(self, context) -> bool:
        """Chạy Sa Bàn Diễn Võ và xác nhận thành công khi về màn hình chính."""
        account = context["account"]
        device = context["device"]
        log = context["log"]
        deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS

        log(f"[{account.display_name}] [Sa bàn diễn võ] Bắt đầu xử lý.")

        while time.monotonic() < deadline:
            observation = self.poller.poll(context)
            if observation is None:
                log(
                    f"[{account.display_name}] [Sa bàn diễn võ] "
                    "Không lấy được trạng thái màn hình."
                )
                return False

            if self.poller.state == "waiting_main_entry":
                if observation.get("man_hinh_chinh") is not None:
                    self.poller.state = "waiting_main"
                    continue

                if observation.get("loi_vao") is not None:
                    self.poller.state = "waiting_entry"
                    continue

                found = observation.get("main_sa_ban_dien_vo")
                if found is None:
                    continue
                x, y = click_match(device, found)
                log(
                    f"[{account.display_name}] [Sa bàn diễn võ] "
                    f"Click lối vào tại ({x}, {y})."
                )
                self.poller.state = "waiting_entry"
                continue

            if self.poller.state == "waiting_entry":
                if observation.get("man_hinh_chinh") is not None:
                    self.poller.state = "waiting_main"
                    continue

                found = observation.get("loi_vao")
                if found is not None:
                    x, y = click_match(device, found)
                    log(
                        f"[{account.display_name}] [Sa bàn diễn võ] "
                        f"Click Lối vào tại ({x}, {y})."
                    )
                continue

            if self.poller.state == "waiting_main":
                if observation.get("man_hinh_chinh") is None:
                    continue

                tro_ve = observation.get("tro_ve")
                if tro_ve is not None:
                    x, y = click_match(device, tro_ve)
                    log(
                        f"[{account.display_name}] [Sa bàn diễn võ] "
                        f"Click Trở về tại ({x}, {y})."
                    )
                    self.poller.tro_ve_clicked = True
                    continue

                mien_phi = observation.get("mien_phi")
                if mien_phi is not None:
                    x, y = click_match(device, mien_phi)
                    log(
                        f"[{account.display_name}] [Sa bàn diễn võ] "
                        f"Click Miễn phí tại ({x}, {y})."
                    )
                    continue

                thoat = observation.get("thoat")
                if thoat is not None:
                    x, y = click_match(device, thoat)
                    log(
                        f"[{account.display_name}] [Sa bàn diễn võ] "
                        f"Click Thoát tại ({x}, {y}); "
                        "chờ xác nhận quay về màn hình chính."
                    )
                    self.poller.state = "waiting_exit_disappear"
                continue

            if self.poller.state == "waiting_exit_disappear":
                thoat = observation.get("thoat")
                if thoat is not None:
                    x, y = click_match(device, thoat)
                    log(
                        f"[{account.display_name}] [Sa bàn diễn võ] "
                        f"Click Thoát tại ({x}, {y}); "
                        "chờ xác nhận quay về màn hình chính."
                    )
                    continue
                self.poller.state = "waiting_hoi_thanh"
                continue

            if self.poller.state == "waiting_hoi_thanh":
                hoi_thanh = observation.get("hoi_thanh")
                if hoi_thanh is None:
                    continue
                x, y = click_match(device, hoi_thanh)
                log(
                    f"[{account.display_name}] [Sa bàn diễn võ] "
                    f"Click Hồi thành tại ({x}, {y}); "
                    "chờ xác nhận quay về màn hình chính."
                )
                self.poller.state = "waiting_return"
                continue

            if self.poller.state == "waiting_return":
                if observation.get("main_sa_ban_dien_vo") is None:
                    continue
                self.poller.finish(context, "success", "Hoàn thành")
                log(
                    f"[{account.display_name}] [Sa bàn diễn võ] "
                    "Đã xác nhận quay về màn hình chính. Task thành công."
                )
                return True

        self.poller.finish(context, "failed", "Quá thời gian polling")
        log(
            f"[{account.display_name}] [Sa bàn diễn võ] "
            "Quá thời gian polling tối đa 3 phút; task thất bại."
        )
        return False
