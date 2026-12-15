"""Điều hướng độc lập đến màn hình Phúc lợi và các mục con."""

import time

import cv2
import numpy as np

from dctq_auto.config.button_positions import ButtonPositions
from dctq_auto.config.constants import (
    _TEMPLATE_CHUA_CHON_LE_BAO_QUOC_VAN,
    _TEMPLATE_CHUA_CHON_PHUC_LOI,
    _TEMPLATE_DANG_CHON_LE_BAO_QUOC_VAN,
    _TEMPLATE_DANG_CHON_PHUC_LOI,
)
from dctq_auto.tasks.common.battle.battle_utils import click_match
from dctq_auto.vision.template_matching import match_template
from dctq_auto.vision.template_report import report_template_match
from dctq_auto.vision.template_store import get_templates


def _capture_bgr(device, screenshot=None):
    image = screenshot if screenshot is not None else device.screenshot()
    return cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)


def _find_match(screen_bgr, template_names, templates, account, log, label):
    for template_name in template_names:
        template = templates.get(template_name)
        if template is None:
            log(
                f"[{account.display_name}] [{label}] Không tải được template "
                f"{template_name}; bỏ qua."
            )
            continue
        try:
            match = match_template(
                screen_bgr,
                template.image,
                threshold=template.threshold,
                method=template.method,
                search_rect=template.search_rect,
                grayscale=template.grayscale,
            )
        except (ValueError, cv2.error) as exc:
            log(
                f"[{account.display_name}] [{label}] Lỗi nhận diện "
                f"{template_name}: {exc}"
            )
            continue
        if match is None:
            continue
        report_template_match(
            log,
            context=f"[{account.display_name}] [{label}]",
            template=template,
            match=match,
        )
        return template_name, match
    return None, None


def open_perk(worker, account, device, log, screenshot=None) -> bool:
    """Mở mục Phúc lợi và xác nhận trạng thái đã chọn."""
    template_names = (_TEMPLATE_DANG_CHON_PHUC_LOI, _TEMPLATE_CHUA_CHON_PHUC_LOI)
    templates = get_templates(template_names)

    for attempt in range(1, 7):
        if not worker._wait_if_paused():
            log(f"[{account.display_name}] Mở Phúc lợi đã dừng theo yêu cầu.")
            return False
        try:
            screen = _capture_bgr(device, screenshot if attempt == 1 else None)
        except Exception as exc:
            log(f"[{account.display_name}] Không chụp được màn hình Phúc lợi: {exc}")
            return False

        matched_name, match = _find_match(
            screen, template_names, templates, account, log, "Phúc lợi"
        )
        if matched_name == _TEMPLATE_DANG_CHON_PHUC_LOI:
            log(f"[{account.display_name}] Đã ở màn hình Phúc lợi.")
            return True
        if matched_name == _TEMPLATE_CHUA_CHON_PHUC_LOI:
            try:
                if not worker._wait_if_paused():
                    return False
                x, y = click_match(device, match)
                log(f"[{account.display_name}] Mở Phúc lợi tại ({x}, {y}).")
            except Exception as exc:
                log(f"[{account.display_name}] Không mở được Phúc lợi: {exc}")
                return False
        elif attempt < 6:
            log(
                f"[{account.display_name}] Chưa nhận diện được màn hình Phúc lợi; "
                f"thử lại ({attempt + 1}/6)."
            )
        time.sleep(0.7)

    log(f"[{account.display_name}] Mở Phúc lợi thất bại sau 6 lần thử.")
    return False


def open_perk_item(
    worker,
    account,
    device,
    log,
    *,
    label,
    selected_template,
    unselected_template,
    swipe_start,
    swipe_end,
) -> bool:
    """Mở một mục con Phúc lợi; vuốt danh sách tối đa hai lần để tìm mục."""
    template_names = (selected_template, unselected_template)
    templates = get_templates(template_names)
    positions = ButtonPositions()
    swipe_count = 0

    for attempt in range(1, 7):
        if not worker._wait_if_paused():
            log(f"[{account.display_name}] Mở {label} đã dừng theo yêu cầu.")
            return False
        try:
            screen = _capture_bgr(device)
        except Exception as exc:
            log(f"[{account.display_name}] Không chụp được màn hình khi mở {label}: {exc}")
            return False

        matched_name, match = _find_match(
            screen, template_names, templates, account, log, label
        )
        if matched_name == selected_template:
            log(f"[{account.display_name}] Đã ở sẵn mục {label}.")
            return True
        if matched_name == unselected_template:
            try:
                if not worker._wait_if_paused():
                    return False
                x, y = click_match(device, match)
                log(f"[{account.display_name}] Mở mục {label} tại ({x}, {y}).")
            except Exception as exc:
                log(f"[{account.display_name}] Không mở được mục {label}: {exc}")
                return False
            time.sleep(0.7)
            continue

        if swipe_count < 2 and attempt < 6:
            try:
                x1, y1 = positions.get("hoat_dong", swipe_start)
                x2, y2 = positions.get("hoat_dong", swipe_end)
                device.shell(f"input swipe {x1} {y1} {x2} {y2} 400")
                swipe_count += 1
                log(
                    f"[{account.display_name}] Chưa thấy {label}; vuốt danh sách "
                    f"lần {swipe_count}/2: ({x1}, {y1}) -> ({x2}, {y2})."
                )
            except Exception as exc:
                log(f"[{account.display_name}] Không vuốt được danh sách {label}: {exc}")
                return False
        time.sleep(0.7)

    log(f"[{account.display_name}] Không tìm thấy mục {label} sau tối đa 2 lần vuốt.")
    return False


def open_national_fortune_gift(worker, account, device, log) -> bool:
    return open_perk_item(
        worker,
        account,
        device,
        log,
        label="Lễ bao Quốc Vận",
        selected_template=_TEMPLATE_DANG_CHON_LE_BAO_QUOC_VAN,
        unselected_template=_TEMPLATE_CHUA_CHON_LE_BAO_QUOC_VAN,
        swipe_start="hoat_dong_phuc_loi_item1",
        swipe_end="hoat_dong_phuc_loi_item2",
    )
