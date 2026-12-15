"""Điều phối vòng đời tác vụ Tranh Bá Khu Vực - Dự đoán."""

import time
from datetime import datetime

from dctq_auto.config.button_positions import ButtonPositions
from dctq_auto.config.constants import (
    _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_DU_DOAN,
    _TEMPLATE_CHIEN_TRANH3_TRANH_BA_THE_GIOI,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_HOI_THANH,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_LOI_VAO,
)
from dctq_auto.tasks.common.battle.battle_utils import (
    click_match,
    match,
    screen_bgr,
    swipe,
)
from dctq_auto.tasks.common.war import task_open_war
from dctq_auto.vision.template_store import get_templates
from . import task_run_regional_ranked_battle_prediction


_MAX_OPEN_TRIES = 60
_POLL_INTERVAL = 1.0
_OPEN_TEMPLATES = (_TEMPLATE_CHIEN_TRANH3_TRANH_BA_THE_GIOI,)
_DESTINATION_TEMPLATES = (
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_LOI_VAO,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_HOI_THANH,
)


def _prediction_is_due(now: datetime) -> bool:
    """Kiểm tra lịch dự đoán: tháng chẵn ngày 11–21, tháng lẻ ngày 4–15."""
    if now.month % 2 == 0:
        return 11 <= now.day <= 21
    return 4 <= now.day <= 15


def pre_regional_ranked_battle_prediction(steps, log, now=None) -> bool:
    """Chỉ chạy khi step được chọn và đang trong lịch dự đoán."""
    if _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_DU_DOAN not in steps:
        return False

    now = now or datetime.now()
    if not _prediction_is_due(now):
        log(
            "Tranh Bá Khu Vực - Dự đoán: ngoài thời gian hợp lệ "
            "(tháng chẵn ngày 11–21, tháng lẻ ngày 4–15)."
        )
        return False

    log("Tranh Bá Khu Vực - Dự đoán: step được chọn và thời gian hợp lệ.")
    return True


def _match_any(screen, templates, template_names, account, log):
    """Trả về tên template và kết quả đầu tiên khớp."""
    for name in template_names:
        found = match(
            screen,
            templates.get(name),
            account=account,
            log=log,
        )
        if found is not None:
            return name, found
    return None, None


def open_regional_ranked_battle_prediction(worker, account, device, log) -> bool:
    """Mở Chiến Tranh, swipe ba lần và vào Tranh Bá Thế Giới."""
    if not task_open_war.run(worker, account, device, log):
        log(f"[{account.display_name}] Không mở được màn hình Chiến Tranh.")
        return False

    positions = ButtonPositions()
    try:
        start = positions.get("chien_tranh", "item_2")
        end = positions.get("chien_tranh", "item_1")
    except (KeyError, ValueError) as exc:
        log(f"[{account.display_name}] Thiếu tọa độ swipe màn hình Chiến Tranh: {exc}")
        return False

    menu_templates = get_templates(_OPEN_TEMPLATES)
    destination_templates = get_templates(_DESTINATION_TEMPLATES)
    clicked_entry = False

    for swipe_index in range(1, 4):
        if not worker._wait_if_paused():
            log(f"[{account.display_name}] Đã dừng khi swipe mở Tranh Bá Thế Giới.")
            return False
        swipe(device, start, end, account=account, log=log)
        log(
            f"[{account.display_name}] Swipe Chiến Tranh từ phải sang trái "
            f"({swipe_index}/3)."
        )
        time.sleep(_POLL_INTERVAL)
        try:
            screen = screen_bgr(device)
            _, entry_match = _match_any(screen, menu_templates, _OPEN_TEMPLATES, account, log)
            if entry_match is not None:
                x, y = click_match(device, entry_match)
                clicked_entry = True
                log(
                    f"[{account.display_name}] Đã tìm thấy "
                    f"{_TEMPLATE_CHIEN_TRANH3_TRANH_BA_THE_GIOI}; "
                    f"click trung tâm tại ({x}, {y})."
                )
                break
        except Exception as exc:
            log(f"[{account.display_name}] Không chụp được màn hình Tranh Bá: {exc}")
            return False

    for attempt in range(1, _MAX_OPEN_TRIES + 1):
        if not worker._wait_if_paused():
            log(f"[{account.display_name}] Đã dừng khi mở Tranh Bá Thế Giới.")
            return False

        try:
            screen = screen_bgr(device)
        except Exception as exc:
            log(f"[{account.display_name}] Không chụp được màn hình Tranh Bá: {exc}")
            return False

        if not clicked_entry:
            _, entry_match = _match_any(
                screen, menu_templates, _OPEN_TEMPLATES, account, log
            )
            if entry_match is not None:
                x, y = click_match(device, entry_match)
                clicked_entry = True
                log(
                    f"[{account.display_name}] Đã tìm thấy "
                    f"{_TEMPLATE_CHIEN_TRANH3_TRANH_BA_THE_GIOI}; "
                    f"click trung tâm tại ({x}, {y})."
                )
        else:
            destination_name, destination_match = _match_any(
                screen, destination_templates, _DESTINATION_TEMPLATES, account, log
            )
            if destination_match is not None:
                log(
                    f"[{account.display_name}] Đã vào Tranh Bá Thế Giới; "
                    f"nhận diện được {destination_name}."
                )
                return True

        time.sleep(_POLL_INTERVAL)

    if not clicked_entry:
        log(
            f"[{account.display_name}] Không tìm thấy lối vào Tranh Bá Thế Giới "
            f"sau {_MAX_OPEN_TRIES} lần kiểm tra."
        )
    else:
        log(
            f"[{account.display_name}] Đã click lối vào nhưng không thấy "
            "tranh_ba_the_gioi.du_doan/loi_vao hoặc hoi_thanh."
        )
    return False


