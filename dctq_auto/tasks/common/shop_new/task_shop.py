"""Điều phối các shop mới theo mô hình polling/running."""

import logging

from dctq_auto.config.constants import (
    _STEP_CUA_HANG_THAN_BI,
    _STEP_CUA_HANG_THAN_BINH,
)
from dctq_auto.config.step_registry import get_clone_step_registry
from dctq_auto.tasks.common.shop_new.polling import create_pollers
from dctq_auto.tasks.common.shop_new.running.divine_weapon_shop_runner import DivineWeaponShopRunner
from dctq_auto.tasks.common.shop_new.running.mystic_shop_runner import MysticShopRunner


_RUNNER_BY_STEP = {
    _STEP_CUA_HANG_THAN_BI: MysticShopRunner,
    _STEP_CUA_HANG_THAN_BINH: DivineWeaponShopRunner,
}


def run(
    worker, account, steps, device, ocr_client, log, screenshot=None,
    screen_lifecycle=None, screen_lifecycle_screen=None,
) -> list[str]:
    """Chạy lần lượt các shop mới được chọn."""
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
        "screen_lifecycle": screen_lifecycle,
        "screen_lifecycle_screen": screen_lifecycle_screen,
    }
    process_ids = getattr(worker, "_current_process_ids", None) or {}
    serial = (
        getattr(device, "_serial", None)
        or getattr(worker, "_serial", None)
        or "unknown-device"
    )
    poller_logger = logging.getLogger("dctq_auto.guild")
    pollers = create_pollers(context)

    for step in selected_steps:
        label = get_clone_step_registry().get_label(step)
        context["label"] = label
        context["step_id"] = step
        context["process_id"] = process_ids.get(step)
        poller = pollers.get(step)
        if poller is None:
            log(
                f"[{account.display_name}] Không tạo được poller cho "
                f"step {step}; giữ nguyên step."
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
            succeeded = _RUNNER_BY_STEP[step](poller).run(context)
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
