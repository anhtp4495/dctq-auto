"""Runner chờ game tải, xử lý dialog/sự kiện và đóng menu quân sự."""

import logging
import time

from dctq_auto.config.constants import (
    _TEMPLATE_DIALOG_X,
    _TEMPLATE_DIALOG_HOAT_DONG,
    _TEMPLATE_DIALOG_TRO_LUC_TAN_THU,
    _TEMPLATE_DIALOG_CAP_NHAT_THONG_TIN,
    _TEMPLATE_MAIN_QUAN_SU,
    _TEMPLATE_MAIN_SU_KIEN_TANG_QUA_HANG_NGAY,
    _TEMPLATE_MAIN_SU_KIEN_AN_CHO_TRONG_DE_THOAT,
    _TEMPLATE_MAIN_SU_KIEN_THOAT,
    _TEMPLATE_QUAN_SU_GIAO_TRANH_LOI_VAO,
    _TEMPLATE_QUAN_SU_TRANH_BA_LOI_VAO,
)
from dctq_auto.tasks.common.battle.battle_utils import click_match, screen_bgr


_LOADING_TIMEOUT_SECONDS = 180
_SCREEN_REFRESH_INTERVAL_SECONDS = 2.0

_DIALOG_TEMPLATES = (
    _TEMPLATE_DIALOG_X,
    _TEMPLATE_DIALOG_HOAT_DONG,
    _TEMPLATE_DIALOG_TRO_LUC_TAN_THU,
    _TEMPLATE_DIALOG_CAP_NHAT_THONG_TIN,
)

_EVENT_TEMPLATES = (
    _TEMPLATE_MAIN_SU_KIEN_TANG_QUA_HANG_NGAY,
    _TEMPLATE_MAIN_SU_KIEN_AN_CHO_TRONG_DE_THOAT,
    _TEMPLATE_MAIN_SU_KIEN_THOAT,
)

_MENU_TEMPLATES = (
    _TEMPLATE_QUAN_SU_GIAO_TRANH_LOI_VAO,
    _TEMPLATE_QUAN_SU_TRANH_BA_LOI_VAO,
)

_TEMPLATE_LABELS = {
    _TEMPLATE_DIALOG_X: "Dialog chung",
    _TEMPLATE_DIALOG_HOAT_DONG: "Dialog Hoạt động",
    _TEMPLATE_DIALOG_TRO_LUC_TAN_THU: "Dialog Trợ lực Tân thủ",
    _TEMPLATE_DIALOG_CAP_NHAT_THONG_TIN: "Dialog Cập nhật thông tin",
    _TEMPLATE_MAIN_SU_KIEN_TANG_QUA_HANG_NGAY: "Sự kiện Tặng quà hằng ngày",
    _TEMPLATE_MAIN_SU_KIEN_AN_CHO_TRONG_DE_THOAT: "Vùng trống thoát sự kiện",
    _TEMPLATE_MAIN_SU_KIEN_THOAT: "Nút thoát sự kiện",
}


