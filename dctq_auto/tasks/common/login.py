"""Các thao tác và khai báo task đăng nhập dùng chung."""

import logging
import time
from types import SimpleNamespace

import cv2
import numpy as np

from dctq_auto.config.constants import (
    _CURRENT_ACCOUNT_DISPLAY_NAME,
    _TEMPLATE_ACCOUNT_DANG_NHAP,
    _TEMPLATE_ACCOUNT_DANG_NHAP_EN,
    _TEMPLATE_MAIN_QUAN_SU,
    _TEMPLATE_MAIN_CHIEN_TRANH,
    _TEMPLATE_MAIN_THUY_KINH_KY_DUYEN,
    _TEMPLATE_ACCOUNT_MAN_HINH_CHINH,
    _TEMPLATE_ACCOUNT_THONG_TIN_DANG_NHAP_KHONG_DUNG,
    _TEMPLATE_ACCOUNT_TRANG_CA_NHAN,
    _TEMPLATE_ACCOUNT_WAITING,
)
from dctq_auto.tasks.common.logout import logout_account
from dctq_auto.tasks.common.close_knowned_dialog import close_knowned_dialog
from dctq_auto.tasks.common.post_login.polling import PostLoginPoller
from dctq_auto.tasks.common.post_login.running import PostLoginRunner
from dctq_auto.config.button_positions import ButtonPositions
from dctq_auto.vision.template_matching import match_template
from dctq_auto.vision.template_store import get_templates
from dctq_auto.vision.template_report import report_template_match

def submit_login_form(worker, account, device, ocr_client) -> bool:
    """Điền username/password và gửi đăng nhập; False nếu có yêu cầu dừng."""
    tap_x, tap_y = ButtonPositions().get("login_form", "username")
    device.shell(f"input tap {tap_x} {tap_y}")
    time.sleep(0.25)
    worker._replace_focused_text(device, account.username)

    if not worker._wait_if_paused():
        worker.log_message.emit("Đã dừng theo yêu cầu.")
        return False

    tap_x, tap_y = ButtonPositions().get("login_form", "password")
    device.shell(f"input tap {tap_x} {tap_y}")
    time.sleep(0.25)
    worker._replace_password_text(device, account.password)

    if not worker._wait_if_paused():
        worker.log_message.emit("Đã dừng theo yêu cầu.")
        return False

    time.sleep(0.3)
    tap_x, tap_y = ButtonPositions().get("login_form", "login")
    device.shell(f"input tap {tap_x} {tap_y}")
    worker.log_message.emit(
        f"[{account.display_name}] Đã gửi yêu cầu đăng nhập; đang xác minh kết quả bằng template matching."
    )
    return True


def _match_account_template(screen_bgr, template):
    """So khớp một template tài khoản; trả về None nếu không khớp."""
    return match_template(
        screen_bgr,
        template.image,
        threshold=template.threshold,
        method=template.method,
        grayscale=template.grayscale,
    )

# Số lần tối đa xác định game đã tải thành công
_MAX_TRY_DETECT_MAIN_SCREEN = 40

