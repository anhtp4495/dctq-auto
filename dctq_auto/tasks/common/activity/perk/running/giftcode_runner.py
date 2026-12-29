"""State machine nhập lần lượt Giftcode từ danh sách được cấu hình."""

import logging
import shlex
import time

from dctq_auto.config.button_positions import ButtonPositions
from dctq_auto.config.constants import (
    _TEMPLATE_CHUA_CHON_GIFT_CODE,
    _TEMPLATE_DANG_CHON_GIFT_CODE,
    _TEMPLATE_DANG_CHON_PHUC_LOI,
    _TEMPLATE_GIFTCODE_AN_CHO_TRONG_DE_THOAT,
    _TEMPLATE_GIFTCODE_CHUA_NHAP_MA,
    _TEMPLATE_GIFTCODE_DA_NHAP_MA,
    _TEMPLATE_GIFTCODE_LOI_VAO,
)
from dctq_auto.tasks.common.battle.battle_utils import click_match, swipe


_POLL_TIMEOUT_SECONDS = 60


class GiftcodeRunner:
    """Điều khiển entry -> entering_code -> reward -> entering_code/exiting."""

    def __init__(self, poller):
        self.poller = poller

    def run(self, context) -> bool:
        account = context["account"]
        log = context["log"]
        worker = context["worker"]
        device = context["device"]
        giftcodes = context.get("giftcodes") or []
        if not giftcodes:
            log(
                f"[{account.display_name}] Không có Giftcode hợp lệ; "
                "bỏ qua step Giftcode."
            )
            self.poller.finish(context, "failed", "Không có Giftcode")
            return False

        serial = (
            getattr(device, "_serial", None)
            or getattr(worker, "_serial", None)
            or "unknown-device"
        )
        poller_logger = logging.getLogger("dctq_auto.poller")
        positions = ButtonPositions()
        context["state"] = "entry"
        deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS

        while True:
            if time.monotonic() >= deadline and context["state"] != "exiting":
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
                    f"[{account.display_name}] "
                    f"{context['label']} đã dừng theo yêu cầu."
                )
                return False

            observation = self.poller.poll(context)
            if observation is None:
                return False

            matches = observation["matches"]
            state = context["state"]

            if state == "entry":
                if matches.get(_TEMPLATE_DANG_CHON_GIFT_CODE) is not None:
                    context["state"] = "entering_code"
                    continue

                if matches.get(_TEMPLATE_CHUA_CHON_GIFT_CODE) is not None:
                    try:
                        x, y = click_match(
                            device, matches[_TEMPLATE_CHUA_CHON_GIFT_CODE]
                        )
                        log(
                            f"[{account.display_name}] Mở mục Giftcode "
                            f"tại ({x}, {y})."
                        )
                    except Exception as exc:
                        log(f"[{account.display_name}] Không mở được Giftcode: {exc}")
                        return False
                    time.sleep(0.7)
                    continue

                if matches.get(_TEMPLATE_DANG_CHON_PHUC_LOI) is not None:
                    try:
                        start = positions.get(
                            "hoat_dong", "hoat_dong_phuc_loi_item2"
                        )
                        end = positions.get(
                            "hoat_dong", "hoat_dong_phuc_loi_item1"
                        )
                        swipe(
                            device,
                            start,
                            end,
                            account=account,
                            log=log,
                            duration_ms=400,
                        )
                        log(
                            f"[{account.display_name}] Vuốt danh sách Phúc lợi "
                            "từ dưới lên để tìm Giftcode."
                        )
                    except Exception as exc:
                        log(
                            f"[{account.display_name}] Không vuốt được danh sách "
                            f"Phúc lợi: {exc}"
                        )
                        return False
                    time.sleep(0.7)
                    continue

            elif state == "entering_code":
                entry_match = matches.get(_TEMPLATE_GIFTCODE_LOI_VAO)
                if entry_match is not None:
                    try:
                        x, y = click_match(device, entry_match)
                        log(
                            f"[{account.display_name}] Mở màn hình nhập Giftcode "
                            f"tại ({x}, {y})."
                        )
                    except Exception as exc:
                        log(
                            f"[{account.display_name}] Không mở được màn hình nhập "
                            f"Giftcode: {exc}"
                        )
                        return False
                    time.sleep(0.7)
                    continue

                filled_match = matches.get(_TEMPLATE_GIFTCODE_DA_NHAP_MA)
                if filled_match is not None:
                    try:
                        x, y = click_match(device, filled_match)
                        worker._clear_focused_text(device)
                        device.shell("input keyevent KEYCODE_MOVE_END")
                        device.shell("input keyevent " + " ".join(["KEYCODE_DEL"] * 64))
                        log(
                            f"[{account.display_name}] Đã xóa nội dung ô Giftcode "
                            f"tại ({x}, {y}); tiếp tục polling."
                        )
                    except Exception as exc:
                        log(
                            f"[{account.display_name}] Không xóa được nội dung "
                            f"ô Giftcode: {exc}"
                        )
                        return False
                    time.sleep(0.5)
                    continue

                empty_match = matches.get(_TEMPLATE_GIFTCODE_CHUA_NHAP_MA)
                if empty_match is not None:
                    code = giftcodes[0]
                    try:
                        x, y = click_match(device, empty_match)
                        device.shell(
                            f"input text {shlex.quote(code.replace(' ', '%s'))}"
                        )
                        device.shell("input keyevent KEYCODE_ENTER")
                        log(
                            f"[{account.display_name}] Đã nhập Giftcode "
                            f"'{code}' và nhấn Enter tại ({x}, {y})."
                        )
                    except Exception as exc:
                        log(
                            f"[{account.display_name}] Không nhập được Giftcode "
                            f"'{code}': {exc}"
                        )
                        return False
                    context["state"] = "reward"
                    time.sleep(0.7)
                    continue

            elif state == "reward":
                dismiss_match = matches.get(
                    _TEMPLATE_GIFTCODE_AN_CHO_TRONG_DE_THOAT
                )
                if dismiss_match is not None:
                    try:
                        x, y = click_match(device, dismiss_match)
                        log(
                            f"[{account.display_name}] Đóng thông báo Giftcode "
                            f"tại ({x}, {y})."
                        )
                    except Exception as exc:
                        log(
                            f"[{account.display_name}] Không đóng được thông báo "
                            f"Giftcode: {exc}"
                        )
                        return False

                    code = giftcodes.pop(0)
                    log(
                        f"[{account.display_name}] Đã xử lý Giftcode '{code}'; "
                        f"còn {len(giftcodes)} mã."
                    )
                    context["state"] = "entering_code" if giftcodes else "exiting"
                    time.sleep(0.7)
                    continue

            elif state == "exiting":
                if (
                    matches.get(_TEMPLATE_GIFTCODE_DA_NHAP_MA) is not None
                    or matches.get(_TEMPLATE_GIFTCODE_CHUA_NHAP_MA) is not None
                ):
                    try:
                        device.shell("input keyevent KEYCODE_ENTER")
                        log(
                            f"[{account.display_name}] Nhấn Enter để hoàn tất "
                            "thoát màn hình nhập Giftcode."
                        )
                    except Exception as exc:
                        log(f"[{account.display_name}] Không nhấn được Enter: {exc}")
                        return False
                    time.sleep(0.5)
                    continue

                dismiss_match = matches.get(
                    _TEMPLATE_GIFTCODE_AN_CHO_TRONG_DE_THOAT
                )
                if dismiss_match is not None:
                    try:
                        x, y = click_match(device, dismiss_match)
                        log(
                            f"[{account.display_name}] Click chỗ trống để thoát "
                            f"Giftcode tại ({x}, {y})."
                        )
                    except Exception as exc:
                        log(
                            f"[{account.display_name}] Không click được chỗ trống "
                            f"để thoát Giftcode: {exc}"
                        )
                        return False
                    time.sleep(0.5)
                    continue

                self.poller.finish(context, "success", "Đã hoàn thành")
                log(f"[{account.display_name}] Đã xử lý xong danh sách Giftcode.")
                return True

            else:
                raise ValueError(f"State Giftcode không hợp lệ: {state}")

            time.sleep(0.3)
