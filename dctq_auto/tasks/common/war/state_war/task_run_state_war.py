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
    _TEMPLATE_QUOC_CHIEN_CHIEN_BAO_CA_NHAN,
    _TEMPLATE_QUOC_CHIEN_CHIEN_DAU_THANH_1_SAO_CO_THE_TAN_CONG,
    _TEMPLATE_QUOC_CHIEN_CHIEN_DAU_THANH_2_SAO_CO_THE_TAN_CONG,
    _TEMPLATE_QUOC_CHIEN_CHIEN_DAU_THANH_CO_THE_TAN_CONG,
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
}
_PRE_SCOUTING_1_LABELS = {
    _TEMPLATE_QUOC_CHIEN_CHIEN_BAO: "Chiến báo",
    _TEMPLATE_QUOC_CHIEN_CHIEN_BAO_CA_NHAN: "Chiến báo cá nhân",
}
_PRE_SCOUTING_2_PRIORITY = (
    (
        _TEMPLATE_QUOC_CHIEN_CHIEN_DAU_THANH_1_SAO_CO_THE_TAN_CONG,
        "thành 1 sao",
    ),
    (
        _TEMPLATE_QUOC_CHIEN_CHIEN_DAU_THANH_2_SAO_CO_THE_TAN_CONG,
        "thành 2 sao",
    ),
    (
        _TEMPLATE_QUOC_CHIEN_CHIEN_DAU_THANH_CO_THE_TAN_CONG,
        "thành có thể tấn công",
    ),
)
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


