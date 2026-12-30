"""Đóng các dialog đã biết đang mở trên màn hình game."""

import cv2
import time

from dctq_auto.config.constants import (
    _TEMPLATE_MAIN_HOAT_DONG,
    _TEMPLATE_DIALOG_X,
    _TEMPLATE_DIALOG_HOAT_DONG,
    _TEMPLATE_DIALOG_TRO_LUC_TAN_THU,
    _TEMPLATE_DIALOG_CAP_NHAT_THONG_TIN,
    _TEMPLATE_DIALOG_NHIEM_VU_HANG_NGAY,
    _TEMPLATE_MAIN_SU_KIEN_TANG_QUA_HANG_NGAY,
    _TEMPLATE_MAIN_SU_KIEN_AN_CHO_TRONG_DE_THOAT,
    _TEMPLATE_MAIN_SU_KIEN_THOAT,
    _TEMPLATE_QUAN_SU_GIAO_TRANH_HOI_THANH,
    _TEMPLATE_QUAN_SU_TRANH_BA_HOI_THANH,
)
from dctq_auto.tasks.common.battle.battle_utils import (
    click_match as _click_match,
    match as _match,
    screen_bgr as _screen_bgr,
)
from dctq_auto.vision.template_matching import match_template
from dctq_auto.vision.template_report import report_template_match
from dctq_auto.vision.template_store import get_templates


_DIALOG_NAMES = {
    _TEMPLATE_DIALOG_X: "Dialog chung",
    _TEMPLATE_DIALOG_HOAT_DONG: "Dialog Hoạt động",
    _TEMPLATE_DIALOG_TRO_LUC_TAN_THU: "Dialog Trợ lực Tân thủ",
    _TEMPLATE_DIALOG_CAP_NHAT_THONG_TIN: "Dialog Cập nhật thông tin tài khoản",
    _TEMPLATE_DIALOG_NHIEM_VU_HANG_NGAY: "Dialog Nhiệm vụ hằng ngày",
}


def close_knowned_dialog(
    self, account, device, ocr_client, log, screen_bgr
) -> bool:
    """Đóng dialog đã biết trên ảnh BGR được cung cấp; không tự chụp màn hình."""
    template_names = (
        _TEMPLATE_DIALOG_X,
        _TEMPLATE_DIALOG_HOAT_DONG,
        _TEMPLATE_DIALOG_TRO_LUC_TAN_THU,
        _TEMPLATE_DIALOG_CAP_NHAT_THONG_TIN,
        _TEMPLATE_DIALOG_NHIEM_VU_HANG_NGAY,
        _TEMPLATE_MAIN_SU_KIEN_TANG_QUA_HANG_NGAY,
        _TEMPLATE_MAIN_SU_KIEN_AN_CHO_TRONG_DE_THOAT,
        _TEMPLATE_MAIN_SU_KIEN_THOAT,
        _TEMPLATE_QUAN_SU_GIAO_TRANH_HOI_THANH,
        _TEMPLATE_QUAN_SU_TRANH_BA_HOI_THANH,
        _TEMPLATE_MAIN_HOAT_DONG,
    )
    templates = get_templates(template_names)
    if not self._wait_if_paused():
        return False

    for template_name in template_names:
        template = templates.get(template_name)
        if template is None:
            continue

        try:
            match = match_template(
                screen_bgr,
                template.image,
                threshold=template.threshold,
                method=template.method,
                search_rect=template.search_rect,
                grayscale=template.grayscale,
            )
        except (ValueError, cv2.error) as exc:
            log(
                f"[{account.display_name}] Lỗi matching template "
                f"{template.id}: {exc}"
            )
            continue

        if match is None:
            continue

        report_template_match(
            log,
            context=f"[{account.display_name}]",
            template=template,
            match=match,
        )

        if template_name ==_TEMPLATE_MAIN_HOAT_DONG:
            log(f"[{account.display_name}] Đang ở màn hình chính!")
            return True

        if template_name in ( _TEMPLATE_MAIN_SU_KIEN_TANG_QUA_HANG_NGAY, _TEMPLATE_MAIN_SU_KIEN_AN_CHO_TRONG_DE_THOAT, _TEMPLATE_MAIN_SU_KIEN_THOAT,):
            x, y = _click_match(device, match)
            dialog_name = "Tặng quà sự kiện1"
            log(
                f"[{account.display_name}] Đã phát hiện {dialog_name}; "
                f"click đóng màn hình tại ({x}, {y})."
            )
            time.sleep(4)
            return close_knowned_dialog(self, account, device, ocr_client, log, screen_bgr=_screen_bgr(device))
        else:
            x, y = _click_match(device, match)
            dialog_name = _DIALOG_NAMES.get(template_name, template_name)
            time.sleep(1.5)

        log(
            f"[{account.display_name}] Đã phát hiện {dialog_name}; "
            f"click đóng màn hình tại ({x}, {y})."
        )
        return False

    log(
        f"[{account.display_name}] Không phát hiện hộp thoại nào cả!"
    )
    return True
