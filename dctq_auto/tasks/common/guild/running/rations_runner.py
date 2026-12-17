"""Runner đóng góp Lương thảo."""

import time

from dctq_auto.config.constants import _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH
from dctq_auto.config.button_positions import ButtonPositions
from dctq_auto.tasks.common.battle.battle_utils import click_match
from dctq_auto.tasks.common.guild.polling.rations_poller import (
    _RUN_TEMPLATES,
    _CLOSE_TEMPLATES,
)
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

def _handle_observation(observation, context, phase):
    """Xử lý observation Lương thảo; Poller chỉ nhận diện, Runner thao tác."""
    state = observation["state"]
    account = context["account"]
    log = context["log"]

    if phase == "run":
        if state == "not_donated":
            x, y = click_match(context["device"], observation["match"])
            log(
                f"[{account.display_name}] [Quân đoàn] [Lương thảo] "
                f"Click nút đóng góp Lương thảo tại ({x}, {y})."
            )
            return "contribution_handled"
        if state == "donated":
            log(f"[{account.display_name}] Đã xác nhận đóng góp Lương thảo.")
            return "success"
        if state == "donation_screen":
            x, y = ButtonPositions().get("quan_doan.luong_thao", "dong_gop")
            context["device"].shell(f"input tap {x} {y}")
            log(
                f"[{account.display_name}] [Quân đoàn] [Lương thảo] "
                f"Thực hiện đóng góp Lương thảo tại ({x}, {y})."
            )
        elif state in {"stop_quickly", "confirm_stop_quickly"}:
            x, y = click_match(context["device"], observation["match"])
            label = "nút Dùng nhanh" if state == "stop_quickly" else "nút xác nhận Dùng nhanh"
            log(
                f"[{account.display_name}] [Quân đoàn] [Lương thảo] "
                f"Click {label} tại ({x}, {y})."
            )
        elif state in {"buy_rations", "close_donation_screen"}:
            if state == "buy_rations":
                log(
                    f"[{account.display_name}] Xuất hiện thông báo lấy thêm "
                    "Lương thảo bằng KNB; bỏ qua thao tác Dùng nhanh."
                )
            return "success"
        else:
            log(
                f"[{account.display_name}] [Quân đoàn] [Lương thảo] "
                f"Chưa nhận diện được trạng thái đóng góp ({state})."
            )
        return "continue"

    if state == "guild_main":
        log(
            f"[{account.display_name}] Đã xác nhận đóng màn hình đóng góp "
            "và trở về màn hình chính Quân đoàn."
        )
        return "completed"
    if state == "close_donation_screen":
        x, y = click_match(context["device"], observation["match"])
        log(
            f"[{account.display_name}] [Quân đoàn] [Lương thảo] "
            f"Click nút đóng màn hình đóng góp tại ({x}, {y})."
        )
    else:
        log(
            f"[{account.display_name}] [Quân đoàn] [Lương thảo] "
            f"Chưa thấy màn hình chính hoặc nút đóng ({state})."
        )
    return "continue"


class RationsRunner:
    def __init__(self, poller):
        self.poller = poller

    def run(self, context):
        account = context["account"]
        log = context["log"]
        phase = "run"
        contribution_handled = False
        template_names = _RUN_TEMPLATES
        templates = get_templates(template_names)
        deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS

        while time.monotonic() < deadline:
            if not context["worker"]._wait_if_paused():
                log(f"[{account.display_name}] Đóng góp Lương thảo đã dừng theo yêu cầu.")
                return False

            observation = _observe_poller(self.poller, context, templates, template_names)
            if observation is None:
                return False

            result = _handle_observation(observation, context, phase)
            if result == "contribution_handled":
                if not contribution_handled:
                    contribution_handled = True
                    template_names = (*_RUN_TEMPLATES, _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH)
                    templates = get_templates(template_names)
            elif result == "success":
                if observation["state"] == "donated":
                    contribution_handled = True
                phase = "close"
                template_names = (
                    _CLOSE_TEMPLATES if contribution_handled else _CLOSE_TEMPLATES[:-1]
                )
                templates = get_templates(template_names)
            elif result == "completed":
                log(f"[{account.display_name}] Hoàn tất tác vụ đóng góp Lương thảo.")
                return True

        log(
            f"[{account.display_name}] [Quân đoàn] [Lương thảo] "
            "Quá thời gian polling tối đa 3 phút; giữ nguyên step."
        )
        return False
