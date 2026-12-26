"""Điều phối các tác vụ thuộc màn hình [Cửa hàng]."""

from dctq_auto.tasks.common.shop import task_close_shop, task_open_shop
from dctq_auto.tasks.common.shop.shop_war import task_shop_war
from dctq_auto.tasks.common.shop_new.shop_mystic import task_shop_mystic


_SHOP_TASKS = (
    (task_shop_mystic, "Cửa hàng thần bí", task_shop_mystic.pre_shop_mystic),
    (task_shop_war, "Shop Chiến Tranh", task_shop_war.pre_shop_war),
)


def _get_selected_shop_tasks(steps, log):
    return [
        (task, task_name)
        for task, task_name, predicate in _SHOP_TASKS
        if predicate(steps, log)
    ]


def pre_shop(steps, log) -> bool:
    """Kiểm tra các shop con có step đã triển khai được chọn không."""
    return bool(_get_selected_shop_tasks(steps, log))


def run(worker, account, steps, device, ocr_client, log, screenshot=None) -> list[str]:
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
