"""Chạy Poller và Runner cho các step thuộc Sự kiện."""

import logging

from dctq_auto.config.step_registry import get_clone_step_registry
from dctq_auto.config.constants import (
    _STEP_SU_KIEN_NOEL_NHIEM_VU_HANG_NGAY,
    _STEP_SU_KIEN_SA_BAN_DIEN_VO,
    _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG,
)
from dctq_auto.tasks.common.events.polling import (
    MilitaryTerrainModelPoller,
    NoelDailyMissionPoller,
    LightsOutPoller,
    create_pollers,
)
from dctq_auto.tasks.common.events.running import (
    MilitaryTerrainModelRunner,
    NoelDailyMissionRunner,
    LightsOutRunner,
)


_RUNNER_BY_STEP = {
    _STEP_SU_KIEN_SA_BAN_DIEN_VO: (
        MilitaryTerrainModelPoller,
        MilitaryTerrainModelRunner,
    ),
    _STEP_SU_KIEN_NOEL_NHIEM_VU_HANG_NGAY: (
        NoelDailyMissionPoller,
        NoelDailyMissionRunner,
    ),
    _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG: (
        LightsOutPoller,
        LightsOutRunner,
    ),
}


def run(worker, account, steps, device, ocr_client, log) -> list[str]:
    """Chạy runner cho từng step Sự kiện được chọn.

    Các step chỉ bị xóa khỏi ``steps`` sau khi runner tương ứng thành công.
    """
    selected_steps = [step for step in _RUNNER_BY_STEP if step in steps]
    if not selected_steps:
        return steps

    context = {
        "worker": worker,
        "account": account,
        "steps": steps,
        "device": device,
        "ocr_client": ocr_client,
        "log": log,
    }
    process_ids = getattr(worker, "_current_process_ids", None) or {}
    serial = (
        getattr(device, "_serial", None)
        or getattr(worker, "_serial", None)
        or "unknown-device"
    )
    poller_logger = logging.getLogger("dctq_auto.guild")

    for step in selected_steps:
        label = get_clone_step_registry().get_label(step)
        context["label"] = label
        context["process_id"] = process_ids.get(step)
        poller_type, runner_type = _RUNNER_BY_STEP[step]
        pollers = create_pollers(context)
        poller = next(
            (candidate for candidate in pollers if isinstance(candidate, poller_type)),
            None,
        )
        if poller is None:
            log(
                f"[{account.display_name}] Không tạo được poller cho step {step}; "
                "giữ nguyên step."
            )
            poller_logger.log_format(
                logging.ERROR,
                serial,
                account.display_name,
                label,
                "Kết thúc: failed - không tạo được poller",
            )
            continue

        succeeded = False
        try:
            poller.start(context)
            succeeded = runner_type(poller).run(context)
        except Exception as exc:
            poller_logger.log_format(
                logging.ERROR,
                serial,
                account.display_name,
                label,
                f"Kết thúc: failed - {exc}",
            )
        else:
            poller_logger.log_format(
                logging.INFO if succeeded else logging.ERROR,
                serial,
                account.display_name,
                label,
                f"Kết thúc: {'success' if succeeded else 'failed'}",
            )

        if succeeded and step in steps:
            steps.remove(step)

    return steps
