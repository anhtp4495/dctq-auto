"""Đóng các dialog và giao diện sau khi hoàn thành Tranh Bá."""

import time

from dctq_auto.tasks.common.close_knowned_dialog import close_knowned_dialog
from dctq_auto.tasks.common.battle.battle_utils import screen_bgr


_MAX_TRIES = 60


def run(self, account, device, ocr_client, log) -> bool:
    """Chờ close_knowned_dialog đóng xong các dialog đã biết."""
    log(f"[{account.display_name}] Bắt đầu đóng màn hình Tranh Bá.")

    for current_try in range(1, _MAX_TRIES + 1):
        if not self._wait_if_paused():
            log(f"[{account.display_name}] Đã dừng khi đang đóng Tranh Bá.")
            return False

        try:
            screen = screen_bgr(device)
        except Exception as exc:
            log(
                f"[{account.display_name}] Không chụp được màn hình "
                f"khi đóng Tranh Bá: {exc}"
            )
            return False

        if close_knowned_dialog(
            self, account, device, ocr_client, log, screen_bgr=screen
        ):
            log(f"[{account.display_name}] Đã đóng xong các dialog Tranh Bá.")
            return True

        if current_try < _MAX_TRIES:
            time.sleep(1)

    log(
        f"[{account.display_name}] Đóng Tranh Bá thất bại: "
        f"quá {_MAX_TRIES} lần kiểm tra."
    )
    return False
