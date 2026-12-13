"""Điều phối vòng đời tác vụ Tranh Bá Khu Vực - Dự đoán."""

from dctq_auto.config.constants import (
    _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_DU_DOAN,
)
from . import task_run_regional_ranked_battle_prediction


def pre_regional_ranked_battle_prediction(steps, log) -> bool:
    """Kiểm tra step Tranh Bá Khu Vực - Dự đoán có được chọn hay không."""
    if _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_DU_DOAN not in steps:
        return False
    log("Tranh Bá Khu Vực - Dự đoán: bắt đầu tác vụ.")
    return True


def open_regional_ranked_battle_prediction(worker, account, device, log) -> bool:
    """Mở màn hình Tranh Bá Khu Vực; sẽ bổ sung khi có template."""
    log(
        f"[{account.display_name}] Chưa triển khai điều hướng "
        "Tranh Bá Khu Vực - Dự đoán."
    )
    return True


def run_regional_ranked_battle_prediction(
    worker, account, device, log
) -> bool:
    """Chạy nghiệp vụ dự đoán thông qua poller."""
    return task_run_regional_ranked_battle_prediction.run(
        worker, account, device, log
    )


def post_regional_ranked_battle_prediction(steps, log) -> list[str]:
    """Giữ nguyên step cho đến khi nghiệp vụ dự đoán được triển khai."""
    log("Tranh Bá Khu Vực - Dự đoán chưa hoàn tất; giữ nguyên step.")
    return steps


def run(worker, account, steps: list[str], device, log) -> list[str]:
    """Điều phối pre, open, run và post của tác vụ dự đoán."""
    if not pre_regional_ranked_battle_prediction(steps, log):
        return steps

    try:
        if open_regional_ranked_battle_prediction(worker, account, device, log):
            run_regional_ranked_battle_prediction(worker, account, device, log)
    finally:
        post_regional_ranked_battle_prediction(steps, log)

    return steps