def run_regional_ranked_battle_prediction(
    worker, account, device, log
) -> bool:
    """Chạy nghiệp vụ dự đoán thông qua poller."""
    return task_run_regional_ranked_battle_prediction.run(
        worker, account, device, log
    )


def post_regional_ranked_battle_prediction(
    steps, log, success: bool
) -> list[str]:
    """Luôn xóa step sau khi xử lý; ghi lỗi nếu tác vụ không hoàn tất."""
    if not success:
        log("Lỗi: Tranh Bá Khu Vực - Dự đoán chưa chạy hoàn tất; đã xóa step.")
    if hasattr(steps, "discard"):
        steps.discard(_STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_DU_DOAN)
    else:
        try:
            steps.remove(_STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_DU_DOAN)
        except ValueError:
            pass
    return steps


def _update_prediction_progress_message(worker) -> None:
    """Hiển thị bảng và Top mục tiêu trên dòng tiến trình."""
    process_id = getattr(worker, "_current_process_ids", {}).get(
        _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_DU_DOAN
    )
    if not process_id:
        return

    config = getattr(worker, "_config", {}) or {}
    table = config.get("regional_ranked_battle_prediction_table")
    target_mode = config.get("regional_ranked_battle_prediction_target")

    if target_mode == "top64":
        try:
            global_rank = int(
                config.get("regional_ranked_battle_prediction_global_rank")
            )
        except (TypeError, ValueError):
            global_rank = None

        if global_rank is not None and 1 <= global_rank <= 64:
            table = table or (
                "Thanh Long", "Bạch Hổ", "Chu Tước", "Huyền Vũ"
            )[(global_rank - 1) // 16]
            rank = (global_rank - 1) % 16 + 1
        else:
            rank = None
    else:
        try:
            rank = int(
                config.get("regional_ranked_battle_prediction_rank")
            )
        except (TypeError, ValueError):
            rank = None

    message = "Tranh Bá Khu Vực - Dự đoán"
    if table and rank is not None:
        message += f" Bảng {table} Top {rank}"
    elif rank is not None:
        message += f" Top {rank}"

    worker.UpdateProcessMessage(process_id, message)


def run(worker, account, steps: list[str], device, log) -> list[str]:
    """Điều phối pre, open, run và post của tác vụ dự đoán."""
    if _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_DU_DOAN not in steps:
        return steps

    _update_prediction_progress_message(worker)

    if not pre_regional_ranked_battle_prediction(steps, log):
        return post_regional_ranked_battle_prediction(steps, log, success=False)

    success = False
    try:
        if open_regional_ranked_battle_prediction(worker, account, device, log):
            success = run_regional_ranked_battle_prediction(
                worker, account, device, log
            )
    except Exception as exc:
        log(
            f"[{account.display_name}] Lỗi Tranh Bá Khu Vực - Dự đoán: {exc}"
        )
    finally:
        post_regional_ranked_battle_prediction(steps, log, success=success)

    return steps
