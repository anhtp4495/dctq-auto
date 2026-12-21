"""Poller nhận diện trạng thái sự kiện Tặng quà hằng ngày."""

from dctq_auto.config.constants import (
    _TEMPLATE_MAIN_HOAT_DONG,
    _TEMPLATE_MAIN_SU_KIEN_AN_CHO_TRONG_DE_THOAT,
    _TEMPLATE_MAIN_SU_KIEN_TANG_QUA_HANG_NGAY,
    _TEMPLATE_MAIN_SU_KIEN_THOAT,
)
from dctq_auto.tasks.common.battle.battle_utils import match, screen_bgr
from dctq_auto.tasks.common.poller import BasePoller
from dctq_auto.vision.template_store import get_templates


class DailyGiftPoller(BasePoller):
    """Chỉ nhận diện template theo state do runner cung cấp."""

    name = "Tặng quà hằng ngày"

    templates = (
        _TEMPLATE_MAIN_SU_KIEN_TANG_QUA_HANG_NGAY,
        _TEMPLATE_MAIN_SU_KIEN_AN_CHO_TRONG_DE_THOAT,
        _TEMPLATE_MAIN_SU_KIEN_THOAT,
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
                f"Thiếu template Tặng quà hằng ngày: {', '.join(missing)}"
            )

    def check(self, context) -> dict | None:
        """Chụp màn hình và trả về các kết quả nhận diện của state hiện tại."""
        account = context["account"]
        state = context["state"]
        log = context["log"]

        try:
            screen = screen_bgr(context["device"])
        except Exception as exc:
            log(
                f"[{account.display_name}] [Tặng quà hằng ngày] "
                f"Không chụp được màn hình: {exc}"
            )
            return None

        if state == "entry":
            return {
                "tang_qua_hang_ngay": match(
                    screen,
                    self._templates[_TEMPLATE_MAIN_SU_KIEN_TANG_QUA_HANG_NGAY],
                    account=account,
                    log=log,
                ),
                "main_hoat_dong": match(
                    screen,
                    self._templates[_TEMPLATE_MAIN_HOAT_DONG],
                    account=account,
                    log=log,
                ),
            }

        if state == "mien_phi":
            return {
                "an_cho_trong_de_thoat": match(
                    screen,
                    self._templates[
                        _TEMPLATE_MAIN_SU_KIEN_AN_CHO_TRONG_DE_THOAT
                    ],
                    account=account,
                    log=log,
                ),
                "tang_qua_hang_ngay": match(
                    screen,
                    self._templates[_TEMPLATE_MAIN_SU_KIEN_TANG_QUA_HANG_NGAY],
                    account=account,
                    log=log,
                ),
            }

        if state == "exiting":
            return {
                "thoat": match(
                    screen,
                    self._templates[_TEMPLATE_MAIN_SU_KIEN_THOAT],
                    account=account,
                    log=log,
                ),
                "an_cho_trong_de_thoat": match(
                    screen,
                    self._templates[
                        _TEMPLATE_MAIN_SU_KIEN_AN_CHO_TRONG_DE_THOAT
                    ],
                    account=account,
                    log=log,
                ),
                "main_hoat_dong": match(
                    screen,
                    self._templates[_TEMPLATE_MAIN_HOAT_DONG],
                    account=account,
                    log=log,
                ),
            }

        raise ValueError(f"State Tặng quà hằng ngày không hợp lệ: {state}")
