"""State machine Quốc Vận; poller chỉ trả observation theo state."""

import time

from dctq_auto.config.button_positions import ButtonPositions
from dctq_auto.config.constants import (
    _TEMPLATE_CHUA_CHON_LE_BAO_QUOC_VAN,
    _TEMPLATE_CHUA_CHON_PHUC_LOI,
    _TEMPLATE_DA_NHAN_LE_BAO_MIEN_PHI,
    _TEMPLATE_DANG_CHON_LE_BAO_QUOC_VAN,
    _TEMPLATE_DANG_CHON_PHUC_LOI,
    _TEMPLATE_MAIN_HOAT_DONG,
    _TEMPLATE_NHAN_LE_BAO_MIEN_PHI,
    _TEMPLATE_TAT_THONG_BAO_NHAN_LE_BAO_MIEN_PHI1,
    _TEMPLATE_TAT_THONG_BAO_NHAN_LE_BAO_MIEN_PHI2,
)
from dctq_auto.tasks.common.battle.battle_utils import click_match, swipe, tap


_ENTRY_TEMPLATE_PRIORITY = (
    _TEMPLATE_DANG_CHON_LE_BAO_QUOC_VAN,
    _TEMPLATE_CHUA_CHON_LE_BAO_QUOC_VAN,
    _TEMPLATE_DANG_CHON_PHUC_LOI,
    _TEMPLATE_CHUA_CHON_PHUC_LOI,
    _TEMPLATE_MAIN_HOAT_DONG,
)
_GIFT_TEMPLATE_PRIORITY = (
    _TEMPLATE_NHAN_LE_BAO_MIEN_PHI,
    _TEMPLATE_DA_NHAN_LE_BAO_MIEN_PHI,
    _TEMPLATE_TAT_THONG_BAO_NHAN_LE_BAO_MIEN_PHI1,
    _TEMPLATE_TAT_THONG_BAO_NHAN_LE_BAO_MIEN_PHI2,
    _TEMPLATE_DANG_CHON_LE_BAO_QUOC_VAN,
)


class NationalFortuneGiftRunner:
    """Điều khiển state entry -> collect -> completed."""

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

        while state != "completed":
            observation = self.poller.poll(context)
            if observation is None:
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
                if selected_template == _TEMPLATE_DANG_CHON_LE_BAO_QUOC_VAN:
                    state = "collect"
                    context["state"] = state
                    continue

                if selected_template == _TEMPLATE_DANG_CHON_PHUC_LOI:
                    if entry_swipes >= 2:
                        log(
                            f"[{account.display_name}] Không tìm thấy mục Quốc Vận "
                            "sau 2 lần vuốt."
                        )
                        return False
                    try:
                        start = positions.get(
                            "hoat_dong", "hoat_dong_phuc_loi_item1"
                        )
                        end = positions.get(
                            "hoat_dong", "hoat_dong_phuc_loi_item2"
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
                            f"[{account.display_name}] Chưa thấy Quốc Vận; "
                            f"vuốt danh sách lần {entry_swipes}/2."
                        )
                    except Exception as exc:
                        log(
                            f"[{account.display_name}] Không vuốt được danh sách "
                            f"Quốc Vận: {exc}"
                        )
                        return False
                    time.sleep(0.7)
                    continue

                click_templates = {
                    _TEMPLATE_CHUA_CHON_LE_BAO_QUOC_VAN,
                    _TEMPLATE_CHUA_CHON_PHUC_LOI,
                    _TEMPLATE_MAIN_HOAT_DONG,
                }
                if selected_template in click_templates:
                    if entry_clicks >= 3:
                        log(
                            f"[{account.display_name}] Đã thử mở mục Quốc Vận "
                            "3 lần nhưng chưa vào được."
                        )
                        return False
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
                    entry_clicks += 1
                    time.sleep(0.7)
                    continue

                unmatched_polls += 1
                if unmatched_polls >= 6:
                    log(
                        f"[{account.display_name}] Không nhận diện được lối vào "
                        "Quốc Vận sau 6 lần polling."
                    )
                    return False
                time.sleep(0.3)
                continue

            if state == "collect":
                matches = observation["gift_matches"]
                selected_template = next(
                    (
                        name for name in _GIFT_TEMPLATE_PRIORITY
                        if matches.get(name) is not None
                    ),
                    None,
                )
                if selected_template == _TEMPLATE_DA_NHAN_LE_BAO_MIEN_PHI:
                    state = "completed"
                    context["state"] = state
                    continue

                if selected_template == _TEMPLATE_DANG_CHON_LE_BAO_QUOC_VAN:
                    try:
                        x, y = positions.get(
                            "hoat_dong", "nhan_le_bao_mien_phi"
                        )
                        tap(device, (x, y), account=account, log=log)
                        log(
                            f"[{account.display_name}] Nhận lễ bao miễn phí "
                            f"tại ({x}, {y})."
                        )
                        time.sleep(0.7)
                        state = "completed"
                        context["state"] = state
                        continue
                    except Exception as exc:
                        log(f"[{account.display_name}] Không nhận được lễ bao: {exc}")
                        return False

                if selected_template in {
                    _TEMPLATE_NHAN_LE_BAO_MIEN_PHI,
                    _TEMPLATE_TAT_THONG_BAO_NHAN_LE_BAO_MIEN_PHI1,
                    _TEMPLATE_TAT_THONG_BAO_NHAN_LE_BAO_MIEN_PHI2,
                }:
                    match = matches[selected_template]
                    try:
                        x, y = click_match(device, match)
                        action = (
                            "Nhấn nhận lễ bao"
                            if selected_template == _TEMPLATE_NHAN_LE_BAO_MIEN_PHI
                            else "Đóng thông báo lễ bao"
                        )
                        log(
                            f"[{account.display_name}] {action} "
                            f"tại ({x}, {y})."
                        )
                    except Exception as exc:
                        log(f"[{account.display_name}] Không thao tác được lễ bao: {exc}")
                        return False
                    time.sleep(0.7)
                    continue

                unmatched_polls += 1
                if unmatched_polls >= 12:
                    log(
                        f"[{account.display_name}] Không nhận diện được trạng thái "
                        "lễ bao Quốc Vận sau 12 lần polling."
                    )
                    return False
                time.sleep(0.3)
                continue

            raise ValueError(f"State Quốc Vận không hợp lệ: {state}")

        self.poller.finish(context, "success", "Đã hoàn thành")
        log(f"[{account.display_name}] Đã nhận lễ bao Quốc Vận.")
        return True
