"""Runner điều phối sự kiện Giáng sinh - Nhiệm vụ hằng ngày."""

import time

from dctq_auto.tasks.common.battle.battle_utils import click_match


_POLL_TIMEOUT_SECONDS = 180


class NoelDailyMissionRunner:
    def __init__(self, poller):
        self.poller = poller

    def _update_mission_progress(self, context, mission_key, matched) -> None:
        """Cập nhật trạng thái tiến trình theo kết quả nhận diện nhiệm vụ."""
        template_path = self.poller.mission_templates[mission_key]
        description = self.poller._templates[template_path].description
        status = "failed" if matched is not None else "success"
        message = "Chưa hoàn thành" if matched is not None else "Đã hoàn thành"

        worker = context["worker"]
        worker.UpdateOrCreateProcessProgress(
            name=description,
            status=status,
            current=1,
            total=1,
            message=message,
            parent_id=context.get("process_id"),
        )

        context["log"](
            f"[{context['account'].display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
            f"{description}: {status} - {message}."
        )

    def run(self, context) -> bool:
        """Vào sự kiện, nhận thưởng, kiểm tra 6 nhiệm vụ rồi thoát."""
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

                context["state"] = "checking_missions"
                log(
                    f"[{account.display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
                    "Bắt đầu kiểm tra tiến trình 6 nhiệm vụ."
                )
                continue

            if state == "checking_missions":
                nhan_thuong = observation.get("nhan_thuong")
                if nhan_thuong is not None:
                    x, y = click_match(device, nhan_thuong)
                    context["state"] = "nhan_thuong"
                    log(
                        f"[{account.display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
                        f"Phát hiện nhan_thuong khi kiểm tra nhiệm vụ; "
                        f"click tại ({x}, {y}), quay lại state nhan_thuong."
                    )
                    continue

                for mission_key in self.poller.mission_templates:
                    self._update_mission_progress(
                        context, mission_key, observation.get(mission_key)
                    )

                context["state"] = "exiting"
                log(
                    f"[{account.display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
                    "Đã kiểm tra đủ 6 nhiệm vụ; chuyển sang exiting."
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
