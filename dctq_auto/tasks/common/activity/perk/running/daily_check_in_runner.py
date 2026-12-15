"""State machine cho Điểm danh; poller chỉ trả observation theo state."""

import time

from dctq_auto.config.button_positions import ButtonPositions
from dctq_auto.config.constants import (
    _TEMPLATE_CHUA_CHON_DIEM_DANH,
    _TEMPLATE_CHUA_CHON_PHUC_LOI,
    _TEMPLATE_DANG_CHON_DIEM_DANH,
    _TEMPLATE_DANG_CHON_PHUC_LOI,
    _TEMPLATE_MAIN_HOAT_DONG,
)
from dctq_auto.tasks.common.battle.battle_utils import (
    click_match,
    swipe,
    tap,
)
from dctq_auto.utils.daily_check_in import build_day_regions, build_target_days


_ENTRY_TEMPLATE_PRIORITY = (
    _TEMPLATE_DANG_CHON_DIEM_DANH,
    _TEMPLATE_CHUA_CHON_DIEM_DANH,
    _TEMPLATE_DANG_CHON_PHUC_LOI,
    _TEMPLATE_CHUA_CHON_PHUC_LOI,
    _TEMPLATE_MAIN_HOAT_DONG,
)
_DAILY_CHECK_IN_TIMEOUT_SECONDS = 60

