"""Poller nhận diện trạng thái sự kiện Giáng sinh - Nhiệm vụ hằng ngày."""

from dctq_auto.config.constants import (
    _STEP_SU_KIEN_NOEL_NHIEM_VU_HANG_NGAY,
    _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_LOI_VAO,
    _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_MAN_HINH_CHINH,
    _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_MIEN_PHI,
    _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_THOAT,
)
from dctq_auto.config.step_registry import get_clone_step_registry
from dctq_auto.tasks.common.battle.battle_utils import match, screen_bgr
from dctq_auto.tasks.common.poller import BasePoller
from dctq_auto.vision.template_store import get_templates


class NoelDailyMissionPoller(BasePoller):
    """Chỉ chụp màn hình và nhận diện template theo trạng thái hiện tại."""

    name = get_clone_step_registry().get_label(_STEP_SU_KIEN_NOEL_NHIEM_VU_HANG_NGAY)

    templates = (
        _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_LOI_VAO,
        _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_MAN_HINH_CHINH,
        _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_MIEN_PHI,
        _TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_THOAT,
    )

    def __init__(self):
        super().__init__()
        self.state = "waiting_entry"
        self.loaded_templates = get_templates(self.templates)
        missing = [
            template_id for template_id in self.templates
            if self.loaded_templates.get(template_id) is None
        ]
        if missing:
            raise ValueError(
                f"Thiếu template Giáng sinh - Nhiệm vụ hằng ngày: {', '.join(missing)}"
            )

    def check(self, context) -> dict | None:
        """Nhận diện các template phù hợp với state; không thực hiện thao tác."""
        account = context["account"]
        log = context["log"]
        try:
            screen = screen_bgr(context["device"])
        except Exception as exc:
            log(
                f"[{account.display_name}] [Giáng sinh - Nhiệm vụ hằng ngày] "
                f"Không chụp được màn hình: {exc}"
            )
            return None

        if self.state == "waiting_entry":
            return {
                "man_hinh_chinh": match(
                    screen,
                    self.loaded_templates[_TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_MAN_HINH_CHINH],
                    account=account,
                    log=log,
                ),
                "loi_vao": match(
                    screen,
                    self.loaded_templates[_TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_LOI_VAO],
                    account=account,
                    log=log,
                ),
            }

        if self.state == "waiting_main":
            main = match(
                screen,
                self.loaded_templates[_TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_MAN_HINH_CHINH],
                account=account,
                log=log,
            )
            if main is None:
                return {"man_hinh_chinh": None}

            return {
                "man_hinh_chinh": main,
                "mien_phi": match(
                    screen,
                    self.loaded_templates[_TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_MIEN_PHI],
                    account=account,
                    log=log,
                ),
                "thoat": match(
                    screen,
                    self.loaded_templates[_TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_THOAT],
                    account=account,
                    log=log,
                ),
            }

        if self.state == "waiting_exit_disappear":
            return {
                "thoat": match(
                    screen,
                    self.loaded_templates[_TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_THOAT],
                    account=account,
                    log=log,
                ),
                "man_hinh_chinh": match(
                    screen,
                    self.loaded_templates[_TEMPLATE_NOEL_NHIEM_VU_HANG_NGAY_MAN_HINH_CHINH],
                    account=account,
                    log=log,
                ),
            }

        raise ValueError(
            f"State Giáng sinh - Nhiệm vụ hằng ngày không hợp lệ: {self.state}"
        )
