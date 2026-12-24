"""Runner chờ game tải, xử lý Tặng quà hằng ngày rồi xác nhận sẵn sàng."""

import logging
import time

from dctq_auto.config.constants import (
    _TEMPLATE_MAIN_QUAN_SU,
    _TEMPLATE_MAIN_SU_KIEN_AN_CHO_TRONG_DE_THOAT,
    _TEMPLATE_MAIN_SU_KIEN_TANG_QUA_HANG_NGAY,
    _TEMPLATE_MAIN_SU_KIEN_THOAT,
)
from dctq_auto.tasks.common.battle.battle_utils import click_match, screen_bgr


_LOADING_TIMEOUT_SECONDS = 180
_SCREEN_REFRESH_INTERVAL_SECONDS = 2.0
_MAIN_SCREEN_CONFIRM_SECONDS = 5.0


class PostLoginRunner:
    """Điều khiển loading -> claiming -> exiting -> confirming."""

    def __init__(self, poller):
        self.poller = poller

    def _refresh_screen(self, context) -> None:
        """Chỉ chụp ảnh tại checkpoint do Runner chủ động yêu cầu."""
        context["screen"] = screen_bgr(context["device"])

    @staticmethod
    def _log_finish(context, status: str, message: str) -> None:
        worker = context["worker"]
        account = context["account"]
        device = context["device"]
        serial = (
            getattr(device, "_serial", None)
            or getattr(worker, "_serial", None)
            or "unknown-device"
        )
        logging.getLogger("dctq_auto.poller").log_format(
            logging.ERROR if status == "failed" else logging.INFO,
            serial,
            account.display_name,
            context["label"],
            f"Kết thúc: {status}" + (f" - {message}" if message else ""),
        )

    def run(self, context) -> bool:
        account = context["account"]
        worker = context["worker"]
        device = context["device"]
        log = context["log"]

        context["state"] = "loading"
        try:
            self._refresh_screen(context)
        except Exception as exc:
            log(
                f"[{account.display_name}] [Post-login] "
                f"Không chụp được màn hình ban đầu: {exc}"
            )
            self._log_finish(context, "failed", str(exc))
            return False

        deadline = time.monotonic() + _LOADING_TIMEOUT_SECONDS
        next_screen_refresh = time.monotonic() + _SCREEN_REFRESH_INTERVAL_SECONDS
        main_screen_since = None

        log(
            f"[{account.display_name}] [Post-login] "
            "Chờ game tải và kiểm tra sự kiện nhận quà."
        )

        while True:
            now = time.monotonic()
            if now >= deadline:
                message = (
                    f"Quá thời gian chờ game tải/sự kiện "
                    f"{_LOADING_TIMEOUT_SECONDS} giây"
                )
                log(f"[{account.display_name}] [Post-login] {message}.")
                self._log_finish(context, "failed", message)
                return False

            if not worker._wait_if_paused():
                log(
                    f"[{account.display_name}] [Post-login] "
                    "Đã dừng theo yêu cầu."
                )
                self._log_finish(context, "stopped", "Đã dừng theo yêu cầu")
                return False

            observation = self.poller.poll(context)
            if observation is None:
                self._log_finish(
                    context, "failed", "Không nhận diện được screen hiện tại"
                )
                return False

            event_match = observation.get(
                _TEMPLATE_MAIN_SU_KIEN_TANG_QUA_HANG_NGAY
            )
            dismiss_match = observation.get(
                _TEMPLATE_MAIN_SU_KIEN_AN_CHO_TRONG_DE_THOAT
            )
            exit_match = observation.get(_TEMPLATE_MAIN_SU_KIEN_THOAT)
            main_match = observation.get(_TEMPLATE_MAIN_QUAN_SU)

            state = context["state"]

            if state == "loading":
                if event_match is not None:
                    context["state"] = "claiming"
                    main_screen_since = None
                    log(
                        f"[{account.display_name}] [Post-login] "
                        "Phát hiện sự kiện Tặng quà hằng ngày."
                    )
                    continue

                if main_match is not None:
                    if main_screen_since is None:
                        main_screen_since = now
                        log(
                            f"[{account.display_name}] [Post-login] "
                            "Đã nhận diện màn hình game; chờ xác nhận sự kiện "
                            "không xuất hiện."
                        )
                    elif now - main_screen_since >= _MAIN_SCREEN_CONFIRM_SECONDS:
                        log(
                            f"[{account.display_name}] [Post-login] "
                            "Không có sự kiện nhận quà; game đã sẵn sàng."
                        )
                        self._log_finish(context, "success", "Game đã sẵn sàng")
                        return True
                else:
                    main_screen_since = None

            elif state == "claiming":
                # Giữ nguyên thứ tự thao tác của luồng Tặng quà hằng ngày hiện tại.
                clicked = False
                for key, found in (
                    ("an_cho_trong_de_thoat", dismiss_match),
                    ("tang_qua_hang_ngay", event_match),
                ):
                    if found is None:
                        continue
                    try:
                        x, y = click_match(device, found)
                        log(
                            f"[{account.display_name}] [Post-login] "
                            f"Click {key} tại ({x}, {y})."
                        )
                        clicked = True
                    except Exception as exc:
                        log(
                            f"[{account.display_name}] [Post-login] "
                            f"Không thao tác được {key}: {exc}"
                        )
                        self._log_finish(context, "failed", str(exc))
                        return False

                if clicked:
                    context["state"] = "exiting"
                    main_screen_since = None
                    try:
                        self._refresh_screen(context)
                    except Exception as exc:
                        log(
                            f"[{account.display_name}] [Post-login] "
                            f"Không cập nhật được screen sau khi nhận quà: {exc}"
                        )
                        self._log_finish(context, "failed", str(exc))
                        return False
                    next_screen_refresh = (
                        time.monotonic() + _SCREEN_REFRESH_INTERVAL_SECONDS
                    )
                    continue

                if main_match is not None:
                    context["state"] = "confirming"
                    main_screen_since = now
                    continue

            elif state == "exiting":
                if exit_match is not None or dismiss_match is not None:
                    found = exit_match if exit_match is not None else dismiss_match
                    action = "thoát" if exit_match is not None else "ấn chỗ trống để thoát"
                    try:
                        x, y = click_match(device, found)
                        log(
                            f"[{account.display_name}] [Post-login] "
                            f"Click {action} tại ({x}, {y})."
                        )
                        self._refresh_screen(context)
                    except Exception as exc:
                        log(
                            f"[{account.display_name}] [Post-login] "
                            f"Không thể {action}: {exc}"
                        )
                        self._log_finish(context, "failed", str(exc))
                        return False
                    next_screen_refresh = (
                        time.monotonic() + _SCREEN_REFRESH_INTERVAL_SECONDS
                    )
                    continue

                if event_match is not None:
                    context["state"] = "claiming"
                    continue

                if main_match is not None:
                    context["state"] = "confirming"
                    main_screen_since = now
                    continue

            elif state == "confirming":
                if event_match is not None:
                    context["state"] = "claiming"
                    main_screen_since = None
                    continue

                if main_match is not None:
                    if main_screen_since is None:
                        main_screen_since = now
                    elif now - main_screen_since >= _MAIN_SCREEN_CONFIRM_SECONDS:
                        log(
                            f"[{account.display_name}] [Post-login] "
                            "Đã xử lý xong sự kiện; game sẵn sàng thao tác menu."
                        )
                        self._log_finish(context, "success", "Đã xử lý sự kiện")
                        return True
                else:
                    context["state"] = "exiting"
                    main_screen_since = None

            else:
                raise ValueError(
                    f"State Post-login không hợp lệ: {context['state']}"
                )

            # Reuse screen giữa các lượt matching; chỉ refresh theo chu kỳ 2 giây.
            if time.monotonic() >= next_screen_refresh:
                try:
                    self._refresh_screen(context)
                except Exception as exc:
                    log(
                        f"[{account.display_name}] [Post-login] "
                        f"Không cập nhật được screen: {exc}"
                    )
                    self._log_finish(context, "failed", str(exc))
                    return False
                next_screen_refresh = (
                    time.monotonic() + _SCREEN_REFRESH_INTERVAL_SECONDS
                )
