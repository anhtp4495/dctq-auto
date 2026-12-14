"""Điều khiển click theo observation từ StateWarPoller."""

import time

from dctq_auto.config.constants import (
    _STEP_CLONE_CHIEN_TRANH_QUOC_CHIEN,
    _TEMPLATE_CHIEN_TRANH3_QUOC_CHIEN,
    _TEMPLATE_QUOC_CHIEN_LOI_VAO,
    _TEMPLATE_QUOC_CHIEN_TAT_HUONG_DAN,
    _TEMPLATE_QUOC_CHIEN_THANH_PHAI_CHIEN_DAU1,
    _TEMPLATE_QUOC_CHIEN_THANH_PHAI_CHIEN_DAU2,
    _TEMPLATE_QUOC_CHIEN_HANH_QUAN_THANH_PHAI_CHIEN_DAU,
    _TEMPLATE_QUOC_CHIEN_KHONG_CO_THANH_PHAI_CHIEN_DAU,
    _TEMPLATE_QUOC_CHIEN_CON_0_LUOT,
    _TEMPLATE_QUOC_CHIEN_CON_1_LUOT,
    _TEMPLATE_QUOC_CHIEN_CON_2_LUOT,
    _TEMPLATE_QUOC_CHIEN_CHIEN_BAO,
    _TEMPLATE_QUOC_CHIEN_CHIEN_DAU,
    _TEMPLATE_QUOC_CHIEN_THOAT,
    _TEMPLATE_QUOC_CHIEN_HOI_THANH,
)
from dctq_auto.config.button_positions import ButtonPositions
from dctq_auto.tasks.common.battle.battle_utils import (
    click_match,
    match,
    screen_bgr,
    swipe,
)
from dctq_auto.tasks.common.war import task_open_war
from dctq_auto.vision.template_store import get_templates
from .polling import StateWarPoller


_POLL_INTERVAL = 0.3
_OPEN_MAX_TRIES = 60
_STATE_TIMEOUT = 120
_MARCHING_TIMEOUT = 60
_ENTRY_TEMPLATE_NAMES = (
    _TEMPLATE_CHIEN_TRANH3_QUOC_CHIEN,
    _TEMPLATE_QUOC_CHIEN_LOI_VAO,
)
_BATTLE_LABELS = {
    _TEMPLATE_QUOC_CHIEN_TAT_HUONG_DAN: "Tắt hướng dẫn",
    _TEMPLATE_QUOC_CHIEN_THANH_PHAI_CHIEN_DAU1: "Thành phái chiến đấu 1",
    _TEMPLATE_QUOC_CHIEN_THANH_PHAI_CHIEN_DAU2: "Thành phái chiến đấu 2",
    _TEMPLATE_QUOC_CHIEN_HANH_QUAN_THANH_PHAI_CHIEN_DAU: "Hành quân thành phái chiến đấu",
    _TEMPLATE_QUOC_CHIEN_KHONG_CO_THANH_PHAI_CHIEN_DAU: "Không có thành phái chiến đấu",
    _TEMPLATE_QUOC_CHIEN_CHIEN_DAU: "Chiến đấu",
    _TEMPLATE_QUOC_CHIEN_CHIEN_BAO: "Chiến báo",
}
_EXIT_LABELS = {
    _TEMPLATE_QUOC_CHIEN_THOAT: "Thoát",
    _TEMPLATE_QUOC_CHIEN_HOI_THANH: "Hồi thành",
}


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

    for index in range(1, 4):
        if not worker._wait_if_paused():
            log(f"[{account.display_name}] Đã dừng khi swipe mở Quốc chiến.")
            return False
        swipe(device, start, end, account=account, log=log)
        log(f"[{account.display_name}] Swipe Chiến Tranh ({index}/3).")
        time.sleep(1)

    templates = get_templates(_ENTRY_TEMPLATE_NAMES)
    clicked = False
    for attempt in range(1, _OPEN_MAX_TRIES + 1):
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
        else:
            # Chỉ xác nhận đã vào bằng template lối vào/thoát cùng màn hình.
            # Không click Thoát ở đây; thao tác thoát thuộc state exiting.
            if match(
                screen, templates.get(_TEMPLATE_QUOC_CHIEN_LOI_VAO),
                account=account, log=log,
            ) is not None:
                log(f"[{account.display_name}] Đã vào giao diện Quốc chiến.")
                return True
        time.sleep(_POLL_INTERVAL)

    log(
        f"[{account.display_name}] "
        + ("Đã click lối vào nhưng không xác nhận được màn hình Quốc chiến." if clicked
           else f"Không tìm thấy lối vào Quốc chiến sau {_OPEN_MAX_TRIES} lần kiểm tra.")
    )
    return False


