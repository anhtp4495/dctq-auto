"""Điều phối task Cửa hàng thần bí theo mô hình polling/running."""

from dctq_auto.config.constants import _STEP_CUA_HANG_THAN_BI
from dctq_auto.config.step_registry import get_clone_step_registry
from dctq_auto.tasks.common.shop_new.shop_mystic.polling.mystic_shop_poller import (
    MysticShopPoller,
)
from dctq_auto.tasks.common.shop_new.shop_mystic.running.mystic_shop_runner import (
    MysticShopRunner,
)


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

    poller = MysticShopPoller()
    runner = MysticShopRunner(poller)
    process_ids = getattr(worker, "_current_process_ids", None) or {}
    context = {
        "worker": worker,
        "account": account,
        "device": device,
        "log": log,
        "label": get_clone_step_registry().get_label(_STEP_CUA_HANG_THAN_BI),
        "process_id": process_ids.get(_STEP_CUA_HANG_THAN_BI),
    }
    poller.start(context)
    runner.run(context)
    # Chưa xóa step: mới điều hướng tới cửa hàng, chưa có thao tác mua hoàn tất.
    return steps
