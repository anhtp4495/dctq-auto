"""Điều phối các tác vụ thuộc màn hình [Cửa hàng]."""

from dctq_auto.config.constants import (
    _STEP_CUA_HANG_THAN_BI,
    _STEP_CUA_HANG_THAN_BINH,
)
from dctq_auto.tasks.common.shop import task_close_shop, task_open_shop
from dctq_auto.tasks.common.shop.shop_war import task_shop_war
from dctq_auto.tasks.common.shop_new import task_shop


def _get_selected_shop_tasks(steps, log):
    selected = []
    if any(step in steps for step in (_STEP_CUA_HANG_THAN_BI, _STEP_CUA_HANG_THAN_BINH)):
        selected.append((task_shop, "Cửa hàng mới"))
    if task_shop_war.pre_shop_war(steps, log):
        selected.append((task_shop_war, "Shop Chiến Tranh"))
    return selected


def pre_shop(steps, log) -> bool:
    """Kiểm tra các shop con có step đã triển khai được chọn không."""
    return bool(_get_selected_shop_tasks(steps, log))


def run(
    worker, account, steps, device, ocr_client, log, screenshot=None,
    screen_lifecycle=None, screen_lifecycle_screen=None,
) -> list[str]:
    """Mở shop, chạy đúng các shop con được chọn, sau đó đóng giao diện."""
    selected_tasks = _get_selected_shop_tasks(steps, log)
    if not selected_tasks:
        return steps

    shop_opened = False
    try:
        if not task_open_shop.run(
            worker, account, device, ocr_client, log, screenshot=screenshot
        ):
            log(f"[{account.display_name}] Không mở được [Cửa hàng]; giữ nguyên step.")
            return steps
        shop_opened = True

        for task, task_name in selected_tasks:
            try:
                if task is task_shop:
                    steps = task.run(
                        worker, account, steps, device, ocr_client, log,
                        screenshot=None,
                        screen_lifecycle=screen_lifecycle,
                        screen_lifecycle_screen=screen_lifecycle_screen,
                    )
                else:
                    steps = task.run(
                        worker, account, steps, device, ocr_client, log, screenshot=None
                    )
            except Exception as exc:
                log(f"[{account.display_name}] {task_name} thất bại: {exc}")

        return steps
    finally:
        if shop_opened:
            try:
                closed = task_close_shop.run(worker, account, device, ocr_client, log)
                if not closed:
                    log(f"[{account.display_name}] Cảnh báo: chưa xác nhận thoát được [Cửa hàng].")
            except Exception as exc:
                log(f"[{account.display_name}] Lỗi khi đóng [Cửa hàng]: {exc}")
