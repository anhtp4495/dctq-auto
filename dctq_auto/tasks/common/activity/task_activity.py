"""Điều phối các bước thuộc màn hình [Hoạt động]."""

import logging

from dctq_auto.config.constants import (
    _STEP_DIEM_DANH,
    _STEP_HOAT_DONG_PHUC_LOI_GIFFCODE,
    _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG,
    _STEP_NGAY_LE_NOI_DUONG_ONG_NUOC,
    _STEP_QUOC_VAN,
    _STEP_TRUNG_THU_THUE,
)
from dctq_auto.config.step_registry import get_clone_step_registry
from dctq_auto.tasks.common import close_knowned_dialog
from dctq_auto.tasks.common.battle.battle_utils import screen_bgr
from dctq_auto.tasks.common.activity.event.polling import create_poller
from dctq_auto.tasks.common.activity.event.polling.lights_out_poller import (
    LightsOutPoller,
)
from dctq_auto.tasks.common.activity.event.polling.pipe_puzzle_poller import (
    PipePuzzlePoller,
)
from dctq_auto.tasks.common.activity.event.running.lights_out_runner import (
    LightsOutRunner,
)
from dctq_auto.tasks.common.activity.event.running.pipe_puzzle_runner import (
    PipePuzzleRunner,
)
from dctq_auto.tasks.common.activity.perk import task_perk


_RUNNER_BY_STEP = {
    _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG: (LightsOutPoller, LightsOutRunner),
    _STEP_NGAY_LE_NOI_DUONG_ONG_NUOC: (PipePuzzlePoller, PipePuzzleRunner),
}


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
    selected_event_steps = [
        step for step in _RUNNER_BY_STEP if step in steps
    ]
    if not selected_perk_steps and not selected_event_steps:
        return steps

    try:
        if selected_perk_steps:
            task_perk.run(worker, account, steps, device, ocr_client, log)

        context = {
            "worker": worker,
            "account": account,
            "steps": steps,
            "device": device,
            "ocr_client": ocr_client,
            "log": log,
            "screenshot": screenshot,
        }
        process_ids = getattr(worker, "_current_process_ids", None) or {}
        serial = (
            getattr(device, "_serial", None)
            or getattr(worker, "_serial", None)
            or "unknown-device"
        )
        poller_logger = logging.getLogger("dctq_auto.activity.event")

        for step in selected_event_steps:
            label = get_clone_step_registry().get_label(step)
            step_context = {
                **context,
                "label": label,
                "step_id": step,
                "process_id": process_ids.get(step),
            }
            poller_type, runner_type = _RUNNER_BY_STEP[step]
            poller = create_poller(step, step_context)
            if poller is None or not isinstance(poller, poller_type):
                log(
                    f"[{account.display_name}] Không tạo được poller cho step {step}; "
                    "giữ nguyên step."
                )
                poller_logger.log_format(
                    logging.ERROR, serial, account.display_name, label,
                    "Kết thúc: failed - không tạo được poller",
                )
                continue

            succeeded = False
            try:
                poller.start(step_context)
                succeeded = runner_type(poller).run(step_context)
            except Exception as exc:
                poller_logger.log_format(
                    logging.ERROR, serial, account.display_name, label,
                    f"Kết thúc: failed - {exc}",
                )
            else:
                poller_logger.log_format(
                    logging.INFO if succeeded else logging.ERROR,
                    serial, account.display_name, label,
                    f"Kết thúc: {'success' if succeeded else 'failed'}",
                )

            if succeeded and step in steps:
                steps.remove(step)
    finally:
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
