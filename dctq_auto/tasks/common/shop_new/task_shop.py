"""Điều phối task Cửa hàng thần bí theo mô hình polling/running."""

import logging

from dctq_auto.config.constants import _STEP_CUA_HANG_THAN_BI
from dctq_auto.config.step_registry import get_clone_step_registry
from dctq_auto.tasks.common.shop_new.polling import MysticShopPoller, create_pollers
from dctq_auto.tasks.common.shop_new.running.mystic_shop_runner import MysticShopRunner


def pre_shop_mystic(steps, log) -> bool:
    """Kiểm tra step Cửa hàng thần bí có được chọn hay không."""
    if _STEP_CUA_HANG_THAN_BI not in steps:
        return False
    log("Cửa hàng thần bí: step đã được chọn.")
    return True


def run(worker, account, steps, device, ocr_client, log, screenshot=None) -> list[str]:
    """Mở các tab của Cửa hàng thần bí; giữ step cho tới khi có quy tắc mua."""
    if not pre_shop_mystic(steps, log):
        return steps

    context = {
        "worker": worker,
        "account": account,
        "steps": steps,
        "device": device,
        "ocr_client": ocr_client,
        "log": log,
        "label": get_clone_step_registry().get_label(_STEP_CUA_HANG_THAN_BI),
    }
    process_ids = getattr(worker, "_current_process_ids", None) or {}
    context["process_id"] = process_ids.get(_STEP_CUA_HANG_THAN_BI)

    poller_logger = logging.getLogger("dctq_auto.guild")
    serial = (
        getattr(device, "_serial", None)
        or getattr(worker, "_serial", None)
        or "unknown-device"
    )
    pollers = create_pollers(context)
    poller = next(
        (candidate for candidate in pollers if isinstance(candidate, MysticShopPoller)),
        None,
    )
    if poller is None:
        log(
            f"[{account.display_name}] Không tạo được poller cho "
            f"step {_STEP_CUA_HANG_THAN_BI}; giữ nguyên step."
        )
        poller_logger.log_format(
            logging.ERROR,
            serial,
            account.display_name,
            context["label"],
            "Kết thúc: failed - không tạo được poller",
        )
        return steps

    try:
        poller.start(context)
        succeeded = MysticShopRunner(poller).run(context)
    except Exception as exc:
        poller_logger.log_format(
            logging.ERROR,
            serial,
            account.display_name,
            context["label"],
            f"Kết thúc: failed - {exc}",
        )
    else:
        poller_logger.log_format(
            logging.INFO if succeeded else logging.ERROR,
            serial,
            account.display_name,
            context["label"],
            f"Kết thúc: {'success' if succeeded else 'failed'}",
        )

    # Hiện chỉ điều hướng tới Tiệm thần bí, chưa cấu hình mua vật phẩm.
    return steps