def handle_post_login(
    worker, account, device, ocr_client, current_try: int = 1
) -> tuple[bool | None, str | None]:
    """Xác nhận game đã vào màn hình chính và menu game hoạt động bình thường."""
    if not worker._wait_if_paused():
        worker.log_message.emit("Đã dừng theo yêu cầu.")
        return None, None

    def capture_screen():
        screenshot = device.screenshot()
        return cv2.cvtColor(np.asarray(screenshot), cv2.COLOR_RGB2BGR)

    def match_main_templates(screen_bgr):
        template_names = (_TEMPLATE_MAIN_CHIEN_TRANH, _TEMPLATE_MAIN_THUY_KINH_KY_DUYEN)
        templates = get_templates(template_names)
        detected = []
        for template_name in template_names:
            template = templates.get(template_name)
            if template is None:
                continue
            try:
                match = _match_account_template(screen_bgr, template)
            except (ValueError, cv2.error) as exc:
                worker.log_message.emit(
                    f"[{account.display_name}] Lỗi template matching {template_name}: {exc}"
                )
                continue
            if match is not None:
                report_template_match(
                    worker.log_message.emit,
                    context=f"[{account.display_name}]",
                    template=template,
                    match=match,
                )
                detected.append(template_name)
        return len(detected) == len(template_names)

    try:
        screen_bgr = capture_screen()
    except Exception as exc:
        worker.log_message.emit(
            f"[{account.display_name}] Không chụp được màn hình hậu đăng nhập: {exc}"
        )
        return False, "Không xác minh được trạng thái sau đăng nhập"

    main_template = get_templates((_TEMPLATE_MAIN_QUAN_SU,)).get(_TEMPLATE_MAIN_QUAN_SU)
    if main_template is None:
        close_knowned_dialog(
            worker, account, device, ocr_client, worker.log_message.emit, screen_bgr
        )
        return False, "Không tải được template màn hình Quân Sự"

    try:
        main_match = _match_account_template(screen_bgr, main_template)
    except (ValueError, cv2.error) as exc:
        worker.log_message.emit(
            f"[{account.display_name}] Lỗi nhận diện màn hình Quân Sự: {exc}"
        )
        main_match = None

    if main_match is None:
        if current_try < _MAX_TRY_DETECT_MAIN_SCREEN:
            close_knowned_dialog(worker, account, device, ocr_client, worker.log_message.emit, screen_bgr)
            return handle_post_login(worker, account, device, ocr_client, current_try + 1)

        worker.log_message.emit(
            f"[{account.display_name}] Hết {_MAX_TRY_DETECT_MAIN_SCREEN} lượt chờ màn hình Quân Sự; "
            "thử đóng dialog đã biết."
        )
        close_knowned_dialog(worker, account, device, ocr_client, worker.log_message.emit, screen_bgr)
        return False, "Không nhận diện được màn hình Quân Sự"

    report_template_match(
        worker.log_message.emit,
        context=f"[{account.display_name}]",
        template=main_template,
        match=main_match,
    )

    # Ghi nhận trạng thái ban đầu, sau đó luôn kiểm tra cả đóng và mở menu.
    menu_visible = match_main_templates(screen_bgr)

    worker.log_message.emit(
        f"[{account.display_name}] Trạng thái menu game ban đầu: {"đang mở" if menu_visible else "đã đóng"}."
    )

    def retry_post_login(reason: str):
        if current_try >= _MAX_TRY_DETECT_MAIN_SCREEN:
            worker.log_message.emit(
                f"[{account.display_name}] Đã hết {_MAX_TRY_DETECT_MAIN_SCREEN} "
                f"lần thử xác nhận menu game: {reason}."
            )
            return False, "Không xác nhận được trạng thái menu game"

        worker.log_message.emit(
            f"[{account.display_name}] {reason}; "
            f"thử lại toàn bộ bước xác nhận (lần "
            f"{current_try + 1}/{_MAX_TRY_DETECT_MAIN_SCREEN})."
        )
        return handle_post_login(
            worker, account, device, ocr_client, current_try + 1
        )

    def toggle_menu(expected_visible: bool, action: str) -> bool | None:
        nonlocal screen_bgr
        try:
            tap_x, tap_y = ButtonPositions().get("main", "open_menu_game")
            device.shell(f"input tap {tap_x} {tap_y}")
            time.sleep(0.3)
            screen_bgr = capture_screen()
            worker.log_message.emit(
                f"[{account.display_name}] Click ({action}) menu game tại ({tap_x}, {tap_y})"
            )
        except Exception as exc:
            worker.log_message.emit(
                f"[{account.display_name}] Không thể {action} menu game: {exc}"
            )
            close_knowned_dialog(
                worker, account, device, ocr_client, worker.log_message.emit, screen_bgr
            )
            return False

        if match_main_templates(screen_bgr) != expected_visible:
            expected_state = "đang mở" if expected_visible else "đã đóng"
            worker.log_message.emit(
                f"[{account.display_name}] Nhận diện menu sai trạng thái "
                f"(mong đợi {expected_state}); gọi đóng dialog đã biết."
            )
            close_knowned_dialog(
                worker, account, device, ocr_client, worker.log_message.emit, screen_bgr
            )
            return None
        return True

    if menu_visible:
        # Menu đang mở: bắt buộc đóng rồi mở lại.
        result = toggle_menu(False, "đóng")
        if result is None:
            return retry_post_login("Nhận diện sai trạng thái sau thao tác đóng menu")
        if not result:
            return False, "Không thể thao tác đóng menu game"
    else:
        # Menu đang đóng: mở trước để có thể kiểm tra thao tác đóng/mở.
        result = toggle_menu(True, "mở")
        if result is None:
            return retry_post_login("Nhận diện sai trạng thái sau thao tác mở menu")
        if not result:
            return False, "Không thể thao tác mở menu game"

        result = toggle_menu(False, "đóng")
        if result is None:
            return retry_post_login("Nhận diện sai trạng thái sau thao tác đóng menu")
        if not result:
            return False, "Không thể thao tác đóng menu game"

    # Cả hai trạng thái ban đầu đều phải kết thúc bằng thao tác mở menu.
    result = toggle_menu(True, "mở lại")
    if result is None:
        return retry_post_login("Nhận diện sai trạng thái sau thao tác mở lại menu")
    if not result:
        return False, "Không thể mở lại menu game"

    worker.log_message.emit(
        f"[{account.display_name}] Đăng nhập thành công; menu game đã được xác nhận đóng/mở và hiện đang mở."
    )
    return True, None


