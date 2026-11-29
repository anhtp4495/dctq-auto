"""Xử lý các ô Trưởng Thành đã được phân loại."""

import time

from dctq_auto.tasks.common.battle.battle_utils import click_match
from dctq_auto.tasks.common.maturity.polling import create_poller
from dctq_auto.tasks.common.maturity.polling.hao_huu_poller import HaoHuuPoller


_POLL_TIMEOUT_SECONDS = 180

_LABELS = {
    "chua_cong": "Chúa công",
    "ve_tuong": "Vệ tướng",
    "than_binh": "Thần binh",
    "chien_hon": "Chiến hồn",
    "tuong_an": "Tướng ấn",
    "than_tuong": "Thần tượng",
    "ban_be": "Bạn bè",
}


def _create_poller(category, context):
    """Tạo poller theo category; category chưa hỗ trợ sẽ được bỏ qua."""
    return create_poller(category, context)


def _handle_lord_observation(observation, poller, context) -> bool:
    """Xử lý trạng thái quan sát được trong luồng Chúa công."""
    chua_cong_found = observation.get("chua_cong")
    if not chua_cong_found:
        return False

    if (
        chua_cong_found.get("loi_vao") is not None
    ):
        found = chua_cong_found["loi_vao"]
        label = "Chiến kỳ"
        action_key = "loi_vao"
    elif chua_cong_found.get("mien_phi") is not None:
        found = chua_cong_found["mien_phi"]
        label = "Giương cờ"
        action_key = "mien_phi"
    elif chua_cong_found.get("thoat") is not None:
        found = chua_cong_found["thoat"]
        label = "Thoát màn hình Chúa công"
        action_key = "thoat"
        poller.waiting_for_exit = True
    else:
        return False

    x, y = click_match(context["device"], found)
    context["log"](
        f"[{context['account'].display_name}] [Trưởng thành] [Chúa công] "
        f"Click {label} tại ({x}, {y})."
    )
    poller.record_action(action_key, context)
    if action_key == "loi_vao":
        poller.entry_clicked = True
    return True


def _handle_shared_return_flow(observation, poller, context, *, category_key, category_label):
    """Xử lý chung luồng Lối vào -> Miễn phí -> Trở về -> Thoát -> Hồi thành."""
    found_templates = observation.get(category_key)
    if not found_templates:
        return False

    actions = (
        ("loi_vao", f"Lối vào {category_label}"),
        ("mien_phi", "Miễn phí"),
        ("an_cho_trong_de_thoat", "Ấn chỗ trống để thoát"),
        ("tro_ve", "Trở về"),
        ("thoat", "Thoát màn hình nhận miễn phí"),
        ("hoi_thanh", "Hồi thành"),
    )
    for key, label in actions:
        found = found_templates.get(key)
        if found is None:
            continue

        x, y = click_match(context["device"], found)
        context["log"](
            f"[{context['account'].display_name}] [Trưởng thành] "
            f"[{category_label}] Click {label} tại ({x}, {y})."
        )
        poller.record_action(key, context)
        if key == "loi_vao":
            poller.entry_clicked = True
        elif key == "tro_ve":
            poller.waiting_for_exit = True
        elif key == "thoat":
            poller.waiting_for_close = False
            poller.waiting_for_close_exit = True
        elif key == "hoi_thanh":
            poller.waiting_for_hall_exit = True
        return True

    return False


def _handle_divine_weapon_observation(observation, poller, context) -> bool:
    """Xử lý luồng Thần binh bằng bộ xử lý chung với Vệ tướng."""
    return _handle_shared_return_flow(
        observation,
        poller,
        context,
        category_key="than_binh",
        category_label="Thần binh",
    )


def _handle_guardian_observation(observation, poller, context) -> bool:
    """Xử lý luồng Vệ tướng bằng bộ xử lý chung với Thần binh."""
    return _handle_shared_return_flow(
        observation,
        poller,
        context,
        category_key="ve_tuong",
        category_label="Vệ tướng",
    )