def run(worker, account, device, log) -> bool:
    """Chạy state machine entry -> marching -> exiting."""
    poller = StateWarPoller()
    context = {
        "worker": worker,
        "account": account,
        "device": device,
        "log": log,
        "process_id": getattr(worker, "_current_process_ids", {}).get(
            _STEP_CLONE_CHIEN_TRANH_QUOC_CHIEN
        ),
        "state": "entry",
    }
    state = "entry"
    state_started_at = time.monotonic()
    clicked_marching_actions = set()
    remaining_turns_scanned = False

    while True:
        state_timeout = _MARCHING_TIMEOUT if state == "marching" else _STATE_TIMEOUT
        if time.monotonic() - state_started_at >= state_timeout:
            if state == "marching":
                state = "exiting"
                state_started_at = time.monotonic()
                context["state"] = state
                log(
                    f"[{account.display_name}] State marching hết thời gian chờ "
                    f"{_MARCHING_TIMEOUT}s; chuyển sang exiting."
                )
                continue
            log(f"[{account.display_name}] State Quốc chiến '{state}' hết thời gian chờ.")
            return False

        observation = poller.poll(context)
        if observation is None:
            return False

        if state == "entry":
            entry_match = observation["entry_match"]
            if entry_match is None:
                continue
            x, y = click_match(device, entry_match)
            log(f"[{account.display_name}] Đã click Lối vào Quốc chiến tại ({x}, {y}).")
            state = "marching"
            state_started_at = time.monotonic()
            context["state"] = state
            continue

        if state == "marching":
            marching_matches = observation["marching_matches"]

            # Xử lý kết quả quét số lượt trước các thao tác khác.
            if context.pop("scan_remaining_turns", False) and not remaining_turns_scanned:
                remaining_turns_scanned = True
                remaining_turn_matches = observation["remaining_turn_matches"]
                turn_match = next(
                    (
                        (template_name, found)
                        for template_name, found in remaining_turn_matches.items()
                    ),
                    None,
                )
                if turn_match is not None:
                    turn_template, _ = turn_match
                    remaining_turns = {
                        _TEMPLATE_QUOC_CHIEN_CON_0_LUOT: 0,
                        _TEMPLATE_QUOC_CHIEN_CON_1_LUOT: 1,
                        _TEMPLATE_QUOC_CHIEN_CON_2_LUOT: 2,
                    }[turn_template]
                    log(
                        f"[{account.display_name}] Quốc chiến còn "
                        f"{remaining_turns} lượt tấn công."
                    )
                else:
                    remaining_turns = (
                        2 if context.get("primary_marching_template")
                        == _TEMPLATE_QUOC_CHIEN_HANH_QUAN_THANH_PHAI_CHIEN_DAU
                        else 0
                    )
                    log(
                        f"[{account.display_name}] Không nhận diện được số lượt; "
                        f"mặc định còn {remaining_turns} lượt tấn công."
                    )
                context["remaining_turns"] = remaining_turns
                continue

            # Hai template chủ chốt: nhận diện và click trung điểm một lần.
            primary_match = next(
                (
                    (template_name, marching_matches[template_name])
                    for template_name in (
                        _TEMPLATE_QUOC_CHIEN_HANH_QUAN_THANH_PHAI_CHIEN_DAU,
                        _TEMPLATE_QUOC_CHIEN_KHONG_CO_THANH_PHAI_CHIEN_DAU,
                    )
                    if template_name in marching_matches
                    and template_name not in clicked_marching_actions
                ),
                None,
            )
            if primary_match is not None:
                template_name, found = primary_match
                x, y = click_match(device, found)
                clicked_marching_actions.add(template_name)
                context["primary_marching_template"] = template_name
                log(
                    f"[{account.display_name}] Nhận diện {_BATTLE_LABELS[template_name]}; "
                    f"đã click trung điểm ({x}, {y})."
                )
                context["scan_remaining_turns"] = True
                continue

            # Các thao tác marching còn lại vẫn được click tối đa một lần.
            selected = next(
                (
                    (template_name, found)
                    for template_name, found in marching_matches.items()
                    if template_name not in clicked_marching_actions
                    and template_name not in (
                        _TEMPLATE_QUOC_CHIEN_HANH_QUAN_THANH_PHAI_CHIEN_DAU,
                        _TEMPLATE_QUOC_CHIEN_KHONG_CO_THANH_PHAI_CHIEN_DAU,
                    )
                ),
                None,
            )
            if selected is not None:
                template_name, found = selected
                x, y = click_match(device, found)
                clicked_marching_actions.add(template_name)
                log(
                    f"[{account.display_name}] Nhận diện {_BATTLE_LABELS[template_name]}; "
                    f"đã click trung điểm ({x}, {y})."
                )
                continue

            # Tiếp tục chờ trong suốt timeout 60 giây.
            continue

        if state == "exiting":
            exit_matches = observation["exit_matches"]
            exit_action = next(
                (
                    (template_name, found)
                    for template_name, found in exit_matches.items()
                ),
                None,
            )
            if exit_action is not None:
                template_name, found = exit_action
                x, y = click_match(device, found)
                log(
                    f"[{account.display_name}] Nhận diện {_EXIT_LABELS[template_name]}; "
                    f"đã click trung điểm ({x}, {y})."
                )
                continue

            if observation["main_match"] is not None:
                log(f"[{account.display_name}] Đã trở về màn hình chính; Quốc chiến hoàn tất.")
                return True

