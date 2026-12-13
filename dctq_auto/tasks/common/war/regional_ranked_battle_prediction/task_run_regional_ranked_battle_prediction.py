"""Chạy nhận diện các ô dự đoán và điều phối state machine thoát."""

import time

from dctq_auto.config.button_positions import ButtonPositions
from dctq_auto.config.constants import (
    _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_DU_DOAN,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_HOI_THANH,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT_TRO_UY,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_CHON_DU_DOAN1,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_CHON_DU_DOAN2,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_TRO_UY,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_DA_TRO_UY,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_XAC_NHAN_TRO_UY,
)
from dctq_auto.tasks.common.battle.battle_utils import click_match
from .polling import RegionalRankedBattlePredictionPoller


_ENTRY_MISSING_LIMIT = 3
_PREDICTION_TIMEOUT = 120
_TOP_COORDINATE_SCREEN = "tranh_ba_the_gioi.du_doan"
_LEFT_TOPS = tuple(range(1, 9))
_RIGHT_TOPS = tuple(range(9, 17))
_PREDICTION_SEARCH_RECT = {"top": 194, "left": 81, "right": 1839, "bottom": 967}
_RIGHT_COLUMN_THRESHOLD = (_PREDICTION_SEARCH_RECT["left"] + _PREDICTION_SEARCH_RECT["right"]) / 2

_EXIT_TEMPLATE_LABELS = {
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT_TRO_UY: "Thoát Trợ Uy",
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT: "Thoát",
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_HOI_THANH: "Hồi thành",
}


def _prediction_positions(matches):
    return tuple(
        (
            round((item.left + item.right) / 2),
            round((item.top + item.bottom) / 2),
        )
        for item in matches
    )


def _prediction_rects(matches):
    """Lưu rect các ô dự đoán để tái sử dụng giữa các tài khoản."""
    return tuple(
        (item.top, item.left, item.right, item.bottom)
        for item in matches
    )


def _prediction_positions_from_rects(rects):
    """Tính tâm các ô dự đoán từ rect đã cache."""
    return tuple(
        (round((left + right) / 2), round((top + bottom) / 2))
        for top, left, right, bottom in rects
    )


def _load_top_positions():
    """Đọc tọa độ tâm của Top 1–16 từ button_positions.json."""
    positions = ButtonPositions()
    return {
        rank: positions.get(_TOP_COORDINATE_SCREEN, f"top_{rank}")
        for rank in range(1, 17)
    }


def _log_top_positions(account, log, top_positions):
    """Ghi tọa độ Top theo hai cột trái/phải."""
    log(f"[{account.display_name}] Nhận diện 16 top dự đoán:")
    for left_rank, right_rank in zip(_LEFT_TOPS, _RIGHT_TOPS):
        left_x, left_y = top_positions[left_rank]
        right_x, right_y = top_positions[right_rank]
        log(
            f"[{account.display_name}] "
            f"top{left_rank} ({left_x}; {left_y})"
            f"                 "
            f"top{right_rank} ({right_x}; {right_y})"
        )


def _prediction_group_ranks(x, y, top_positions):
    """Trả về Top thuộc du_doan1 (phía trên) và du_doan2 (phía dưới)."""
    ranks = _LEFT_TOPS if x < _RIGHT_COLUMN_THRESHOLD else _RIGHT_TOPS
    above = sorted(
        (
            (rank, position)
            for rank, position in top_positions.items()
            if rank in ranks and position[1] < y
        ),
        key=lambda item: y - item[1][1],
    )[:2]
    below = sorted(
        (
            (rank, position)
            for rank, position in top_positions.items()
            if rank in ranks and position[1] >= y
        ),
        key=lambda item: item[1][1] - y,
    )[:2]

    if len(above) != 2 or len(below) != 2:
        return None

    return (
        tuple(rank for rank, _ in above),
        tuple(rank for rank, _ in below),
    )


def _prediction_groups(x, y, top_positions):
    """Tạo nội dung log hai nhóm dự đoán từ tọa độ Top."""
    groups = _prediction_group_ranks(x, y, top_positions)
    if groups is None:
        return None

    group_a, group_b = groups
    first = ", ".join(f"top{rank}" for rank in group_a)
    second = ", ".join(f"top{rank}" for rank in group_b)
    return f"du_doan1: {first} | du_doan2: {second}"