def _handle_soul_observation(observation, poller, context) -> bool:
    """Xử lý trạng thái quan sát được trong luồng Chiến hồn."""
    chien_hon_found = observation.get("chien_hon")
    if not chien_hon_found:
        return False

    actions = (
        ("loi_vao", "Lối vào Chiến hồn"),
        ("chien_hon_bi_bao", "Nhận Chiến hồn"),
        ("mien_phi", "Miễn phí"),
        ("an_cho_trong_de_thoat", "Ấn chỗ trống để thoát"),
        ("thoat", "Thoát màn hình Chiến hồn"),
    )
    for key, label in actions:
        found = chien_hon_found.get(key)
        if found is None:
            continue

        x, y = click_match(context["device"], found)
        context["log"](
            f"[{context['account'].display_name}] [Trưởng thành] [Chiến hồn] "
            f"Click {label} tại ({x}, {y})."
        )
        poller.record_action(key, context)
        if key == "loi_vao":
            poller.bi_bao_clicked = True
            poller.entry_clicked = True
        elif key == "thoat":
            poller.waiting_for_exit = True
        return True

    return False


def _handle_tuong_an_observation(observation, poller, context) -> bool:
    """Xử lý trạng thái quan sát được trong luồng Tướng ấn."""
    tuong_an_found = observation.get("tuong_an")
    if not tuong_an_found:
        return False

    actions = (
        ("loi_vao", "Thăm dò lãnh địa"),
        ("nhan_thuong_tien_do", "Nhận thưởng tiến độ"),
        ("mien_phi", "Miễn phí"),
        ("thoat", "Thoát màn hình Tướng ấn"),
        ("tat_ca", "Thăm dò tất cả"),
        ("an_cho_trong_de_thoat", "Ấn chỗ trống để thoát"),
    )
    for key, label in actions:
        found = tuong_an_found.get(key)
        if found is None:
            continue

        x, y = click_match(context["device"], found)
        context["log"](
            f"[{context['account'].display_name}] [Trưởng thành] [Tướng ấn] "
            f"Click {label} tại ({x}, {y})."
        )
        poller.record_action(key, context)
        if key == "loi_vao":
            poller.entry_clicked = True
        elif key == "thoat":
            poller.waiting_for_exit = True
        return True

    return False



def _handle_defense_forge_observation(observation, poller, context) -> bool:
    """Xử lý luồng Thần tượng theo cùng quy trình thoát/hồi thành."""
    return _handle_shared_return_flow(
        observation,
        poller,
        context,
        category_key="than_tuong",
        category_label="Thần tượng",
    )



def _handle_friend_observation(observation, poller, context) -> bool:
    """Xử lý trạng thái quan sát được trong luồng Bạn bè."""
    friend_found = observation.get("ban_be")
    if not friend_found:
        return False

    actions = (
        ("loi_vao", "Lối vào danh sách bạn bè"),
        ("mien_phi", "Tặng tim"),
        ("thoat", "Thoát màn hình Bạn bè"),
    )
    for key, label in actions:
        found = friend_found.get(key)
        if found is None:
            continue

        x, y = click_match(context["device"], found)
        context["log"](
            f"[{context['account'].display_name}] [Trưởng thành] [Bạn bè] "
            f"Click {label} tại ({x}, {y})."
        )
        poller.record_action(key, context)
        if key == "loi_vao":
            poller.entry_clicked = True
        if key == "thoat":
            poller.waiting_for_exit = True
        return True

    return False


def _run_hao_huu(context) -> bool:
    """Chạy nhiệm vụ Hảo hữu sau khi hoàn tất các ô Trưởng Thành."""
    account = context["account"]
    context["label"] = "Hảo hữu"
    try:
        poller = HaoHuuPoller()
    except Exception as exc:
        context["log"](
            f"[{account.display_name}] [Nhiệm vụ hằng ngày] [Hảo hữu] "
            f"Không tạo được poller: {exc}"
        )
        return False

    deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        observation = poller.poll(context)
        if observation is None:
            return False

        if poller.waiting_for_exit_closed and observation.get("exit_closed"):
            poller.waiting_for_exit_closed = False
            poller.waiting_for_main = True
            continue

        if poller.waiting_for_main:
            if observation.get("main_maturity") is not None:
                context["log"](
                    f"[{account.display_name}] [Nhiệm vụ hằng ngày] [Hảo hữu] "
                    "Đã xác nhận quay về màn hình Trưởng Thành."
                )
                poller.finish(context, "success", "Đã hoàn thành")
                return True
            continue

        found_templates = observation.get("hao_huu")
        if not found_templates:
            continue

        actions = (
            ("loi_vao", "Lối vào Bạn bè"),
            ("xa_giao", "Xã giao"),
            ("mien_phi", "Tặng tim"),
            ("thoat", "Thoát Bạn bè"),
        )
        for key, label in actions:
            found = found_templates.get(key)
            if found is None:
                continue

            x, y = click_match(context["device"], found)
            context["log"](
                f"[{account.display_name}] [Nhiệm vụ hằng ngày] [Hảo hữu] "
                f"Click {label} tại ({x}, {y})."
            )
            poller.record_action(key, context)
            if key == "xa_giao":
                poller.xa_giao_clicked = True
            elif key == "loi_vao":
                poller.entry_clicked = True
            elif key == "mien_phi":
                poller.waiting_for_exit_button = True
            elif key == "thoat":
                poller.waiting_for_exit_button = False
                poller.waiting_for_exit_closed = True
            break

    context["log"](
        f"[{account.display_name}] [Nhiệm vụ hằng ngày] [Hảo hữu] "
        "Quá thời gian polling tối đa 3 phút."
    )
    poller.finish(context, "failed", "Quá thời gian polling tối đa 3 phút")
    return False


