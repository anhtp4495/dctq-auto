"""Runner nhận thưởng Boss Quân đoàn."""

import time

from dctq_auto.config.constants import _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH
from dctq_auto.config.button_positions import ButtonPositions
from dctq_auto.tasks.common.battle.battle_utils import click_match, swipe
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

def _handle_observation(
    observation,
    context,
    phase,
    boss_empty_swipes,
    boss_guild_main_swipes,
):
    """Xử lý observation Boss; Poller chỉ nhận diện trạng thái."""
    account = context["account"]
    device = context["device"]
    log = context["log"]
    state = observation["state"]
    match = observation.get("match")

    if state == "guild_boss_entry":
        x, y = click_match(device, match)
        phase = "boss_entered"
        boss_guild_main_swipes = 0
        log(f"[{account.display_name}] Click trung điểm lối vào Boss Quân đoàn tại ({x}, {y}).")
    elif state == "boss_main":
        try:
            start = ButtonPositions().get("quan_doan", "item_2")
            end = ButtonPositions().get("quan_doan", "item_1")
            swipe(device, start, end, account=account, log=log, duration_ms=500)
            log(f"[{account.display_name}] Vuốt danh sách Boss để tìm thưởng.")
        except Exception as exc:
            log(f"[{account.display_name}] Không vuốt được danh sách Boss: {exc}")
            return "failed", phase, boss_empty_swipes, boss_guild_main_swipes
    elif state == "guild_main":
        if phase in {"boss_entered", "close_boss", "verify_guild_main"}:
            log(
                f"[{account.display_name}] Đã xác nhận màn hình chính Quân đoàn "
                "sau khi vào Boss; hoàn tất nhận thưởng Boss."
            )
            return "completed", phase, boss_empty_swipes, boss_guild_main_swipes
        try:
            start = ButtonPositions().get("quan_doan", "item_2")
            end = ButtonPositions().get("quan_doan", "item_1")
            swipe(device, start, end, account=account, log=log, duration_ms=500)
            boss_guild_main_swipes += 1
            log(
                f"[{account.display_name}] Màn hình chính Quân đoàn xuất hiện trước khi kết thúc; "
                f"vuốt tìm lối vào Boss ({boss_guild_main_swipes}/2)."
            )
            if boss_guild_main_swipes >= 2:
                phase = "verify_guild_main"
                log(
                    f"[{account.display_name}] Đã vuốt 2 lần nhưng không tìm thấy "
                    "lối vào Boss; chuyển sang chờ xác nhận màn hình chính để kết thúc."
                )
        except Exception as exc:
            log(f"[{account.display_name}] Không vuốt được màn hình chính Quân đoàn: {exc}")
            return "failed", phase, boss_empty_swipes, boss_guild_main_swipes
    elif state == "reward_available_entry":
        x, y = click_match(device, match)
        log(f"[{account.display_name}] Mở lối nhận thưởng Boss tại ({x}, {y}).")
    elif state == "reward_entrance":
        x, y = click_match(device, match)
        log(f"[{account.display_name}] Mở màn hình nhận thưởng Boss tại ({x}, {y}).")
    elif state == "reward_screen":
        try:
            start = ButtonPositions().get("quan_doan", "boss_item_2")
            end = ButtonPositions().get("quan_doan", "boss_item_1")
            swipe(device, start, end, account=account, log=log, duration_ms=500)
            boss_empty_swipes += 1
            log(
                f"[{account.display_name}] Không thấy nút nhận thưởng; "
                f"vuốt danh sách thưởng Boss ({boss_empty_swipes}/2)."
            )
            if boss_empty_swipes >= 2:
                phase = "close_boss"
                log(
                    f"[{account.display_name}] Đã vuốt 2 lần liên tiếp không thấy "
                    "nút nhận thưởng; chuyển sang đóng màn hình nhận thưởng."
                )
        except Exception as exc:
            log(f"[{account.display_name}] Không vuốt được danh sách thưởng Boss: {exc}")
            return "failed", phase, boss_empty_swipes, boss_guild_main_swipes
    elif state == "ready_to_claim":
        log(f"[{account.display_name}] Đã vào màn hình chuẩn bị nhận thưởng Boss.")
    elif state == "claim_button":
        x, y = click_match(device, match)
        boss_empty_swipes = 0
        log(f"[{account.display_name}] Nhận thưởng Boss tại ({x}, {y}).")
    elif state == "exit_reward_screen":
        x, y = click_match(device, match)
        phase = "close_boss"
        log(f"[{account.display_name}] Đóng màn hình nhận thưởng Boss tại ({x}, {y}).")
    elif state == "exit_boss_screen":
        x, y = click_match(device, match)
        phase = "close_boss"
        log(f"[{account.display_name}] Thoát màn hình Boss tại ({x}, {y}).")

    return "continue", phase, boss_empty_swipes, boss_guild_main_swipes


class BossRewardRunner:
    def __init__(self, poller):
        self.poller = poller

    def run(self, context):
        account = context["account"]
        log = context["log"]
        state_by_template = self.poller.state_by_template
        template_names = tuple(
            name for name in state_by_template
            if state_by_template[name] not in {"guild_main", "boss_main"}
        ) + tuple(
            name for name in state_by_template
            if state_by_template[name] in {"boss_main", "guild_main"}
        )
        templates = get_templates(template_names)
        deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS
        phase = "run"
        boss_empty_swipes = 0
        boss_guild_main_swipes = 0

        while time.monotonic() < deadline:
            if not context["worker"]._wait_if_paused():
                log(f"[{account.display_name}] Tác vụ nhận thưởng Boss đã dừng theo yêu cầu.")
                return False

            observation = _observe_poller(self.poller, context, templates, template_names)
            if observation is None:
                return False

            result, phase, boss_empty_swipes, boss_guild_main_swipes = (
                _handle_observation(
                    observation,
                    context,
                    phase,
                    boss_empty_swipes,
                    boss_guild_main_swipes,
                )
            )
            state = observation["state"]
            if phase == "verify_guild_main":
                template_names = (_TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,)
                templates = get_templates(template_names)
            elif phase == "close_boss":
                if state == "reward_screen":
                    template_names = tuple(
                        name for name in state_by_template
                        if state_by_template[name] == "exit_reward_screen"
                    )
                elif state == "exit_reward_screen":
                    template_names = tuple(
                        name for name in state_by_template
                        if state_by_template[name] in {"exit_boss_screen", "guild_main"}
                    )
                elif state == "exit_boss_screen":
                    template_names = tuple(
                        name for name in state_by_template
                        if state_by_template[name] == "guild_main"
                    )
                templates = get_templates(template_names)

            if result == "completed":
                return True
            if result == "failed":
                return False

        log(
            f"[{account.display_name}] [Quân đoàn] [Boss] "
            "Quá thời gian polling tối đa 3 phút; giữ nguyên step."
        )
        return False
