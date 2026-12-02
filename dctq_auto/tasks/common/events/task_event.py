"""Điều phối các tác vụ sự kiện dùng chung."""

from dctq_auto.config.constants import _STEP_SU_KIEN_SA_BAN_DIEN_VO
from dctq_auto.tasks.common.events import task_run_event
from dctq_auto.tasks.common.events.polling import create_poller


def run(worker, account, steps, device, ocr_client, log) -> list[str]:
    """Chạy sự kiện đã được chọn và chỉ loại step khi hoàn tất thành công."""
    if _STEP_SU_KIEN_SA_BAN_DIEN_VO not in steps:
        return steps

    step = _STEP_SU_KIEN_SA_BAN_DIEN_VO
    context = {
        "worker": worker,
        "account": account,
        "device": device,
        "log": log,
    }

    log(f"[{account.display_name}] Bắt đầu task Sự kiện - Sa bàn diễn võ.")
    try:
        poller = create_poller(step, context)
        completed = task_run_event.run(worker, account, device, log, poller)
    except Exception as exc:
        log(f"[{account.display_name}] [Sa bàn diễn võ] Task phát sinh lỗi: {exc}")
        return steps

    if completed:
        steps.remove(step)
        log(f"[{account.display_name}] [Sa bàn diễn võ] Đã hoàn thành task.")
    else:
        log(f"[{account.display_name}] [Sa bàn diễn võ] Chưa hoàn tất; giữ nguyên step.")
    return steps