def run(worker, account, device, log) -> bool:
    """Chạy state machine entry -> marching -> pre_scouting -> scouting -> exiting."""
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
    clicked_pre_scouting_1 = set()
    remaining_turns_scanned = False

    while True:
        timeout = _MARCHING_TIMEOUT if state == "marching" else _STATE_TIMEOUT
        if time.monotonic() - state_started_at >= timeout:
            if state == "marching":
                log(f"[{account.display_name}] Hết thời gian chờ state marching; chuyển sang exiting.")
                state = "exiting"
                context["state"] = state
                state_started_at = time.monotonic()
                continue
            if state in ("pre_scouting_1", "pre_scouting_2"):
                log(
                    f"[{account.display_name}] Hết thời gian chờ {state}; "
                    "chuyển sang scouting."
                )
                state = "scouting"
                context["state"] = state
                state_started_at = time.monotonic()
                continue
            log(f"[{account.display_name}] State {state} quá thời gian chờ.")
            return False

        observation = poller.poll(context)
        if observation is None:
            return False

        if state == "entry":
            found = observation["entry_match"]
            if found is not None:
                x, y = click_match(device, found)
                log(
                    f"[{account.display_name}] Đã click lối vào Quốc chiến "
                    f"tại ({x}, {y}); chuyển sang marching."
                )
                state = "marching"
                context["state"] = state
                state_started_at = time.monotonic()
            continue

        if state == "marching":
            marching_matches = observation["marching_matches"]

            if context.pop("scan_remaining_turns", False) and not remaining_turns_scanned:
                remaining_turns_scanned = True
                turn_matches = observation["remaining_turn_matches"]
                turn_template = next(
                    (
                        name for name in (
                            _TEMPLATE_QUOC_CHIEN_CON_0_LUOT,
                            _TEMPLATE_QUOC_CHIEN_CON_1_LUOT,
                            _TEMPLATE_QUOC_CHIEN_CON_2_LUOT,
                        )
                        if name in turn_matches
                    ),
                    None,
                )
                if turn_template is not None:
                    remaining_turns = {
                        _TEMPLATE_QUOC_CHIEN_CON_0_LUOT: 0,
                        _TEMPLATE_QUOC_CHIEN_CON_1_LUOT: 1,
                        _TEMPLATE_QUOC_CHIEN_CON_2_LUOT: 2,
                    }[turn_template]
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
                log(
                    f"[{account.display_name}] Quốc chiến còn "
                    f"{remaining_turns} lượt tấn công."
                )
                continue

            remaining_turns = context.get("remaining_turns")
            primary_template = context.get("primary_marching_template")
            if remaining_turns is not None and not context.get("marching_branch_handled"):
                if remaining_turns == 0:
                    next_state = "exiting"
                elif primary_template == _TEMPLATE_QUOC_CHIEN_HANH_QUAN_THANH_PHAI_CHIEN_DAU:
                    next_state = "scouting"
                elif remaining_turns == 1:
                    next_state = "pre_scouting_1"
                else:
                    next_state = "pre_scouting_2"

                log(
                    f"[{account.display_name}] Còn {remaining_turns} lượt; "
                    f"chuyển sang state {next_state}."
                )
                state = next_state
                context["state"] = state
                context["marching_branch_handled"] = True
                state_started_at = time.monotonic()
                continue

            primary_match = next(
                (
                    (name, marching_matches[name])
                    for name in (
                        _TEMPLATE_QUOC_CHIEN_HANH_QUAN_THANH_PHAI_CHIEN_DAU,
                        _TEMPLATE_QUOC_CHIEN_KHONG_CO_THANH_PHAI_CHIEN_DAU,
                    )
                    if name in marching_matches and name not in clicked_marching_actions
                ),
                None,
            )
            if primary_match is not None:
                name, found = primary_match
                x, y = click_match(device, found)
                clicked_marching_actions.add(name)
                context["primary_marching_template"] = name
                context["scan_remaining_turns"] = True
                log(
                    f"[{account.display_name}] Nhận diện {_BATTLE_LABELS[name]}; "
                    f"đã click trung điểm ({x}, {y}) để kiểm tra số lượt."
                )
                continue

            other_templates = (
                _TEMPLATE_QUOC_CHIEN_TAT_HUONG_DAN,
                _TEMPLATE_QUOC_CHIEN_THANH_PHAI_CHIEN_DAU1,
                _TEMPLATE_QUOC_CHIEN_THANH_PHAI_CHIEN_DAU2,
            )
            selected = next(
                (
                    (name, marching_matches[name])
                    for name in other_templates
                    if name in marching_matches and name not in clicked_marching_actions
                ),
                None,
            )
            if selected is not None:
                name, found = selected
                x, y = click_match(device, found)
                clicked_marching_actions.add(name)
                log(
                    f"[{account.display_name}] Nhận diện {_BATTLE_LABELS[name]}; "
                    f"đã click trung điểm ({x}, {y})."
                )
            continue

        if state == "pre_scouting_1":
            matches = observation["pre_scouting_1_matches"]
            selected = next(
                (
                    name for name in (
                        _TEMPLATE_QUOC_CHIEN_CHIEN_BAO,
                        _TEMPLATE_QUOC_CHIEN_CHIEN_BAO_CA_NHAN,
                    )
                    if name in matches and name not in clicked_pre_scouting_1
                ),
                None,
            )
            if selected is not None:
                x, y = click_match(device, matches[selected])
                clicked_pre_scouting_1.add(selected)
                log(
                    f"[{account.display_name}] Đã click "
                    f"{_PRE_SCOUTING_1_LABELS[selected]} tại ({x}, {y})."
                )

            if len(clicked_pre_scouting_1) == 2:
                log(f"[{account.display_name}] Đã xử lý hai loại chiến báo; chuyển sang scouting.")
                state = "scouting"
                context["state"] = state
                state_started_at = time.monotonic()
            continue

        if state == "pre_scouting_2":
            city_matches = observation["city_matches"]
            selected_name = None
            selected_matches = []
            for template_name, label in _PRE_SCOUTING_2_PRIORITY:
                found_matches = city_matches.get(template_name, [])
                if found_matches:
                    selected_name = template_name
                    selected_matches = found_matches
                    log(
                        f"[{account.display_name}] Tìm thấy {len(found_matches)} "
                        f"{label}; ưu tiên lựa chọn này."
                    )
                    break

            if selected_matches:
                found = selected_matches[0]
                x, y = click_match(device, found)
                log(
                    f"[{account.display_name}] Đã click trung điểm thành có thể tấn công "
                    f"tại ({x}, {y}); chuyển sang scouting."
                )
            else:
                log(
                    f"[{account.display_name}] Không tìm thấy thành có thể tấn công "
                    "trong danh sách; vẫn chuyển sang scouting."
                )

            state = "scouting"
            context["state"] = state
            state_started_at = time.monotonic()
            continue

        if state == "scouting":
            # Phần nhận diện và xử lý scouting sẽ được bổ sung ở bước tiếp theo.
            continue

        if state == "exiting":
            exit_matches = observation["exit_matches"]
            exit_action = next(iter(exit_matches.items()), None)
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
