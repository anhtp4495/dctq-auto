"""Điều khiển mở và thu Trưng thu thuế theo observation của Poller."""

import time

from dctq_auto.config.button_positions import ButtonPositions
from dctq_auto.config.constants import (
    _TEMPLATE_CHUA_CHON_PHUC_LOI,
    _TEMPLATE_CHUA_CHON_TRUNG_THU_THUE,
    _TEMPLATE_DA_TRUNG_THU_THUE,
    _TEMPLATE_DANG_CHON_PHUC_LOI,
    _TEMPLATE_DANG_CHON_TRUNG_THU_THUE,
    _TEMPLATE_MAIN_HOAT_DONG,
    _TEMPLATE_TRUNG_THU_THUE,
    _TEMPLATE_TRUNG_THU_THUE_AN_CHO_TRONG_DE_THOAT,
)
from dctq_auto.tasks.common.battle.battle_utils import click_match, swipe


_ENTRY_TEMPLATE_PRIORITY = (
    _TEMPLATE_DANG_CHON_TRUNG_THU_THUE,
    _TEMPLATE_CHUA_CHON_TRUNG_THU_THUE,
    _TEMPLATE_DANG_CHON_PHUC_LOI,
    _TEMPLATE_CHUA_CHON_PHUC_LOI,
    _TEMPLATE_MAIN_HOAT_DONG,
)


class CollectTributeRunner:
    """Chạy entry -> collect -> exiting cho Trưng thu thuế."""

    def __init__(self, poller):
        self.poller = poller

    def run(self, context) -> bool:
        worker = context["worker"]
        account = context["account"]
        device = context["device"]
        log = context["log"]
        positions = ButtonPositions()
        state = "entry"
        context["state"] = state
        entry_swipes = 0
        entry_clicks = 0
        unmatched_polls = 0

        while True:
            observation = self.poller.poll(context)
            if observation is None:
                if state == "exiting":
                    self.poller.finish(context, "success", "Đã trưng thu")
                    log(f"[{account.display_name}] Trưng thu thuế hoàn tất.")
                    return True
                return False

            if state == "entry":
                matches = observation["entry_matches"]
                selected_template = next(
                    (
                        name for name in _ENTRY_TEMPLATE_PRIORITY
                        if matches.get(name) is not None
                    ),
                    None,
                )
                if selected_template == _TEMPLATE_DANG_CHON_TRUNG_THU_THUE:
                    state = "collect"
                    context["state"] = state
                    unmatched_polls = 0
                    continue

                if selected_template == _TEMPLATE_DANG_CHON_PHUC_LOI:
                    if entry_swipes >= 2:
                        log(
                            f"[{account.display_name}] Không tìm thấy mục "
                            "Trưng thu thuế sau 2 lần vuốt."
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
                        time.sleep(0.7)
                        continue
                    except Exception as exc:
                        log(
                            f"[{account.display_name}] Không vuốt được danh sách "
                            f"Trưng thu thuế: {exc}"
                        )
                        return False

                if selected_template in {
                    _TEMPLATE_CHUA_CHON_TRUNG_THU_THUE,
                    _TEMPLATE_CHUA_CHON_PHUC_LOI,
                    _TEMPLATE_MAIN_HOAT_DONG,
                }:
                    if entry_clicks >= 6:
                        log(
                            f"[{account.display_name}] Đã thử mở mục "
                            "Trưng thu thuế 6 lần nhưng chưa vào được."
                        )
                        return False
                    try:
                        x, y = click_match(device, matches[selected_template])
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
                    entry_clicks += 1
                    time.sleep(0.7)
                    continue

                unmatched_polls += 1
                if unmatched_polls >= 6:
                    log(
                        f"[{account.display_name}] Không nhận diện được lối vào "
                        "Trưng thu thuế sau 6 lần polling."
                    )
                    return False
                time.sleep(0.3)
                continue

            if state == "collect":
                matches = observation["collect_matches"]

                dismiss_match = matches.get(
                    _TEMPLATE_TRUNG_THU_THUE_AN_CHO_TRONG_DE_THOAT
                )
                if dismiss_match is not None:
                    try:
                        x, y = click_match(device, dismiss_match)
                        log(
                            f"[{account.display_name}] Click chỗ trống để thoát "
                            f"Trưng thu thuế tại ({x}, {y})."
                        )
                    except Exception as exc:
                        log(
                            f"[{account.display_name}] Không click được chỗ trống "
                            f"Trưng thu thuế: {exc}"
                        )
                        return False
                    time.sleep(0.7)
                    continue

                collect_match = matches.get(_TEMPLATE_TRUNG_THU_THUE)
                if collect_match is not None:
                    try:
                        x, y = click_match(device, collect_match)
                        log(
                            f"[{account.display_name}] Click Trưng thu thuế "
                            f"tại ({x}, {y})."
                        )
                    except Exception as exc:
                        log(
                            f"[{account.display_name}] Không click được "
                            f"Trưng thu thuế: {exc}"
                        )
                        return False
                    time.sleep(0.7)
                    continue
                    
                if matches.get(_TEMPLATE_DA_TRUNG_THU_THUE) is not None:
                    state = "exiting"
                    context["state"] = state
                    continue

                unmatched_polls += 1
                if unmatched_polls >= 12:
                    log(
                        f"[{account.display_name}] Không nhận diện được trạng thái "
                        "Trưng thu thuế sau 12 lần polling."
                    )
                    return False
                time.sleep(0.3)
                continue

            raise ValueError(f"State Trưng thu thuế không hợp lệ: {state}")
