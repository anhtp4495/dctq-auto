"""Poller nhận diện trạng thái sự kiện Giáng sinh - Nhiệm vụ hằng ngày."""

from dctq_auto.config.constants import (
    _STEP_SU_KIEN_NOEL_NHIEM_VU_HANG_NGAY,
    _TEMPLATE_MAIN_HOAT_DONG,
    _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_AN_CHO_TRONG_DE_THOAT,
    _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_CHUA_DAT,
    _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_HOI_THANH,
    _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_LOI_VAO,
    _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_LOI_VAO_NHIEM_VU,
    _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_MAN_HINH_CHINH,
    _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_NHAN_THUONG,
    _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_THOAT,
)
from dctq_auto.config.step_registry import get_clone_step_registry
from dctq_auto.tasks.common.battle.battle_utils import match, screen_bgr
from dctq_auto.tasks.common.poller import BasePoller
from dctq_auto.vision.template_store import get_templates


class NoelDailyMissionPoller(BasePoller):
    """Chỉ chụp màn hình và nhận diện template theo state do runner cung cấp."""

    name = get_clone_step_registry().get_label(_STEP_SU_KIEN_NOEL_NHIEM_VU_HANG_NGAY)

    templates = (
        _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_LOI_VAO,
        _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_LOI_VAO_NHIEM_VU,
        _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_MAN_HINH_CHINH,
        _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_NHAN_THUONG,
        _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_CHUA_DAT,
        _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_AN_CHO_TRONG_DE_THOAT,
        _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_HOI_THANH,
        _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_THOAT,
        _TEMPLATE_MAIN_HOAT_DONG,
    )

    def __init__(self):
        super().__init__()
        self._templates = get_templates(self.templates)
        missing = [
            template_name for template_name in self.templates
            if self._templates.get(template_name) is None
        ]
        if missing:
            raise ValueError(
                f"Thiếu template Giáng sinh - Nhiệm vụ hằng ngày: {', '.join(missing)}"
            )

    def check(self, context) -> dict | None:
        """Chụp màn hình và chỉ nhận diện template thuộc state hiện tại."""
        account = context["account"]
        state = context["state"]
        log = context["log"]

        try:
            screen = screen_bgr(context["device"])
        except Exception as exc:
            log(
                f"[{account.display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
                f"Không chụp được màn hình: {exc}"
            )
            return None

        if state == "entry":
            return {
                "loi_vao": match(
                    screen, self._templates[_TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_LOI_VAO],
                    account=account, log=log,
                ),
                "loi_vao_nhiem_vu": match(
                    screen, self._templates[_TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_LOI_VAO_NHIEM_VU],
                    account=account, log=log,
                ),
                "man_hinh_chinh": match(
                    screen, self._templates[_TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_MAN_HINH_CHINH],
                    account=account, log=log,
                ),
            }

        if state == "nhan_thuong":
            return {
                "nhan_thuong": match(
                    screen, self._templates[_TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_NHAN_THUONG],
                    account=account, log=log,
                ),
                "chua_dat": match(
                    screen, self._templates[_TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_CHUA_DAT],
                    account=account, log=log,
                ),
                "an_cho_trong_de_thoat": match(
                    screen, self._templates[_TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_AN_CHO_TRONG_DE_THOAT],
                    account=account, log=log,
                ),
            }

        if state == "exiting":
            return {
                "hoi_thanh": match(
                    screen, self._templates[_TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_HOI_THANH],
                    account=account, log=log,
                ),
                "thoat": match(
                    screen, self._templates[_TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_THOAT],
                    account=account, log=log,
                ),
                "main_hoat_dong": match(
                    screen, self._templates[_TEMPLATE_MAIN_HOAT_DONG],
                    account=account, log=log,
                ),
            }

        raise ValueError(
            f"State Giáng sinh - Nhiệm vụ hằng ngày không hợp lệ: {state}"
        )
