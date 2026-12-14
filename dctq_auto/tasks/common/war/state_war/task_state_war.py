"""Điều phối mở, polling và thoát Quốc chiến."""

from dctq_auto.config.constants import _STEP_CLONE_CHIEN_TRANH_QUOC_CHIEN
from . import task_run_state_war


def run(worker, account, steps: list[str], device, log) -> list[str]:
    """Chạy Quốc chiến và luôn gỡ step sau khi xử lý."""
    if _STEP_CLONE_CHIEN_TRANH_QUOC_CHIEN not in steps:
        return steps

    success = False
    try:
        if task_run_state_war.open_state_war(worker, account, device, log):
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