def verify_login(worker, account, device, ocr_client) -> tuple[bool | None, str | None]:
    """Xác minh đăng nhập bằng các template được khai báo trong templates.json.

    Chỉ phát hiện template accounts.wrong_username_or_pass mới trả về False.
    Các trạng thái còn lại, hoặc không khớp template nào, trả về True.
    Hàm này không sử dụng OCR.
    """
    if not worker._wait_if_paused():
        worker.log_message.emit("Đã dừng theo yêu cầu.")
        return None, None

    time.sleep(1)
    try:
        screenshot = device.screenshot()
        screen_bgr = cv2.cvtColor(np.asarray(screenshot), cv2.COLOR_RGB2BGR)
    except Exception as exc:
        worker.log_message.emit(
            f"[{account.display_name}] Không chụp được màn hình xác minh: {exc}; "
            "không phát hiện được wrong_username_or_pass; đăng nhập thành công theo quy tắc hiện tại."
        )
        return True, None

    # get_templates tự đọc cấu hình, cắt ảnh và cache template đã tải.
    template_names = (
        _TEMPLATE_ACCOUNT_THONG_TIN_DANG_NHAP_KHONG_DUNG,
        _TEMPLATE_ACCOUNT_WAITING,
        _TEMPLATE_ACCOUNT_TRANG_CA_NHAN,
    )
    templates = get_templates(template_names)

    for template_name in template_names:
        template = templates.get(template_name)
        if template is None:
            continue
        threshold = template.threshold
        method = template.method

        try:
            match = match_template(
                screen_bgr,
                template.image,
                threshold=threshold,
                method=method,
                grayscale=template.grayscale,
            )
        except (ValueError, cv2.error) as exc:
            worker.log_message.emit(
                f"[{account.display_name}] Lỗi template matching {template_name}: {exc}"
            )
            continue

        if match is None:
            continue

        report_template_match(
            worker.log_message.emit,
            context=f"[{account.display_name}]",
            template=template,
            match=match,
        )
        if template.id == "thong_tin_dang_nhap_khong_dung":
            reason = "Thông tin đăng nhập không đúng"
            worker.log_message.emit(
                f"[{account.display_name}] Đăng nhập thất bại: phát hiện template wrong_username_or_pass."
            )
            return False, reason

    worker.log_message.emit(
        f"[{account.display_name}] Đăng nhập thành công."
    )
    return True, None

# Số lần tối đa thử xử lý trạng thái tiền đăng nhập.
_MAX_TRY_PREPARE_LOGIN = 10


