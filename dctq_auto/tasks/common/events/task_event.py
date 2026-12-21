"""Điều phối các tác vụ sự kiện dùng chung."""

from dctq_auto.config.constants import (
    _STEP_SU_KIEN_SA_BAN_DIEN_VO,
    _STEP_SU_KIEN_TANG_QUA_HANG_NGAY,
)
from dctq_auto.tasks.common.events import task_run_event, task_run_daily_gift
from dctq_auto.tasks.common.events.polling import create_poller


_EVENT_RUNNERS = {
    _STEP_SU_KIEN_SA_BAN_DIEN_VO: task_run_event.run,
    _STEP_SU_KIEN_TANG_QUA_HANG_NGAY: task_run_daily_gift.run,
}


def run(worker, account, steps, device, ocr_client, log) -> list[str]:
    """Chạy các sự kiện đã được chọn và chỉ loại step khi hoàn tất thành công."""
    for step, runner in _EVENT_RUNNERS.items():
        if step not in steps:
            continue

        context = {
            "worker": worker,
            "account": account,
            "device": device,
            "log": log,
        }
        label = (
            "Sa bàn diễn võ"
            if step == _STEP_SU_KIEN_SA_BAN_DIEN_VO
            else "Tặng quà hằng ngày"
        )
        log(f"[{account.display_name}] Bắt đầu task Sự kiện - {label}.")
        try:
            poller = create_poller(step, context)
            completed = runner(worker, account, device, log, poller)
        except Exception as exc:
            log(f"[{account.display_name}] [{label}] Task phát sinh lỗi: {exc}")
            continue

        if completed:
            steps.remove(step)
            log(f"[{account.display_name}] [{label}] Đã hoàn thành task.")
        else:
            log(f"[{account.display_name}] [{label}] Chưa hoàn tất; giữ nguyên step.")

    return steps