def _resolve_target_choice(config, positions, top_positions):
    """Chọn template dựa trên nhóm chứa Top mục tiêu theo đúng dữ liệu log."""
    target = _resolve_target_prediction(config)
    if target is None:
        return None

    prediction_index, _ = target
    if len(positions) < prediction_index:
        return None

    target_rank = None
    mode = config.get("regional_ranked_battle_prediction_target")
    if mode == "top64":
        try:
            global_rank = int(config.get("regional_ranked_battle_prediction_global_rank"))
        except (TypeError, ValueError):
            return None
        if not 1 <= global_rank <= 64:
            return None
        target_rank = (global_rank - 1) % 16 + 1
    elif mode == "top4":
        try:
            target_rank = int(config.get("regional_ranked_battle_prediction_rank"))
        except (TypeError, ValueError):
            return None

    if target_rank is None:
        return None

    x, y = positions[prediction_index - 1]
    groups = _prediction_group_ranks(x, y, top_positions)
    if groups is None:
        return None

    group_a, group_b = groups
    if target_rank in group_a:
        return _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_CHON_DU_DOAN1, "du_doan1"
    if target_rank in group_b:
        return _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_CHON_DU_DOAN2, "du_doan2"
    return None

def _log_prediction_positions(account, log, positions, top_positions):
    log(f"[{account.display_name}] Nhận diện {len(positions)} ô dự đoán:")
    for index, (x, y) in enumerate(positions, start=1):
        groups = _prediction_groups(x, y, top_positions)
        suffix = f" {groups}" if groups else ""
        log(
            f"[{account.display_name}] "
            f"Dự đoán {index} ({x}; {y}){suffix}"
        )


def _resolve_target_prediction(config):
    """Xác định ô dự đoán từ cấu hình Top đã chọn."""
    target = config.get("regional_ranked_battle_prediction_target")
    if target == "top64":
        global_rank = config.get("regional_ranked_battle_prediction_global_rank")
        if global_rank is None:
            return None
        try:
            global_rank = int(global_rank)
        except (TypeError, ValueError):
            return None
        if not 1 <= global_rank <= 64:
            return None

        local_rank = (global_rank - 1) % 16 + 1
        table = config.get("regional_ranked_battle_prediction_table")
        prediction_index = {
            1: 1, 2: 1, 3: 1, 4: 1,
            5: 3, 6: 3, 7: 3, 8: 3,
            9: 2, 10: 2, 11: 2, 12: 2,
            13: 4, 14: 4, 15: 4, 16: 4,
        }[local_rank]
        return prediction_index, f"{table} - Top {local_rank} (thứ hạng tổng {global_rank})"

    if target == "top4":
        rank = config.get("regional_ranked_battle_prediction_rank")
        try:
            rank = int(rank)
        except (TypeError, ValueError):
            return None
        if 1 <= rank <= 4:
            return rank, f"Top {rank}"

    return None


def _log_target_prediction(account, log, matches, config):
    target = _resolve_target_prediction(config)
    if target is None:
        log(
            f"[{account.display_name}] Chưa xác định được ô dự đoán "
            "từ cấu hình hiện tại."
        )
        return

    prediction_index, description = target
    log(
        f"[{account.display_name}] Cấu hình chọn {description}; "
        f"cần Dự đoán {prediction_index}."
    )
    if len(matches) < prediction_index:
        log(
            f"[{account.display_name}] Chưa tìm thấy rect của "
            f"Dự đoán {prediction_index} (hiện nhận diện {len(matches)} ô)."
        )
        return None

    matched = matches[prediction_index - 1]
    rect = (matched.top, matched.left, matched.right, matched.bottom)
    log(
        f"[{account.display_name}] Rect cần dự đoán "
        f"(top, left, right, bottom) = {rect}."
    )
    return rect