def prepare_login(
    worker, account, device, ocr_client, current_try: int = 1
) -> tuple[bool, str | None]:
    """Nhận diện và xử lý trạng thái màn hình trước khi đăng nhập."""
    if not worker._wait_if_paused():
        worker.log_message.emit("Đã dừng theo yêu cầu.")
        return False, "Đã dừng theo yêu cầu"

    template_names = (
        _TEMPLATE_ACCOUNT_DANG_NHAP,
        _TEMPLATE_ACCOUNT_DANG_NHAP_EN,
        _TEMPLATE_ACCOUNT_TRANG_CA_NHAN,
        _TEMPLATE_ACCOUNT_MAN_HINH_CHINH,
    )
    templates = get_templates(template_names)

    try:
        screenshot = device.screenshot()
        screen_bgr = cv2.cvtColor(
            np.asarray(screenshot), cv2.COLOR_RGB2BGR
        )
    except Exception as exc:
        worker.log_message.emit(
            f"[{account.display_name}] Không chụp được màn hình tiền đăng nhập: {exc}"
        )
        return False, "Không xác minh được trạng thái trước đăng nhập"

    detected_state = None
    for template_name in template_names:
        template = templates.get(template_name)
        if template is None:
            continue

        try:
            match = _match_account_template(screen_bgr, template)
        except (ValueError, cv2.error) as exc:
            worker.log_message.emit(
                f"[{account.display_name}] Lỗi template matching {template_name}: {exc}"
            )
            continue

        if match is None:
            continue

        report_template_match(
            worker.log_message.emit,
            context=f"[{account.display_name}] Tiền đăng nhập:",
            template=template,
            match=match,
        )
        detected_state = template.id
        break

    if detected_state in ("vi", "en", "dang_nhap"):
        return True, None

    if detected_state in ("trang_ca_nhan", "man_hinh_chinh"):
        worker.log_message.emit(
            f"[{account.display_name}] Đang ở màn hình profile; gọi quy trình đăng xuất."
        )
        current_account = SimpleNamespace(
            display_name=_CURRENT_ACCOUNT_DISPLAY_NAME
        )
        logout_result, logout_error = logout_account(
            worker, current_account, device, ocr_client
        )
        if logout_result is not True:
            return logout_result, logout_error
        return prepare_login(worker, account, device, ocr_client)

    worker.log_message.emit(
        f"[{account.display_name}] Không nhận diện được trạng thái tiền đăng nhập."
    )
    
    if current_try >= _MAX_TRY_PREPARE_LOGIN:
        worker.log_message.emit(
            f"[{account.display_name}] Đã thử xử lý trạng thái tiền đăng nhập "
            f"{_MAX_TRY_PREPARE_LOGIN} lần nhưng vẫn không xác định được màn hình."
        )
        return False, "Không xác định được trạng thái trước đăng nhập"

    worker.log_message.emit(
        f"[{account.display_name}] Thử xử lý dialog đã biết "
        f"(lần {current_try}/{_MAX_TRY_PREPARE_LOGIN})."
    )
    if close_knowned_dialog(
        worker, account, device, ocr_client, worker.log_message.emit, screen_bgr
    ):
        return prepare_login(
            worker, account, device, ocr_client, current_try + 1
        )

    return False, "Không xác định được trạng thái trước đăng nhập"

def login_account(
    worker, account, device, ocr_client
) -> tuple[bool | None, str | None]:
    """Điều phối toàn bộ quy trình đăng nhập tài khoản.

    Trả về (True, None) khi đã xác nhận vào game,
    (False, error) khi đăng nhập hoặc xác minh thất bại,
    và (None, None) khi worker yêu cầu dừng/tạm dừng.
    """
    logger = logging.getLogger("dctq_auto.accounts")
    serial = device._serial or "unknown-device"

    try:
        prepared, error = prepare_login(worker, account, device, ocr_client)
        if not prepared:
            result = (False, error)
        elif not submit_login_form(worker, account, device, ocr_client):
            result = (None, None)
        else:
            verified, error = verify_login(worker, account, device, ocr_client)
            if verified is not True:
                result = (verified, error)
            else:
                post_login_context = {
                    "worker": worker,
                    "account": account,
                    "device": device,
                    "log": worker.log_message.emit,
                    "label": "Khởi tạo sau đăng nhập",
                    "state": "loading",
                }
                post_login_poller = PostLoginPoller()
                post_login_poller.start(post_login_context)
                if PostLoginRunner(post_login_poller).run(post_login_context):
                    result = handle_post_login(
                        worker, account, device, ocr_client
                    )
                else:
                    result = (
                        False,
                        "Không hoàn tất khởi tạo sau đăng nhập",
                    )

        success, error = result
        if success is not None:
            logger.log_format(
                logging.INFO if success else logging.ERROR,
                serial,
                account.display_name,
                "Đăng nhập",
                "success" if success else f"failed. Lỗi: {error or 'Không xác định'}",
            )
        return result
    except Exception as exc:
        logger.log_format(
            logging.ERROR, serial, account.display_name,
            "Đăng nhập", f"failed. Lỗi: {exc}",
        )
        raise
