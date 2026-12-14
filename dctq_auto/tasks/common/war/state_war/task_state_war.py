"""Điều phối mở, polling và thoát Quốc chiến."""

import time

from dctq_auto.config.button_positions import ButtonPositions
from dctq_auto.config.constants import (
    _STEP_CLONE_CHIEN_TRANH_QUOC_CHIEN,
    _TEMPLATE_CHIEN_TRANH3_QUOC_CHIEN,
    _TEMPLATE_QUOC_CHIEN_LOI_VAO,
)
from dctq_auto.tasks.common.battle.battle_utils import (
    click_match,
    match,
    screen_bgr,
    swipe,
)
from dctq_auto.tasks.common.war import task_open_war
from dctq_auto.vision.template_store import get_templates
from . import task_run_state_war


_POLL_INTERVAL = 0.3
_OPEN_MAX_TRIES = 60
_ENTRY_TEMPLATE_NAMES = (
    _TEMPLATE_CHIEN_TRANH3_QUOC_CHIEN,
    _TEMPLATE_QUOC_CHIEN_LOI_VAO,
)


def open_state_war(worker, account, device, log) -> bool:
    """Mở Chiến Tranh rồi click lối vào Quốc chiến trên trang menu."""
    if not task_open_war.run(worker, account, device, log):
        log(f"[{account.display_name}] Không mở được màn hình Chiến Tranh.")
        return False

    positions = ButtonPositions()
    try:
        start = positions.get("chien_tranh", "item_2")
        end = positions.get("chien_tranh", "item_1")
    except (KeyError, ValueError) as exc:
        log(f"[{account.display_name}] Thiếu tọa độ swipe Chiến Tranh: {exc}")
        return False

    templates = get_templates(_ENTRY_TEMPLATE_NAMES)
    clicked = False

    for index in range(1, 4):
        if not worker._wait_if_paused():
            log(f"[{account.display_name}] Đã dừng khi swipe mở Quốc chiến.")
            return False
        swipe(device, start, end, account=account, log=log)
        log(f"[{account.display_name}] Swipe Chiến Tranh ({index}/3).")
        time.sleep(1)
        try:
            screen = screen_bgr(device)
            found = match(
                screen, templates.get(_TEMPLATE_CHIEN_TRANH3_QUOC_CHIEN),
                account=account, log=log,
            )
            if found is not None:
                x, y = click_match(device, found)
                clicked = True
                log(
                    f"[{account.display_name}] Đã click lối vào Quốc chiến "
                    f"tại ({x}, {y}); chờ màn hình Quốc chiến."
                )
                break
                
        except Exception as exc:
            log(f"[{account.display_name}] Không chụp được menu Chiến Tranh: {exc}")
            return False

    for _ in range(_OPEN_MAX_TRIES):
        if not worker._wait_if_paused():
            log(f"[{account.display_name}] Đã dừng khi mở Quốc chiến.")
            return False
        try:
            screen = screen_bgr(device)
        except Exception as exc:
            log(f"[{account.display_name}] Không chụp được menu Chiến Tranh: {exc}")
            return False

        if not clicked:
            found = match(
                screen, templates.get(_TEMPLATE_CHIEN_TRANH3_QUOC_CHIEN),
                account=account, log=log,
            )
            if found is not None:
                x, y = click_match(device, found)
                clicked = True
                log(
                    f"[{account.display_name}] Đã click lối vào Quốc chiến "
                    f"tại ({x}, {y}); chờ màn hình Quốc chiến."
                )
        elif match(
            screen, templates.get(_TEMPLATE_QUOC_CHIEN_LOI_VAO),
            account=account, log=log,
        ) is not None:
            log(f"[{account.display_name}] Đã vào giao diện Quốc chiến.")
            return True
        time.sleep(_POLL_INTERVAL)

    log(
        f"[{account.display_name}] "
        + ("Đã click lối vào nhưng không xác nhận được màn hình Quốc chiến."
           if clicked else
           f"Không tìm thấy lối vào Quốc chiến sau {_OPEN_MAX_TRIES} lần kiểm tra.")
    )
    return False




def run(worker, account, steps: list[str], device, log) -> list[str]:
    """Chạy Quốc chiến và luôn gỡ step sau khi xử lý."""
    if _STEP_CLONE_CHIEN_TRANH_QUOC_CHIEN not in steps:
        return steps

    success = False
    try:
        if open_state_war(worker, account, device, log):
            success = task_run_state_war.run(worker, account, device, log)
    except Exception as exc:
        log(f"[{account.display_name}] Quy trình Quốc chiến phát sinh lỗi: {exc}")
    finally:
        steps[:] = [
            step for step in steps
            if step != _STEP_CLONE_CHIEN_TRANH_QUOC_CHIEN
        ]
        if success:
            log(f"[{account.display_name}] Quốc chiến hoàn tất.")
        else:
            log(f"[{account.display_name}] Quốc chiến chưa hoàn tất; đã gỡ step.")
    return steps
