"""Điều phối các bước thuộc màn hình [Hoạt động]."""

from dctq_auto.config.constants import (
    _STEP_DIEM_DANH,
    _STEP_HOAT_DONG_PHUC_LOI_GIFFCODE,
    _STEP_QUOC_VAN,
    _STEP_TRUNG_THU_THUE,
)
from dctq_auto.tasks.common.activity import task_close_activity
from dctq_auto.tasks.common.activity.perk import task_perk


def run(worker, account, steps, device, ocr_client, log, screenshot=None):
    """Mở Hoạt động, chạy các bước được chọn, rồi đóng màn hình.

    Các bước thành công được loại khỏi danh sách steps tại chỗ. Bước thất bại
    và các bước chưa chạy được giữ lại để luồng Clone có thể thử lại.
    """
    activity_close_needed = False
    try:
        selected_perk_steps = {
            _STEP_DIEM_DANH,
            _STEP_QUOC_VAN,
            _STEP_TRUNG_THU_THUE,
            _STEP_HOAT_DONG_PHUC_LOI_GIFFCODE,
        }.intersection(steps)
        if not selected_perk_steps:
            return steps

        activity_close_needed = True
        task_perk.run(worker, account, steps, device, ocr_client, log)
    finally:
        if activity_close_needed:
            try:
                closed = task_close_activity.run(
                    worker, account, device, ocr_client, log
                )
                if not closed:
                    log(f"[{account.display_name}] Cảnh báo: chưa xác nhận đóng được màn hình [Hoạt động].")
            except Exception as exc:
                log(f"[{account.display_name}] Lỗi khi đóng màn hình [Hoạt động]: {exc}")

    return steps