class PostLoginRunner:
    """Điều khiển đúng 3 state: loading -> claiming -> exiting."""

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

    def _click(self, context, template_name, found) -> bool:
        account = context["account"]
        device = context["device"]
        log = context["log"]
        label = _TEMPLATE_LABELS.get(template_name, template_name)
        try:
            x, y = click_match(device, found)
            log(
                f"[{account.display_name}] [Post-login] "
                f"Click {label} tại ({x}, {y})."
            )
            self._refresh_screen(context)
            return True
        except Exception as exc:
            log(
                f"[{account.display_name}] [Post-login] "
                f"Không thao tác được {label}: {exc}"
            )
            self._log_finish(context, "failed", str(exc))
            return False

    def run(self, context) -> bool:
        account = context["account"]
        worker = context["worker"]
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

        log(
            f"[{account.display_name}] [Post-login] "
            "Chờ game tải hoàn tất."
        )

        while True:
            now = time.monotonic()
            if now >= deadline:
                message = (
                    f"Quá thời gian chờ Post-login "
                    f"{_LOADING_TIMEOUT_SECONDS} giây"
                )
                log(f"[{account.display_name}] [Post-login] {message}.")
                self._log_finish(context, "failed", message)
                return False

            if not worker._wait_if_paused():
                log(f"[{account.display_name}] [Post-login] Đã dừng theo yêu cầu.")
                self._log_finish(context, "stopped", "Đã dừng theo yêu cầu")
                return False

            observation = self.poller.poll(context)
            if observation is None:
                self._log_finish(
                    context, "failed", "Không nhận diện được screen hiện tại"
                )
                return False

            state = context["state"]

            if state == "loading":
                if observation.get(_TEMPLATE_MAIN_QUAN_SU) is not None:
                    context["state"] = "claiming"
                    log(
                        f"[{account.display_name}] [Post-login] "
                        "Đã nhận diện màn hình chính; chuyển sang claiming."
                    )
                    continue

            elif state == "claiming":
                # Ưu tiên xử lý dialog đã biết trước.
                found_name = next(
                    (
                        name for name in _DIALOG_TEMPLATES
                        if observation.get(name) is not None
                    ),
                    None,
                )

                # Sau dialog mới xử lý các template của sự kiện nhận quà.
                if found_name is None:
                    found_name = next(
                        (
                            name for name in _EVENT_TEMPLATES
                            if observation.get(name) is not None
                        ),
                        None,
                    )

                if found_name is not None:
                    if not self._click(
                        context, found_name, observation[found_name]
                    ):
                        return False
                    next_screen_refresh = (
                        time.monotonic() + _SCREEN_REFRESH_INTERVAL_SECONDS
                    )
                    continue

                giao_tranh_match = observation.get(
                    _TEMPLATE_QUAN_SU_GIAO_TRANH_LOI_VAO
                )
                tranh_ba_match = observation.get(
                    _TEMPLATE_QUAN_SU_TRANH_BA_LOI_VAO
                )

                # Chỉ cần một trong hai lối vào xuất hiện là menu đã mở.
                if giao_tranh_match is not None or tranh_ba_match is not None:
                    context["state"] = "exiting"
                    log(
                        f"[{account.display_name}] [Post-login] "
                        "Đã phát hiện menu Quân Sư; chuyển sang exiting."
                    )
                    continue

                # Menu chưa mở: click Quân Sư để mở rồi tiếp tục polling.
                main_match = observation.get(_TEMPLATE_MAIN_QUAN_SU)
                if main_match is not None:
                    if not self._click(
                        context, _TEMPLATE_MAIN_QUAN_SU, main_match
                    ):
                        return False
                    next_screen_refresh = (
                        time.monotonic() + _SCREEN_REFRESH_INTERVAL_SECONDS
                    )
                    continue

            elif state == "exiting":
                main_match = observation.get(_TEMPLATE_MAIN_QUAN_SU)
                giao_tranh_match = observation.get(
                    _TEMPLATE_QUAN_SU_GIAO_TRANH_LOI_VAO
                )
                tranh_ba_match = observation.get(
                    _TEMPLATE_QUAN_SU_TRANH_BA_LOI_VAO
                )

                # Nếu menu còn mở, bắt buộc phải nhận diện được Quân Sư
                # rồi click để thu menu lại.
                if giao_tranh_match is not None or tranh_ba_match is not None:
                    if main_match is None:
                        context["state"] = "claiming"
                        log(
                            f"[{account.display_name}] [Post-login] "
                            "Menu còn hiển thị nhưng không nhận diện được Quân Sư; "
                            "quay lại claiming."
                        )
                        continue

                    if not self._click(
                        context, _TEMPLATE_MAIN_QUAN_SU, main_match
                    ):
                        return False
                    next_screen_refresh = (
                        time.monotonic() + _SCREEN_REFRESH_INTERVAL_SECONDS
                    )
                    continue

                # Cả hai lối vào đều biến mất: chỉ hoàn tất nếu Quân Sư
                # vẫn được nhận diện trên màn hình chính.
                if main_match is not None:
                    log(
                        f"[{account.display_name}] [Post-login] "
                        "Giao tranh và Tranh bá đã biến mất; game đã sẵn sàng."
                    )
                    self._log_finish(
                        context, "success", "Menu Quân Sư đã được thu gọn"
                    )
                    return True

                # Không nhận diện được Quân Sư thì quay lại claiming để dò lại.
                context["state"] = "claiming"
                log(
                    f"[{account.display_name}] [Post-login] "
                    "Không nhận diện được Quân Sư; quay lại claiming."
                )
                continue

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