def _run_poller(poller, context) -> bool:
    """Polling tối đa 3 phút hoặc đến khi hoàn tất."""
    account = context["account"]
    log = context["log"]
    deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS

    while time.monotonic() < deadline:
        observation = poller.poll(context)
        if observation is None:
            return False

        if getattr(poller, "waiting_for_exit", False) and observation.get("exit_closed"):
            poller.waiting_for_exit = False
            if getattr(poller, "has_hall_action", False):
                poller.waiting_for_close = True
            else:
                poller.waiting_for_main = True

        if getattr(poller, "waiting_for_close_exit", False) and observation.get("close_closed"):
            poller.waiting_for_close_exit = False
            poller.waiting_for_hall = True

        if getattr(poller, "waiting_for_hall_exit", False) and observation.get("hall_closed"):
            poller.waiting_for_hall_exit = False
            poller.waiting_for_hall = False
            poller.waiting_for_main = True

        if poller.waiting_for_main:
            if observation.get("main_maturity") is not None:
                log(
                    f"[{account.display_name}] [Trưởng thành] "
                    "Đã xác nhận quay về màn hình Trưởng Thành."
                )
                poller.finish(context, "success", "Đã hoàn thành")
                return True
            continue

        if observation.get("chua_cong") is not None:
            _handle_lord_observation(observation, poller, context)
        elif observation.get("than_binh") is not None:
            _handle_divine_weapon_observation(observation, poller, context)
        elif observation.get("ve_tuong") is not None:
            _handle_guardian_observation(observation, poller, context)
        elif observation.get("chien_hon") is not None:
            _handle_soul_observation(observation, poller, context)
        elif observation.get("tuong_an") is not None:
            _handle_tuong_an_observation(observation, poller, context)
        elif observation.get("than_tuong") is not None:
            _handle_defense_forge_observation(observation, poller, context)
        elif observation.get("ban_be") is not None:
            _handle_friend_observation(observation, poller, context)

    log(
        f"[{account.display_name}] [Trưởng thành] "
        f"[{context.get('label', 'Trưởng thành')}] "
        "Quá thời gian polling tối đa 3 phút."
    )
    poller.finish(context, "failed", "Quá thời gian polling tối đa 3 phút")
    return False


def run(worker, account, device, rects, log) -> bool:
    """Chỉ click ô khi category đã có poller tương ứng."""
    pending = list(rects)
    context = {
        "worker": worker,
        "account": account,
        "device": device,
        "log": log,
    }

    while pending:
        if not worker._wait_if_paused():
            log(f"[{account.display_name}] Đã dừng khi xử lý Trưởng Thành.")
            return False

        category, rect, row, column = pending[0]
        label = _LABELS.get(category, category)
        context["label"] = label
        poller = _create_poller(category, context)
        if poller is None:
            pending.pop(0)
            continue

        top, left, right, bottom = rect
        x = round((left + right) / 2)
        y = round((top + bottom) / 2)
        try:
            device.shell(f"input tap {x} {y}")
            log(
                f"[{account.display_name}] [Trưởng thành] [Ô {row}-{column}] "
                f"Click trung điểm ({x}, {y}) [{label}]."
            )
        except Exception as exc:
            log(
                f"[{account.display_name}] [Trưởng thành] [Ô {row}-{column}] "
                f"Không click được [{label}]: {exc}"
            )
            return False

        # Xóa ô khỏi danh sách ngay sau khi đã click trung điểm ô.
        pending.pop(0)

        if not _run_poller(poller, context):
            return False

    log(f"[{account.display_name}] [Trưởng thành] Đã xử lý hết danh sách ô.")

    if not _run_hao_huu(context):
        return False

    return True
