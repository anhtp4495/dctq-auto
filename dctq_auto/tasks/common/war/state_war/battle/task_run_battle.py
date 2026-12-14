"""Tái sử dụng bộ điều phối trận đấu cho state battle của Quốc chiến."""

from __future__ import annotations

from pathlib import Path
from dctq_auto.config.constants import (
    _STEP_CLONE_CHIEN_TRANH_QUOC_CHIEN,
    _STEP_QUAN_SU_GIAO_TRANH,
)
from dctq_auto.tasks.common.battle.battle_config import BattleConfig
from dctq_auto.tasks.common.battle import run_battle, task_open_battle


_BATTLE_COUNT = 1
_TIME_LIMIT_SECONDS = 120
_STRATEGY_PATH = (
    Path(__file__).resolve().parents[3]
    / "battle"
    / "battle_strategies"
    / "ranked"
    / "pincer_battle_danh_sach1.json"
)


def run(worker, account, device, ocr_client, log) -> bool:
    """Chạy một trận Quốc chiến bằng chiến thuật Gọng kìm trong tối đa 2 phút.

    Mở trận bằng task_open_battle trước, sau đó tái sử dụng bộ điều phối
    trận đấu; không chạy pre_battle, task_close_battle hoặc post_battle.
    """
    original_config = worker._config
    original_process_ids = worker._current_process_ids
    original_strategy_group = getattr(
        worker, "_battle_hero_position_group", None
    )
    had_strategy_group = hasattr(worker, "_battle_hero_position_group")
    original_completed_count = getattr(
        worker, "_battle_completed_count", None
    )
    had_completed_count = hasattr(worker, "_battle_completed_count")

    try:
        # Cấu hình riêng cho Quốc chiến, không làm thay đổi cấu hình Giao Tranh
        # mà người dùng đã thiết lập cho các tác vụ khác.
        battle_config = dict(original_config)
        battle_config["battle_config"] = BattleConfig(
            battle_count=_BATTLE_COUNT - 1,
            mode="time_limit",
            time_limit_seconds=_TIME_LIMIT_SECONDS,
            refill=False,
        )
        battle_config["battle_strategy_path"] = str(_STRATEGY_PATH)
        worker._config = battle_config

        # run_battle dùng process ID của Giao Tranh để cập nhật tiến trình.
        # Ánh xạ tạm sang process ID của bước Quốc chiến hiện tại.
        process_ids = dict(original_process_ids or {})
        war_process_id = process_ids.get(
            _STEP_CLONE_CHIEN_TRANH_QUOC_CHIEN
        )
        if war_process_id is not None:
            process_ids[_STEP_QUAN_SU_GIAO_TRANH] = war_process_id
        worker._current_process_ids = process_ids

        # Mở trận theo đúng luồng Giao Tranh: chụp màn hình hiện tại,
        # detect_group nếu thấy nút Xuất chiến và click để vào trận.
        if not task_open_battle.run(worker, account, device, ocr_client, log):
            log(
                f"[{account.display_name}] Không mở được trận Quốc chiến; "
                "dừng battle runner."
            )
            return False

        # Giữ nguyên _battle_hero_position_group do detect_group thiết lập.
        worker._battle_completed_count = 0

        log(
            f"[{account.display_name}] Bắt đầu battle Quốc chiến: "
            f"{_BATTLE_COUNT} trận, giới hạn {_TIME_LIMIT_SECONDS} giây, "
            "chiến thuật Gọng kìm."
        )
        return run_battle.run(worker, account, device, ocr_client, log)
    except Exception as exc:
        log(
            f"[{account.display_name}] Chạy battle Quốc chiến phát sinh lỗi: "
            f"{exc}"
        )
        return False
    finally:
        worker._config = original_config
        worker._current_process_ids = original_process_ids

        if had_strategy_group:
            worker._battle_hero_position_group = original_strategy_group
        else:
            delattr(worker, "_battle_hero_position_group")

        if had_completed_count:
            worker._battle_completed_count = original_completed_count
        else:
            delattr(worker, "_battle_completed_count")
