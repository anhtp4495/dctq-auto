"""Runner Cầu vận."""

import time

from dctq_auto.config.constants import (
    _TEMPLATE_QUAN_DOAN_CAU_VAN,
    _TEMPLATE_QUAN_DOAN_CO_THE_CAU_VAN,
    _TEMPLATE_QUAN_DOAN_HET_LUOT_CAU_VAN1,
    _TEMPLATE_QUAN_DOAN_HET_LUOT_CAU_VAN2,
    _TEMPLATE_QUAN_DOAN_THOAT_MAN_HINH_CAU_VAN,
    _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
)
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

def _handle_observation(observation, context, phase):
    """Xử lý observation Cầu vận và trả về trạng thái tiếp theo."""
    account = context["account"]
    log = context["log"]
    device = context["device"]
    state = observation["state"]
    match = observation.get("match")

    if state == "entry":
        x, y = click_match(device, match)
        log(f"[{account.display_name}] Mở lối vào Cầu vận tại ({x}, {y}).")
        # Template màn hình chính cùng xuất hiện với lối vào, chỉ bật sau click.
        template_names = (
            _TEMPLATE_QUAN_DOAN_CO_THE_CAU_VAN,
            _TEMPLATE_QUAN_DOAN_HET_LUOT_CAU_VAN1,
            _TEMPLATE_QUAN_DOAN_HET_LUOT_CAU_VAN2,
            _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
        )
        return "continue", phase, template_names, get_templates(template_names)

    if state == "can_bless":
        x, y = click_match(device, match)
        log(f"[{account.display_name}] Thực hiện Cầu vận tại ({x}, {y}).")
    elif state in {"no_turns_1", "no_turns_2"}:
        phase = "close"
        log(f"[{account.display_name}] Đã xác nhận Cầu vận hết lượt.")
        template_names = (
            _TEMPLATE_QUAN_DOAN_THOAT_MAN_HINH_CAU_VAN,
            _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
        )
        return "continue", phase, template_names, get_templates(template_names)
    elif state == "exit_blessing":
        x, y = click_match(device, match)
        log(f"[{account.display_name}] Thoát màn hình Cầu vận tại ({x}, {y}).")
        template_names = (_TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,)
        return "continue", phase, template_names, get_templates(template_names)
    elif state == "guild_main":
        log(
            f"[{account.display_name}] Đã xác nhận màn hình chính Quân đoàn; "
            "hoàn tất Cầu vận."
        )
        return "completed", phase, None, None

    return "continue", phase, None, None


class BlessingRunner:
    def __init__(self, poller):
        self.poller = poller

    def run(self, context):
        account = context["account"]
        log = context["log"]
        worker = context["worker"]
        phase = "run"
        template_names = (
            _TEMPLATE_QUAN_DOAN_CAU_VAN,
            _TEMPLATE_QUAN_DOAN_CO_THE_CAU_VAN,
            _TEMPLATE_QUAN_DOAN_HET_LUOT_CAU_VAN1,
            _TEMPLATE_QUAN_DOAN_HET_LUOT_CAU_VAN2,
        )
        templates = get_templates(template_names)
        deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS

        while time.monotonic() < deadline:
            if not worker._wait_if_paused():
                log(f"[{account.display_name}] Tác vụ Cầu vận đã dừng theo yêu cầu.")
                return False

            observation = _observe_poller(
                self.poller, context, templates, template_names
            )
            if observation is None:
                return False

            result, phase, next_template_names, next_templates = (
                _handle_observation(observation, context, phase)
            )
            if result == "completed":
                return True
            if next_template_names is not None:
                template_names = next_template_names
                templates = next_templates

        log(
            f"[{account.display_name}] [Quân đoàn] [Cầu vận] "
            "Quá thời gian polling tối đa 3 phút; giữ nguyên step."
        )
        return False
