"""Điều phối các tác vụ sự kiện dùng chung."""

from dctq_auto.config.constants import (
    _STEP_SU_KIEN_SA_BAN_DIEN_VO,
    _STEP_SU_KIEN_TANG_QUA_HANG_NGAY,
)
from dctq_auto.tasks.common.events import task_run_event
from dctq_auto.tasks.common.events.polling import create_poller
from dctq_auto.tasks.common.events.running import DailyGiftRunner


_EVENT_RUNNERS = {
    _STEP_SU_KIEN_SA_BAN_DIEN_VO: task_run_event.run,
}


def run(worker, account, steps, device, ocr_client, log) -> list[str]:
    """Chạy các sự kiện đã được chọn và chỉ loại step khi hoàn tất thành công."""
    for step in (_STEP_SU_KIEN_SA_BAN_DIEN_VO, _STEP_SU_KIEN_TANG_QUA_HANG_NGAY):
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
        context["label"] = label
        log(f"[{account.display_name}] Bắt đầu task Sự kiện - {label}.")
        try:
            poller = create_poller(step, context)
            if step == _STEP_SU_KIEN_TANG_QUA_HANG_NGAY:
                poller.start(context)
                completed = DailyGiftRunner(poller).run(context)
            else:
                completed = _EVENT_RUNNERS[step](
                    worker, account, device, log, poller
                )
        except Exception as exc:
            log(f"[{account.display_name}] [{label}] Task phát sinh lỗi: {exc}")
            continue

        if completed:
            steps.remove(step)
            log(f"[{account.display_name}] [{label}] Đã hoàn thành task.")
        else:
            log(f"[{account.display_name}] [{label}] Chưa hoàn tất; giữ nguyên step.")

    return steps