def run(worker, account, device, log) -> bool:
    """Điều phối ba nhãn entry, prediction_seen và exiting."""
    poller = RegionalRankedBattlePredictionPoller()
    cache = getattr(worker, "_regional_ranked_prediction_cache", None)
    if not isinstance(cache, dict):
        cache = {}
        worker._regional_ranked_prediction_cache = cache

    context = {
        "worker": worker,
        "account": account,
        "device": device,
        "log": log,
        "process_id": getattr(worker, "_current_process_ids", {}).get(
            _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_DU_DOAN
        ),
        "state": "entry",
    }

    state = "entry"
    missing_entry_scans = 0
    prediction_started_at = None
    last_prediction_positions = None
    top_positions = cache.setdefault("top_positions", _load_top_positions())
    top_positions_logged = cache.get("top_positions_logged", False)
    target_prediction_logged = cache.get("prediction_logged", False)
    prediction_config = getattr(worker, "_config", {}) or {}
    target_mode = prediction_config.get("regional_ranked_battle_prediction_target")
    target_table = prediction_config.get("regional_ranked_battle_prediction_table")
    if target_mode == "top64" and not target_table:
        global_rank = prediction_config.get("regional_ranked_battle_prediction_global_rank")
        try:
            global_rank = int(global_rank)
        except (TypeError, ValueError):
            global_rank = 0
        if 1 <= global_rank <= 64:
            target_table = ("Thanh Long", "Bạch Hổ", "Chu Tước", "Huyền Vũ")[(global_rank - 1) // 16]
    table_next_clicks = 0
    pending_table_name = None
    unchanged_table_scans = 0
    table_selection_started_at = None

    # Nếu tài khoản trước đã nhận diện các ô dự đoán, dùng lại rect và
    # chỉ kiểm tra template tại ô mục tiêu; không quét lại cả bốn ô.
    cached_rects = cache.get("prediction_rects")
    if cached_rects:
        cached_positions = cache.get("prediction_positions")
        if cached_positions is None:
            cached_positions = _prediction_positions_from_rects(cached_rects)
            cache["prediction_positions"] = cached_positions

        target = _resolve_target_prediction(prediction_config)
        if target is not None:
            prediction_index, _ = target
            if len(cached_rects) >= prediction_index:
                context["target_prediction_rect"] = cached_rects[prediction_index - 1]
                target_choice = _resolve_target_choice(
                    prediction_config, cached_positions, top_positions
                )
                if target_choice is not None:
                    context["choice_template"], choice_label = target_choice
                    log(
                        f"[{account.display_name}] Top mục tiêu thuộc "
                        f"{choice_label}; sẽ chọn {choice_label} (dùng cache)."
                    )

    while True:
        if state != context["state"]:
            context["state"] = state
        observation = poller.poll(context)
        if observation is None:
            return False

        if state == "entry":
            # Ưu tiên phát hiện đã vào màn dự đoán trước khi xử lý lối vào.
            if (
                observation["prediction_matches"]
                or observation["exit_trigger_match"] is not None
            ):
                if target_mode == "top64":
                    if not target_table:
                        log(
                            f"[{account.display_name}] Không xác định được bảng "
                            "đích từ cấu hình Top 64; chuyển sang exiting."
                        )
                        state = "exiting"
                    else:
                        state = "table_selection"
                        table_selection_started_at = time.monotonic()
                        log(
                            f"[{account.display_name}] Chuyển nhãn entry -> "
                            f"table_selection; cần bảng {target_table}."
                        )
                else:
                    state = "prediction_seen"
                    prediction_started_at = time.monotonic()
                    log(
                        f"[{account.display_name}] Chuyển nhãn entry -> "
                        "prediction_seen."
                    )
                continue

            entry_match = observation["entry_match"]
            if entry_match is not None:
                missing_entry_scans = 0
                x, y = click_match(device, entry_match)
                log(
                    f"[{account.display_name}] Đã click Lối vào dự đoán "
                    f"tại ({x}, {y})."
                )
                if target_mode == "top64":
                    if not target_table:
                        log(
                            f"[{account.display_name}] Không xác định được bảng "
                            "đích từ cấu hình Top 64; chuyển sang exiting."
                        )
                        state = "exiting"
                    else:
                        state = "table_selection"
                        table_selection_started_at = time.monotonic()
                        log(
                            f"[{account.display_name}] Chuyển nhãn entry -> "
                            f"table_selection; cần bảng {target_table}."
                        )
                else:
                    state = "prediction_seen"
                    prediction_started_at = time.monotonic()
                    log(
                        f"[{account.display_name}] Chuyển nhãn entry -> "
                        "prediction_seen."
                    )
                continue

            missing_entry_scans += 1
            log(
                f"[{account.display_name}] Không thấy loi_vao "
                f"({missing_entry_scans}/{_ENTRY_MISSING_LIMIT})."
            )
            if missing_entry_scans >= _ENTRY_MISSING_LIMIT:
                state = "exiting"
                log(
                    f"[{account.display_name}] Entry không thấy loi_vao "
                    f"{_ENTRY_MISSING_LIMIT} lần; chuyển sang exiting."
                )
            continue

        if state == "table_selection":
            if time.monotonic() - table_selection_started_at >= _PREDICTION_TIMEOUT:
                log(
                    f"[{account.display_name}] Hết thời gian chờ chọn bảng "
                    f"{target_table}; chuyển sang exiting."
                )
                state = "exiting"
                continue

            table_matches = observation["table_matches"]
            current_table = next(iter(table_matches), None)

            # Chỉ tính một lần chuyển bảng sau khi xác nhận bảng đã đổi,
            # hoặc sau 3 lần quét liên tiếp vẫn ở bảng cũ.
            if pending_table_name is not None and current_table is not None:
                if current_table != pending_table_name:
                    table_next_clicks += 1
                    log(
                        f"[{account.display_name}] Đã chuyển bảng "
                        f"({table_next_clicks}/4): {pending_table_name} -> "
                        f"{current_table}."
                    )
                    pending_table_name = None
                    unchanged_table_scans = 0
                else:
                    unchanged_table_scans += 1
                    if unchanged_table_scans >= 3:
                        table_next_clicks += 1
                        log(
                            f"[{account.display_name}] Sau 3 lần kiểm tra vẫn ở "
                            f"bảng {current_table}; tính là một lần chuyển bảng "
                            f"({table_next_clicks}/4)."
                        )
                        pending_table_name = None
                        unchanged_table_scans = 0

            if table_matches:
                visible_tables = ", ".join(table_matches)
                log(
                    f"[{account.display_name}] Bảng hiện tại: {visible_tables}; "
                    f"cần bảng {target_table or 'chưa xác định'}."
                )

            if target_table and target_table in table_matches:
                matched_table = table_matches[target_table]
                log(
                    f"[{account.display_name}] Đã nhận diện đúng bảng "
                    f"{target_table}; rect bảng = "
                    f"({matched_table.top}, {matched_table.left}, "
                    f"{matched_table.right}, {matched_table.bottom})."
                )
                state = "prediction_seen"
                prediction_started_at = time.monotonic()
                log(
                    f"[{account.display_name}] Chuyển nhãn "
                    "table_selection -> prediction_seen."
                )
                continue

            if table_next_clicks >= 4:
                log(
                    f"[{account.display_name}] Đã ghi nhận "
                    f"{table_next_clicks} lần chuyển bảng nhưng chưa tới "
                    f"{target_table}; chuyển sang exiting."
                )
                state = "exiting"
                continue

            # Đang chờ xác nhận lần click trước: không click dồn liên tục.
            if pending_table_name is not None:
                continue

            next_match = observation["next_match"]
            if next_match is not None and current_table is not None:
                x, y = click_match(device, next_match)
                pending_table_name = current_table
                unchanged_table_scans = 0
                log(
                    f"[{account.display_name}] Đã click Bảng kế tiếp "
                    f"tại ({x}, {y}); chờ xác nhận bảng thay đổi."
                )
            continue

        if state == "prediction_seen":
            if time.monotonic() - prediction_started_at >= _PREDICTION_TIMEOUT:
                state = "exiting"
                log(
                    f"[{account.display_name}] prediction_seen quá timeout "
                    f"{_PREDICTION_TIMEOUT}s; chuyển sang exiting."
                )
                continue

            target_match = observation.get("target_match")
            if target_match is not None:
                x, y = click_match(device, target_match)
                log(
                    f"[{account.display_name}] Đã nhận diện ô dự đoán "
                    f"trong rect mục tiêu và click trung điểm tại ({x}, {y})."
                )
                state = "prediction_result"
                context["choice_clicked"] = False
                log(
                    f"[{account.display_name}] Chuyển nhãn "
                    "prediction_seen -> prediction_result."
                )
                continue

            positions = _prediction_positions(
                observation.get("prediction_matches", [])
            )
            if positions and positions != last_prediction_positions:
                if not top_positions_logged:
                    _log_top_positions(account, log, top_positions)
                    top_positions_logged = True
                    cache["top_positions_logged"] = True
                if "choice_template" not in context:
                    target_choice = _resolve_target_choice(
                        prediction_config, positions, top_positions
                    )
                    if target_choice is not None:
                        context["choice_template"], choice_label = target_choice
                        log(
                            f"[{account.display_name}] Top mục tiêu thuộc "
                            f"{choice_label}; sẽ chọn {choice_label}."
                        )
                    else:
                        log(
                            f"[{account.display_name}] Không xác định được "
                            "du_doan1/du_doan2 chứa Top mục tiêu từ dữ liệu "
                            "tọa độ; sẽ không click lựa chọn dự đoán."
                        )
                prediction_matches = observation["prediction_matches"]
                prediction_rects = _prediction_rects(prediction_matches)
                if not cache.get("prediction_logged", False):
                    _log_prediction_positions(
                        account, log, positions, top_positions
                    )
                    target_rect = _log_target_prediction(
                        account,
                        log,
                        prediction_matches,
                        prediction_config,
                    )
                    if target_rect is not None:
                        context["target_prediction_rect"] = target_rect
                    cache["prediction_rects"] = prediction_rects
                    cache["prediction_positions"] = positions
                    cache["prediction_logged"] = True
                    target_prediction_logged = True
                last_prediction_positions = positions
            continue

        if state == "prediction_result":
            choice_match = observation["choice_match"]
            if choice_match is not None:
                x, y = click_match(device, choice_match)
                context["choice_clicked"] = True
                choice_label = (
                    "chon_du_doan1 (du_doan1)"
                    if context["choice_template"] == _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_CHON_DU_DOAN1
                    else "chon_du_doan2 (du_doan2)"
                )
                log(
                    f"[{account.display_name}] Đã nhận diện {choice_label} "
                    f"và click trung điểm tại ({x}, {y})."
                )
                continue

            tro_uy_match = observation["tro_uy_match"]
            if tro_uy_match is not None and not context.get("tro_uy_clicked", False):
                x, y = click_match(device, tro_uy_match)
                context["tro_uy_clicked"] = True
                log(
                    f"[{account.display_name}] Đã click tro_uy "
                    f"tại ({x}, {y}); tiếp tục polling để chờ xac_nhan_tro_uy."
                )
                continue

            xac_nhan_tro_uy_match = observation["xac_nhan_tro_uy_match"]
            if xac_nhan_tro_uy_match is not None:
                x, y = click_match(device, xac_nhan_tro_uy_match)
                log(
                    f"[{account.display_name}] Đã click xac_nhan_tro_uy "
                    f"tại ({x}, {y}); chuyển sang exiting."
                )
                state = "exiting"
                continue

            if observation["da_tro_uy_match"] is not None:
                log(
                    f"[{account.display_name}] Đã nhận diện da_tro_uy; "
                    "đã trợ uy từ trước, chuyển sang exiting."
                )
                state = "exiting"
                continue
            continue

        # Nhãn exiting chỉ nhận diện _EXIT_TEMPLATE_LABELS.
        exit_matches = observation["exit_matches"]
        if not exit_matches:
            log(
                f"[{account.display_name}] Không còn template thoát; "
                "kết thúc Tranh Bá Khu Vực - Dự đoán."
            )
            poller.finish(context, "success", "Đã xử lý xong trạng thái thoát")
            return True

        for template_name in (
            _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT_TRO_UY,
            _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT,
            _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_HOI_THANH,
        ):
            matched = exit_matches.get(template_name)
            if matched is None:
                continue
            x, y = click_match(device, matched)
            log(
                f"[{account.display_name}] Đã click "
                f"{_EXIT_TEMPLATE_LABELS[template_name]} tại ({x}, {y})."
            )
            break
