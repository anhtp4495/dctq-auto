"""Runner điều phối sự kiện Giáng sinh - Nhiệm vụ hằng ngày."""

import time

from dctq_auto.tasks.common.battle.battle_utils import click_match


_POLL_TIMEOUT_SECONDS = 180


class NoelDailyMissionRunner:
    def __init__(self, poller):
        self.poller = poller

    def run(self, context) -> bool:
        """Vào sự kiện, nhận thưởng rồi thoát về màn hình Hoạt động."""
        account = context["account"]
        device = context["device"]
        log = context["log"]
        context["state"] = "entry"
        deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS

        log(
            f"[{account.display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
            "Bắt đầu xử lý."
        )

        while True:
            if context["state"] != "exiting" and time.monotonic() >= deadline:
                context["state"] = "exiting"
                log(
                    f"[{account.display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
                    "Quá thời gian polling tối đa 3 phút; chuyển sang exiting."
                )

            observation = self.poller.poll(context)
            if observation is None:
                log(
                    f"[{account.display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
                    "Không lấy được trạng thái màn hình."
                )
                return False

            state = context["state"]

            if state == "entry":
                if observation.get("man_hinh_chinh") is not None:
                    context["state"] = "nhan_thuong"
                    continue

                for key in ("loi_vao", "loi_vao_nhiem_vu"):
                    found = observation.get(key)
                    if found is None:
                        continue

                    x, y = click_match(device, found)
                    log(
                        f"[{account.display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
                        f"Click {key} tại ({x}, {y})."
                    )
                    break
                continue

            if state == "nhan_thuong":
                nhan_thuong = observation.get("nhan_thuong")
                if nhan_thuong is not None:
                    x, y = click_match(device, nhan_thuong)
                    log(
                        f"[{account.display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
                        f"Click nhan_thuong tại ({x}, {y})."
                    )
                    continue

                an_cho_trong_de_thoat = observation.get("an_cho_trong_de_thoat")
                if an_cho_trong_de_thoat is not None:
                    x, y = click_match(device, an_cho_trong_de_thoat)
                    log(
                        f"[{account.display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
                        f"Click an_cho_trong_de_thoat tại ({x}, {y})."
                    )
                    continue

                if observation.get("chua_dat") is not None:
                    context["state"] = "exiting"
                    log(
                        f"[{account.display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
                        "Chỉ nhận diện chua_dat; chuyển sang exiting."
                    )
                    continue

                context["state"] = "exiting"
                log(
                    f"[{account.display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
                    "Không nhận diện được template nhận thưởng; chuyển sang exiting."
                )
                continue

            if state == "exiting":
                if observation.get("main_hoat_dong") is not None:
                    self.poller.finish(context, "success", "Hoàn thành")
                    log(
                        f"[{account.display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
                        "Đã xác nhận về màn hình Hoạt động. Task thành công."
                    )
                    return True

                for key in ("hoi_thanh", "thoat"):
                    found = observation.get(key)
                    if found is None:
                        continue

                    x, y = click_match(device, found)
                    log(
                        f"[{account.display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
                        f"Click {key} tại ({x}, {y})."
                    )
                    break
                continue

            raise ValueError(
                f"State Giáng sinh - Nhiệm vụ hằng ngày không hợp lệ: {state}"
            )
