"""Runner nhận thưởng Dự đoán Tranh Bá Khu Vực."""

import logging
import time

from dctq_auto.config.constants import (
    _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_DU_DOAN,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_NHAN_THUONG,
)
from dctq_auto.tasks.common.battle.battle_utils import click_match, swipe


_POLL_TIMEOUT_SECONDS = 60


class RewardRegionalRankedBattlePredictionRunner:
    """Điều phối entry, nhận thưởng và thoát màn hình Dự đoán."""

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
        count = 0
        deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS

        while True:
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

            state = context["state"]

            if state == "entry":
                if observation.get("chien_tranh_tranh_ba_the_gioi") is not None:
                    found = observation["chien_tranh_tranh_ba_the_gioi"]
                    x, y = click_match(device, found)
                    log(
                        f"[{account.display_name}] [Tranh Bá Khu Vực] "
                        f"Click Tranh Bá Thế Giới tại ({x}, {y})."
                    )
                    continue

                if observation.get("loi_vao") is not None:
                    x, y = click_match(device, observation["loi_vao"])
                    log(
                        f"[{account.display_name}] [Tranh Bá Khu Vực] "
                        f"Click lối vào Dự đoán tại ({x}, {y})."
                    )
                    continue

                if observation.get("lich_su_tro_uy") is not None:
                    x, y = click_match(device, observation["lich_su_tro_uy"])
                    log(
                        f"[{account.display_name}] [Tranh Bá Khu Vực] "
                        f"Click Lịch sử Trợ Uy tại ({x}, {y})."
                    )
                    context["state"] = "reward"
                    poller_logger.log_format(
                        logging.INFO,
                        serial,
                        account.display_name,
                        context["label"],
                        "Chuyển state: entry -> reward",
                    )
                continue

            if state == "reward":
                found = observation.get("nhan_thuong")
                if found is not None:
                    x, y = click_match(device, found)
                    count = 0
                    log(
                        f"[{account.display_name}] [Tranh Bá Khu Vực] "
                        f"Click nhận thưởng tại ({x}, {y})."
                    )
                    continue

                if count > 0:
                    context["state"] = "exiting"
                    poller_logger.log_format(
                        logging.INFO,
                        serial,
                        account.display_name,
                        context["label"],
                        "Chuyển state: reward -> exiting",
                    )
                    continue

                template = self.poller._templates[
                    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_NHAN_THUONG
                ]
                search_rect = template.search_rect
                if search_rect is None:
                    raise ValueError(
                        "Template nhận thưởng chưa cấu hình search_rect."
                    )

                top, left, right, bottom = search_rect
                x = (left + right) // 2
                swipe(
                    device,
                    (x, bottom - 1),
                    (x, top),
                    account=account,
                    log=log,
                    duration_ms=500,
                )
                count += 1
                log(
                    f"[{account.display_name}] [Tranh Bá Khu Vực] "
                    f"Vuốt danh sách nhận thưởng từ dưới lên ({count})."
                )
                continue

            if state == "exiting":
                if _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_DU_DOAN in context.get("steps", ()):
                    self.poller.finish(context, "success", "Đã hoàn thành")
                    log(
                        f"[{account.display_name}] [Tranh Bá Khu Vực] "
                        "Giữ nguyên màn hình Dự đoán để step tiếp theo sử dụng."
                    )
                    return True

                if observation.get("main_hoat_dong") is not None:
                    self.poller.finish(context, "success", "Đã hoàn thành")
                    log(
                        f"[{account.display_name}] [Tranh Bá Khu Vực] "
                        "Đã xác nhận trở về màn hình Hoạt động."
                    )
                    return True

                for key in ("thoat", "thoat_tro_uy", "hoi_thanh"):
                    found = observation.get(key)
                    if found is None:
                        continue

                    x, y = click_match(device, found)
                    log(
                        f"[{account.display_name}] [Tranh Bá Khu Vực] "
                        f"Click {key} tại ({x}, {y})."
                    )
                    break
                continue

            raise ValueError(
                f"State Nhận thưởng Dự đoán Tranh Bá Khu Vực không hợp lệ: {state}"
            )