class DailyCheckInRunner:
    """Điều khiển state chuyển tiếp và thao tác theo observation."""

    def __init__(self, poller):
        self.poller = poller

    def run(self, context) -> bool:
        """Chạy entry -> build_target_days -> check_in -> milestones -> exiting."""
        worker = context["worker"]
        account = context["account"]
        device = context["device"]
        log = context["log"]
        positions = ButtonPositions()
        state = "entry"
        context["state"] = state
        started_at = time.monotonic()
        entry_misses = 0
        entry_swipes = 0
        processed_count = 0

        while True:
            if state != "exiting" and time.monotonic() - started_at >= _DAILY_CHECK_IN_TIMEOUT_SECONDS:
                log(
                    f"[{account.display_name}] Điểm danh hết thời gian chờ "
                    f"{_DAILY_CHECK_IN_TIMEOUT_SECONDS} giây; chuyển sang thoát."
                )
                state = "exiting"
                context["state"] = "exiting"

            if state == "claim_milestones":
                for count, button_name in enumerate((
                    "qua_diem_danh_10_ngay",
                    "qua_diem_danh_20_ngay",
                    "qua_diem_danh_30_ngay",
                ), start=1):
                    if not worker._wait_if_paused():
                        return False
                    try:
                        x, y = positions.get("hoat_dong", button_name)
                        tap(device, (x, y), account=account, log=log)
                        log(
                            f"[{account.display_name}] Nhận mốc quà Điểm danh "
                            f"{count * 10} ngày tại ({x}, {y})."
                        )
                        time.sleep(0.7)
                    except Exception as exc:
                        log(
                            f"[{account.display_name}] Không click được "
                            f"{button_name}: {exc}"
                        )
                        return False
                state = "exiting"
                context["state"] = state
                continue

            observation = self.poller.poll(context)

            if observation is None:
                if state == "exiting":
                    self.poller.finish(context, "success", "Đã hoàn thành")
                    log(f"[{account.display_name}] Điểm danh hoàn tất.")
                    return True
                return False

            if state == "entry":
                matches = observation["entry_matches"]
                selected_template = next(
                    (
                        template_name
                        for template_name in _ENTRY_TEMPLATE_PRIORITY
                        if matches.get(template_name) is not None
                    ),
                    None,
                )
                if selected_template == _TEMPLATE_DANG_CHON_DIEM_DANH:
                    state = "build_target_days"
                    context["state"] = state
                    continue

                if selected_template == _TEMPLATE_DANG_CHON_PHUC_LOI:
                    if entry_swipes >= 2:
                        log(
                            f"[{account.display_name}] Không tìm thấy mục Điểm danh "
                            "sau 2 lần vuốt."
                        )
                        return False
                    try:
                        start = positions.get(
                            "hoat_dong", "hoat_dong_phuc_loi_item2"
                        )
                        end = positions.get(
                            "hoat_dong", "hoat_dong_phuc_loi_item1"
                        )
                        swipe(
                            device,
                            start,
                            end,
                            account=account,
                            log=log,
                            duration_ms=400,
                        )
                        entry_swipes += 1
                        log(
                            f"[{account.display_name}] Chưa thấy Điểm danh; "
                            f"vuốt danh sách lần {entry_swipes}/2."
                        )
                    except Exception as exc:
                        log(
                            f"[{account.display_name}] Không vuốt được danh sách "
                            f"Điểm danh: {exc}"
                        )
                        return False
                    time.sleep(0.7)
                    continue

                click_templates = {
                    _TEMPLATE_CHUA_CHON_DIEM_DANH,
                    _TEMPLATE_CHUA_CHON_PHUC_LOI,
                    _TEMPLATE_MAIN_HOAT_DONG,
                }
                if selected_template in click_templates:
                    try:
                        x, y = click_match(
                            device, matches[selected_template]
                        )
                        log(
                            f"[{account.display_name}] Click mở template "
                            f"{selected_template} tại ({x}, {y})."
                        )
                    except Exception as exc:
                        log(
                            f"[{account.display_name}] Không click được "
                            f"{selected_template}: {exc}"
                        )
                        return False
                    time.sleep(0.7)
                    continue

                entry_misses += 1
                if entry_misses >= 6:
                    log(
                        f"[{account.display_name}] Không nhận diện được lối vào "
                        "Điểm danh sau 6 lần polling."
                    )
                    return False
                time.sleep(0.3)
                continue

            if state == "build_target_days":
                if observation["daily_check_in_match"] is None:
                    log(
                        f"[{account.display_name}] Không còn ở màn hình "
                        "Điểm danh khi tạo vùng ngày."
                    )
                    state = "exiting"
                    context["state"] = state
                    continue
                try:
                    height, width = observation["screen"].shape[:2]
                    day_regions = build_day_regions(width, height)
                    context["target_days"] = build_target_days(
                        observation["screen"], day_regions, account, log
                    )
                except Exception as exc:
                    log(
                        f"[{account.display_name}] Không tạo được vùng ngày "
                        f"Điểm danh: {exc}"
                    )
                    return False
                state = "check_in"
                context["state"] = state
                continue

            if state == "check_in":
                if observation.get("completed"):
                    state = "claim_milestones"
                    context["state"] = state
                    log(
                        f"[{account.display_name}] Hoàn tất xử lý "
                        f"{processed_count} ô điểm danh."
                    )
                    continue

                confirmation_match = observation.get("confirmation_match")
                if confirmation_match is not None:
                    try:
                        x, y = click_match(device, confirmation_match)
                        log(
                            f"[{account.display_name}] Xác nhận điểm danh bù "
                            f"tại ({x}, {y})."
                        )
                    except Exception as exc:
                        log(
                            f"[{account.display_name}] Không xác nhận được "
                            f"điểm danh bù: {exc}"
                        )
                        return False
                    time.sleep(0.7)
                    continue

                target_days = context["target_days"]
                if observation.get("already_match") is not None:
                    day = target_days.pop(0)["day"]
                    log(
                        f"[{account.display_name}] Ngày {day} đã điểm danh; "
                        "loại khỏi danh sách cần xử lý."
                    )
                    continue

                if "day" not in observation:
                    log(
                        f"[{account.display_name}] Poller không trả observation "
                        "ô Điểm danh hợp lệ."
                    )
                    return False

                day = observation["day"]
                top, left, right, bottom = observation["search_rect"]
                x = (left + right) // 2
                y = (top + bottom) // 2
                try:
                    tap(device, (x, y), account=account, log=log)
                    log(
                        f"[{account.display_name}] Điểm danh ngày {day} "
                        f"tại ({x}, {y})."
                    )
                except Exception as exc:
                    log(
                        f"[{account.display_name}] Không click được ô ngày "
                        f"{day}: {exc}"
                    )
                    return False
                processed_count += 1
                target_days[0]["attempts"] += 1
                if target_days[0]["attempts"] >= 2:
                    log(
                        f"[{account.display_name}] Ngày {day} đã được thử "
                        "2 lần nhưng chưa xác nhận; dừng xử lý các ngày còn lại."
                    )
                    target_days.clear()
                time.sleep(0.8)
                continue

            raise ValueError(f"State Điểm danh không hợp lệ: {state}")

