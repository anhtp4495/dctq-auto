"""Poller nhận diện trạng thái nhận thưởng Dự đoán Tranh Bá Khu Vực."""

from dctq_auto.config.constants import (
    _TEMPLATE_CHIEN_TRANH3_TRANH_BA_THE_GIOI,
    _TEMPLATE_MAIN_HOAT_DONG,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_HOI_THANH,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_LICH_SU_TRO_UY,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_LOI_VAO,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_NHAN_THUONG,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT_TRO_UY,
)
from dctq_auto.tasks.common.battle.battle_utils import match, screen_bgr
from dctq_auto.tasks.common.poller import BasePoller
from dctq_auto.vision.template_store import get_templates


class RewardRegionalRankedBattlePredictionPoller(BasePoller):
    """Chỉ nhận diện template thuộc state hiện tại."""

    name = "Nhận thưởng Dự đoán Tranh Bá Khu Vực"

    templates = (
        _TEMPLATE_CHIEN_TRANH3_TRANH_BA_THE_GIOI,
        _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_LOI_VAO,
        _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_LICH_SU_TRO_UY,
        _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_NHAN_THUONG,
        _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT,
        _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT_TRO_UY,
        _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_HOI_THANH,
        _TEMPLATE_MAIN_HOAT_DONG,
    )

    def __init__(self):
        super().__init__()
        self._templates = get_templates(self.templates)
        missing = [
            template_name
            for template_name in self.templates
            if self._templates.get(template_name) is None
        ]
        if missing:
            raise ValueError(
                "Thiếu template Nhận thưởng Dự đoán Tranh Bá Khu Vực: "
                + ", ".join(missing)
            )

    def _match(self, screen, template_name, context):
        return match(
            screen,
            self._templates[template_name],
            account=context["account"],
            log=context["log"],
        )

    def check(self, context) -> dict | None:
        """Chụp màn hình và quét template theo state."""
        state = context["state"]
        if state not in ("entry", "reward", "exiting"):
            raise ValueError(f"State không hợp lệ: {state}")

        try:
            screen = screen_bgr(context["device"])
        except Exception as exc:
            context["log"](
                f"[{context['account'].display_name}] "
                f"[Nhận thưởng Dự đoán Tranh Bá Khu Vực] "
                f"Không chụp được màn hình: {exc}"
            )
            return None

        if state == "entry":
            return {
                "chien_tranh_tranh_ba_the_gioi": self._match(
                    screen, _TEMPLATE_CHIEN_TRANH3_TRANH_BA_THE_GIOI, context
                ),
                "loi_vao": self._match(
                    screen, _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_LOI_VAO, context
                ),
                "lich_su_tro_uy": self._match(
                    screen, _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_LICH_SU_TRO_UY,
                    context,
                ),
            }

        if state == "reward":
            return {
                "nhan_thuong": self._match(
                    screen, _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_NHAN_THUONG,
                    context,
                )
            }

        return {
            "thoat": self._match(
                screen, _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT, context
            ),
            "thoat_tro_uy": self._match(
                screen, _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT_TRO_UY, context
            ),
            "hoi_thanh": self._match(
                screen, _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_HOI_THANH, context
            ),
            "main_hoat_dong": self._match(
                screen, _TEMPLATE_MAIN_HOAT_DONG, context
            ),
        }
