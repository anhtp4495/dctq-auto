"""Runner Anh hùng liệt truyện Quân đoàn."""

import logging
import time

from dctq_auto.config.constants import (
    _STEP_CHIEN_TRANH_QUOC_CHIEN,
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_MAN_HINH_CHINH,
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_LOI_VAO,
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_CHON_LIET_TRUYEN,
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_XAC_NHAN,
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_CHON_AI,
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_VUOT_AI,
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_NHAN_THUONG,
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_THOAT,
    _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
)
from dctq_auto.tasks.common.battle.battle_utils import click_match
from dctq_auto.tasks.common.war.state_war.battle.task_run_battle import (
    run as run_national_war_battle,
)


_POLL_TIMEOUT_SECONDS = 60


class HeroLegendRunner:
    """Điều phối entry, battle, reward và exiting."""

    def __init__(self, poller):
        self.poller = poller

    def _run_battle(self, context) -> bool:
        """Tái sử dụng cấu hình và luồng battle của Quốc chiến."""
        worker = context["worker"]
        original_process_ids = getattr(worker, "_current_process_ids", None)
        process_ids = dict(original_process_ids or {})
        process_id = context.get("process_id")
        if process_id is not None:
            process_ids[_STEP_CHIEN_TRANH_QUOC_CHIEN] = process_id
        worker._current_process_ids = process_ids

        try:
            return run_national_war_battle(
                worker,
                context["account"],
                context["device"],
                context.get("ocr_client"),
                context["log"],
            )
        finally:
            worker._current_process_ids = original_process_ids

    def run(self, context) -> bool:
        account = context["account"]
        log = context["log"]
        worker = context["worker"]
        device = context["device"]
        serial = (
            getattr(device, "_serial", None)
            or getattr(worker, "_serial", None)
            or "unknown-device"
        )
        poller_logger = logging.getLogger("dctq_auto.guild")
        context["state"] = "entry"
        deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS

        while True:
            if time.monotonic() >= deadline:
                poller_logger.log_format(
                    logging.ERROR,
                    serial,
                    account.display_name,
                    context["label"],
                    f"Kết thúc: failed - quá thời gian polling {_POLL_TIMEOUT_SECONDS} giây",
                )
                context["state"] = "exiting"
                deadline = float("inf")
                continue

            if not worker._wait_if_paused():
                log(
                    f"[{account.display_name}] [Quân đoàn] "
                    "Anh hùng liệt truyện đã dừng theo yêu cầu."
                )
                return False

            observation = self.poller.poll(context)
            if observation is None:
                return False

            current_state = context["state"]

            if current_state == "entry":
                main_screen = observation.get(
                    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_MAN_HINH_CHINH
                )
                if main_screen is not None:
                    context["state"] = "battle"
                else:
                    entry_templates = (
                        _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_LOI_VAO,
                        _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_CHON_LIET_TRUYEN,
                        _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_XAC_NHAN,
                    )
                    selected = next(
                        (
                            (name, observation[name])
                            for name in entry_templates
                            if observation.get(name) is not None
                        ),
                        None,
                    )
                    if selected is not None:
                        template_name, found = selected
                        x, y = click_match(device, found)
                        log(
                            f"[{account.display_name}] [Quân đoàn] "
                            f"[Anh hùng liệt truyện] Click {template_name.rsplit('/', 1)[-1]} "
                            f"tại ({x}, {y})."
                        )
                        continue

            elif current_state == "battle":
                chon_ai = observation.get(
                    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_CHON_AI
                )
                if chon_ai is not None:
                    x, y = click_match(device, chon_ai)
                    log(
                        f"[{account.display_name}] [Quân đoàn] "
                        f"[Anh hùng liệt truyện] Click chọn ải tại ({x}, {y})."
                    )
                    continue

                vuot_ai = observation.get(
                    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_VUOT_AI
                )
                if vuot_ai is not None:
                    x, y = click_match(device, vuot_ai)
                    log(
                        f"[{account.display_name}] [Quân đoàn] "
                        f"[Anh hùng liệt truyện] Click vượt ải tại ({x}, {y}); "
                        "bắt đầu battle."
                    )
                    if not self._run_battle(context):
                        log(
                            f"[{account.display_name}] [Quân đoàn] "
                            "Battle Anh hùng liệt truyện không hoàn thành."
                        )
                        return False
                    continue

                context["state"] = "reward"

            elif current_state == "reward":
                reward = observation.get(
                    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_NHAN_THUONG
                )
                if reward is not None:
                    x, y = click_match(device, reward)
                    log(
                        f"[{account.display_name}] [Quân đoàn] "
                        f"[Anh hùng liệt truyện] Click nhận thưởng tại ({x}, {y}); "
                        "chuyển sang exiting."
                    )
                    context["state"] = "exiting"

            elif current_state == "exiting":
                main_screen = observation.get(_TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH)
                if main_screen is not None:
                    self.poller.finish(context, "success", "Đã hoàn thành")
                    log(
                        f"[{account.display_name}] [Quân đoàn] "
                        "Anh hùng liệt truyện đã trở về màn hình chính Quân đoàn."
                    )
                    return True

                exit_match = observation.get(
                    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_THOAT
                )
                if exit_match is not None:
                    x, y = click_match(device, exit_match)
                    log(
                        f"[{account.display_name}] [Quân đoàn] "
                        f"[Anh hùng liệt truyện] Click thoát tại ({x}, {y})."
                    )

            else:
                raise ValueError(
                    f"State Anh hùng liệt truyện không hợp lệ: {current_state}"
                )

            if context["state"] != current_state:
                poller_logger.log_format(
                    logging.INFO,
                    serial,
                    account.display_name,
                    context["label"],
                    f"Chuyển state: {current_state} -> {context['state']}",
                )
