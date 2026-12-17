"""Runner đóng góp KNB."""

import time

from dctq_auto.config.constants import _STEP_QUAN_DOAN_DONG_GOP_KNB
from dctq_auto.tasks.common.battle.battle_utils import click_match
from dctq_auto.tasks.common.guild.polling.knb_poller import (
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

def _update_process_info(context, current):
    """Cập nhật tiến độ đóng góp KNB theo hai mốc 10 và 20 KNB."""
    worker = context["worker"]
    process_id = getattr(worker, "_current_process_ids", {}).get(
        _STEP_QUAN_DOAN_DONG_GOP_KNB
    )
    if process_id is None:
        return
    worker.UpdateProcessInfo(process_id=process_id, current=min(current, 2), total=2)


class KnbRunner:
    def __init__(self, poller):
        self.poller = poller

    def run(self, context):
        account = context["account"]
        log = context["log"]
        donation_counts = {"donate_10": 0, "donate_20": 0}
        template_names = _RUN_TEMPLATES
        templates = get_templates(template_names)
        deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS

        while time.monotonic() < deadline:
            if not context["worker"]._wait_if_paused():
                log(f"[{account.display_name}] Đóng góp KNB đã dừng theo yêu cầu.")
                return False

            observation = _observe_poller(self.poller, context, templates, template_names)
            if observation is None:
                return False

            state = observation["state"]
            if state == "entry":
                x, y = click_match(context["device"], observation["match"])
                log(
                    f"[{account.display_name}] [Quân đoàn] [KNB] "
                    f"Click trung tâm nút đóng góp KNB tại ({x}, {y})."
                )
            elif state in {"donate_10", "donate_20"}:
                count = donation_counts[state]
                level = 10 if state == "donate_10" else 20
                if count >= 3:
                    template_names = _CLOSE_TEMPLATES
                    templates = get_templates(template_names)
                    log(
                        f"[{account.display_name}] [Quân đoàn] [KNB] "
                        f"Mức {level} KNB đã đủ 3 lần; chuyển sang tìm nút đóng màn hình."
                    )
                else:
                    x, y = click_match(context["device"], observation["match"])
                    donation_counts[state] += 1
                    count = donation_counts[state]
                    log(
                        f"[{account.display_name}] [Quân đoàn] [KNB] "
                        f"Click mức {level} KNB tại ({x}, {y}); lần {count}/3."
                    )
                    if count == 3:
                        _update_process_info(
                            context,
                            sum(value >= 3 for value in donation_counts.values()),
                        )
            elif state == "close_donation_screen":
                x, y = click_match(context["device"], observation["match"])
                log(
                    f"[{account.display_name}] [Quân đoàn] [KNB] "
                    f"Click trung tâm nút đóng màn hình đóng góp tại ({x}, {y})."
                )
                template_names = _CLOSE_TEMPLATES
                templates = get_templates(template_names)
            elif state == "insufficient_conditions":
                log(
                    f"[{account.display_name}] Không đủ điều kiện đóng góp KNB; "
                    "hoàn tất tác vụ."
                )
                return True
            elif state == "guild_main":
                log(
                    f"[{account.display_name}] Đã xác nhận màn hình chính Quân đoàn; "
                    "hoàn tất đóng góp KNB."
                )
                return True
            else:
                log(
                    f"[{account.display_name}] [Quân đoàn] [KNB] "
                    f"Chưa nhận diện được trạng thái đóng góp ({state})."
                )

        log(
            f"[{account.display_name}] [Quân đoàn] [KNB] "
            "Quá thời gian polling tối đa 3 phút; giữ nguyên step."
        )
        return False
