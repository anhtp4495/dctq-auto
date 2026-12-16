"""Điều phối Phúc lợi bằng poller và runner theo từng step."""

import logging

from dctq_auto.config.constants import (
    _STEP_DIEM_DANH,
    _STEP_QUOC_VAN,
    _STEP_TRUNG_THU_THUE,
)
from dctq_auto.config.step_registry import get_clone_step_registry
from dctq_auto.tasks.common.activity.perk.polling import create_pollers
from dctq_auto.tasks.common.activity.perk.polling.collect_tribute_poller import (
    CollectTributePoller,
)
from dctq_auto.tasks.common.activity.perk.polling.daily_check_in_poller import (
    DailyCheckInPoller,
)
from dctq_auto.tasks.common.activity.perk.polling.national_fortune_gift_poller import (
    NationalFortuneGiftPoller,
)
from dctq_auto.tasks.common.activity.perk.running import (
    CollectTributeRunner,
    DailyCheckInRunner,
    NationalFortuneGiftRunner,
)


_RUNNER_BY_STEP = {
    _STEP_DIEM_DANH: (DailyCheckInPoller, DailyCheckInRunner),
    _STEP_QUOC_VAN: (NationalFortuneGiftPoller, NationalFortuneGiftRunner),
    _STEP_TRUNG_THU_THUE: (CollectTributePoller, CollectTributeRunner),
}


def run(worker, account, steps, device, ocr_client, log, screenshot=None):
    """Mở Phúc lợi rồi chạy runner cho từng step được chọn.

    Các step chỉ bị xóa khỏi ``steps`` sau khi runner tương ứng thành công.
    """
    selected_steps = [
        step
        for step in (_STEP_QUOC_VAN, _STEP_DIEM_DANH, _STEP_TRUNG_THU_THUE)
        if step in steps
    ]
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
    collect_tribute_poller = None
    has_collect_tribute_step = _STEP_TRUNG_THU_THUE in selected_steps
    process_ids = getattr(worker, "_current_process_ids", None) or {}
    serial = (
        getattr(device, "_serial", None)
        or getattr(worker, "_serial", None)
        or "unknown-device"
    )
    poller_logger = logging.getLogger("dctq_auto.activity.perk")

    for step in selected_steps:
        label = get_clone_step_registry().get_label(step)
        poller_logger.log_format(
            logging.INFO, serial, account.display_name, label, "Bắt đầu"
        )
        process_id = process_ids.get(step)
        context["process_id"] = process_id
        poller_type, runner_type = _RUNNER_BY_STEP[step]
        pollers = create_pollers(step, context)
        if collect_tribute_poller is None and not has_collect_tribute_step:
            collect_tribute_poller = next(
                (
                    candidate for candidate in pollers
                    if isinstance(candidate, CollectTributePoller)
                ),
                None,
            )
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

    if collect_tribute_poller is not None and not has_collect_tribute_step:
        context["process_id"] = None
        tribute_label = "Trưng thu thuế"
        poller_logger.log_format(
            logging.INFO,
            serial,
            account.display_name,
            tribute_label,
            "Bắt đầu",
        )
        try:
            succeeded = CollectTributeRunner(collect_tribute_poller).run(context)
        except Exception as exc:
            poller_logger.log_format(
                logging.ERROR,
                serial,
                account.display_name,
                tribute_label,
                f"Kết thúc: failed - {exc}",
            )
        else:
            poller_logger.log_format(
                logging.INFO if succeeded else logging.ERROR,
                serial,
                account.display_name,
                tribute_label,
                f"Kết thúc: {'success' if succeeded else 'failed'}",
            )

    return steps
