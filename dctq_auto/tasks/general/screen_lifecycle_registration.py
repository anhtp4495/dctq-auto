"""Đăng ký vòng đời screen dựa trên các common task được chọn."""

import logging

from dctq_auto.logging_config import TRACE_LEVEL
from dctq_auto.tasks.common.screen_lifecycle import ScreenLifecycleManager
from dctq_auto.tasks.common.close_knowned_dialog import close_knowned_dialog
from dctq_auto.tasks.common.battle.battle_utils import screen_bgr


def _close_shop():
    """Placeholder: logic thoát SHOP sẽ được bổ sung sau."""
    logging.getLogger("dctq_auto.lifecycle").log(
        TRACE_LEVEL, "CLOSE_CALLBACK screen='shop' function='_close_shop' (placeholder)."
    )


def _close_guild():
    """Placeholder: logic thoát GUILD sẽ được bổ sung sau."""
    logging.getLogger("dctq_auto.lifecycle").log(
        TRACE_LEVEL, "CLOSE_CALLBACK screen='guild' function='_close_guild' (placeholder)."
    )


def _close_activity(worker, account, device, ocr_client, log):
    """Đóng các dialog của Hoạt động cho đến khi xác nhận đã đóng."""
    while not close_knowned_dialog(
        worker, account, device, ocr_client, log, screen_bgr(device)
    ):
        pass


def register_screen_lifecycle(common_tasks, steps, worker, account, device, ocr_client, log):
    """Tạo lifecycle và đăng ký screen theo các common task có step được chọn."""
    lifecycle = ScreenLifecycleManager()
    close_callbacks = {
        "shop": ("shop", _close_shop),
        "guild": ("guild", _close_guild),
        "activity": (
            "activity",
            lambda: _close_activity(worker, account, device, ocr_client, log),
        ),
    }

    selected_steps = set(steps)
    for _, task_runner, task_steps in common_tasks:
        screen_definition = close_callbacks.get(task_runner)
        if screen_definition is None:
            continue

        screen_name, close_callback = screen_definition
        selected_screen_steps = set(task_steps).intersection(selected_steps)
        if selected_screen_steps:
            lifecycle.register(
                screen_name, selected_screen_steps, close_callback
            )

    return lifecycle
