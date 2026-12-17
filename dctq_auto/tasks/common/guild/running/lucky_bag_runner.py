"""Runner nhận Túi phúc."""

import time

from dctq_auto.config.constants import (
    _STEP_QUAN_DOAN_TUI_PHUC,
    _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
)
from dctq_auto.config.button_positions import ButtonPositions
from dctq_auto.tasks.common.battle.battle_utils import click_match
from dctq_auto.vision.template_store import get_templates





_POLL_TIMEOUT_SECONDS = 60


def _observe_poller(poller, context, templates, template_names, state=None):
    """Poller uchun runner kontekstini tayyorlab, bitta observation oladi."""
    poller_context = {
        "worker": context["worker"],
        "account": context["account"],
        "device": context["device"],
        "log": context["log"],
        "label": poller.category_key,
        "process_id": getattr(context["worker"], "_current_process_ids", {}).get(
            poller.step_id
        ),
        "templates": templates,
        "template_names": template_names,
    }
    if state is not None:
        poller_context["state"] = state
    return poller.poll(poller_context)

def _update_process_info(context, current):
    """Cập nhật tiến độ nhận Túi phúc theo ba lượt nhận."""
    worker = context["worker"]
    process_id = getattr(worker, "_current_process_ids", {}).get(
        _STEP_QUAN_DOAN_TUI_PHUC
    )
    if process_id is None:
        return
    worker.UpdateProcessInfo(process_id=process_id, current=min(current, 3), total=3)


class LuckyBagRunner:
    def __init__(self, poller):
        self.poller = poller

    def run(self, context):
        account = context["account"]
        log = context["log"]
        state_by_template = self.poller.state_by_template
        template_names = tuple(
            name for name in state_by_template
            if state_by_template[name] != "guild_main"
        ) + tuple(
            name for name in state_by_template
            if state_by_template[name] == "guild_main"
        )
        templates = get_templates(template_names)
        deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS
        lucky_positions = [
            ButtonPositions().get("quan_doan.tui_phuc", "tuong"),
            ButtonPositions().get("quan_doan.tui_phuc", "truong_thanh"),
            ButtonPositions().get("quan_doan.tui_phuc", "knb"),
        ]
        lucky_closed = False

        while time.monotonic() < deadline:
            if not context["worker"]._wait_if_paused():
                log(f"[{account.display_name}] Tác vụ Túi phúc đã dừng theo yêu cầu.")
                return False

            observation = _observe_poller(self.poller, context, templates, template_names)
            if observation is None:
                return False

            state = observation["state"]
            match = observation.get("match")
            if state in {"already_received", "not_received"}:
                x, y = click_match(context["device"], match)
                log(f"[{account.display_name}] Mở Túi phúc tại ({x}, {y}).")
            elif state == "detail":
                try:
                    x, y = ButtonPositions().get("quan_doan.tui_phuc", "dong_man_hinh")
                    context["device"].shell(f"input tap {x} {y}")
                    log(f"[{account.display_name}] Đóng chi tiết Túi phúc tại ({x}, {y}).")
                except Exception as exc:
                    log(f"[{account.display_name}] Không đóng được chi tiết Túi phúc: {exc}")
                    return False
            elif state == "receive_screen":
                if lucky_positions:
                    x, y = lucky_positions.pop(0)
                    try:
                        context["device"].shell(f"input tap {x} {y}")
                        _update_process_info(context, 3 - len(lucky_positions))
                        log(
                            f"[{account.display_name}] Nhận Túi phúc "
                            f"({3 - len(lucky_positions)}/3) tại ({x}, {y})."
                        )
                    except Exception as exc:
                        log(f"[{account.display_name}] Không nhận được Túi phúc: {exc}")
                        return False
                else:
                    try:
                        x, y = ButtonPositions().get("quan_doan.tui_phuc", "dong_man_hinh")
                        context["device"].shell(f"input tap {x} {y}")
                        lucky_closed = True
                        template_names = tuple(
                            name for name in state_by_template
                            if state_by_template[name] == "guild_main"
                        )
                        templates = get_templates(template_names)
                        log(
                            f"[{account.display_name}] Đóng màn hình nhận Túi phúc "
                            f"tại ({x}, {y}); chờ màn hình chính Quân đoàn."
                        )
                    except Exception as exc:
                        log(f"[{account.display_name}] Không đóng được màn hình Túi phúc: {exc}")
                        return False
            elif state == "guild_main" and lucky_closed:
                return True

        log(
            f"[{account.display_name}] [Quân đoàn] [Túi phúc] "
            "Quá thời gian polling tối đa 3 phút; giữ nguyên step."
        )
        return False
