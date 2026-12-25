"""Điều phối các bước thuộc màn hình [Hoạt động]."""

import logging

from dctq_auto.config.constants import (
    _STEP_DIEM_DANH,
    _STEP_HOAT_DONG_PHUC_LOI_GIFFCODE,
    _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG,
    _STEP_QUOC_VAN,
    _STEP_TRUNG_THU_THUE,
)
from dctq_auto.config.step_registry import get_clone_step_registry
from dctq_auto.tasks.common import close_knowned_dialog
from dctq_auto.tasks.common.battle.battle_utils import screen_bgr
from dctq_auto.tasks.common.activity.event.polling import create_poller
from dctq_auto.tasks.common.activity.event.running.lights_out_runner import (
    LightsOutRunner,
)
from dctq_auto.tasks.common.activity.perk import task_perk


def run(worker, account, steps, device, ocr_client, log, screenshot=None):
    """Mở Hoạt động, chạy các bước được chọn, rồi đóng màn hình.

    Các bước thành công được loại khỏi danh sách steps tại chỗ. Bước thất bại
    và các bước chưa chạy được giữ lại để luồng Clone có thể thử lại.
    """
    selected_perk_steps = {
        _STEP_DIEM_DANH,
        _STEP_QUOC_VAN,
        _STEP_TRUNG_THU_THUE,
        _STEP_HOAT_DONG_PHUC_LOI_GIFFCODE,
    }.intersection(steps)
    selected_event = _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG in steps
    if not selected_perk_steps and not selected_event:
        return steps

    activity_close_needed = True
    try:
        if selected_perk_steps:
            task_perk.run(worker, account, steps, device, ocr_client, log)

        if selected_event:
            context = {
                "worker": worker,
                "account": account,
                "steps": steps,
                "device": device,
                "ocr_client": ocr_client,
                "log": log,
            }
            process_ids = getattr(worker, "_current_process_ids", None) or {}
            context["process_id"] = process_ids.get(
                _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG
            )
            label = get_clone_step_registry().get_label(
                _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG
            )
            context["label"] = label

            poller_logger = logging.getLogger("dctq_auto.activity.event")
            poller = create_poller(
                _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG, context
            )
            if poller is None:
                log(
                    f"[{account.display_name}] Không tạo được poller cho step "
                    f"{_STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG}; giữ nguyên step."
                )
            else:
                succeeded = False
                try:
                    poller.start(context)
                    succeeded = LightsOutRunner(poller).run(context)
                except Exception as exc:
                    poller_logger.log_format(
                        logging.ERROR,
                        getattr(device, "_serial", None)
                        or getattr(worker, "_serial", None)
                        or "unknown-device",
                        account.display_name,
                        label,
                        f"Kết thúc: failed - {exc}",
                    )
                else:
                    poller_logger.log_format(
                        logging.INFO if succeeded else logging.ERROR,
                        getattr(device, "_serial", None)
                        or getattr(worker, "_serial", None)
                        or "unknown-device",
                        account.display_name,
                        label,
                        f"Kết thúc: {'success' if succeeded else 'failed'}",
                    )

                if succeeded and _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG in steps:
                    steps.remove(_STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG)
    finally:
        if activity_close_needed:
            try:
                closed = close_knowned_dialog.close_knowned_dialog(
                    worker,
                    account,
                    device,
                    ocr_client,
                    log,
                    screen_bgr(device),
                )
                if not closed:
                    log(f"[{account.display_name}] Cảnh báo: chưa xác nhận đóng được màn hình [Hoạt động].")
            except Exception as exc:
                log(f"[{account.display_name}] Lỗi khi đóng màn hình [Hoạt động]: {exc}")

    return steps
