"""Poller nhận diện trạng thái sự kiện Sa Bàn Diễn Võ."""

from dctq_auto.config.constants import (
    _STEP_SU_KIEN_SA_BAN_DIEN_VO,
    _TEMPLATE_MAIN_SA_BAN_DIEN_VO,
    _TEMPLATE_SA_BAN_DIEN_VO_HOI_THANH,
    _TEMPLATE_SA_BAN_DIEN_VO_LOI_VAO,
    _TEMPLATE_SA_BAN_DIEN_VO_MAN_HINH_CHINH,
    _TEMPLATE_SA_BAN_DIEN_VO_TRO_VE,
    _TEMPLATE_SA_BAN_DIEN_VO_MIEN_PHI,
    _TEMPLATE_SA_BAN_DIEN_VO_THOAT,
)
from dctq_auto.config.step_registry import get_clone_step_registry
from dctq_auto.tasks.common.battle.battle_utils import match, screen_bgr
from dctq_auto.tasks.common.poller import BasePoller
from dctq_auto.vision.template_store import get_templates


class MilitaryTerrainModelPoller(BasePoller):
    """Chỉ chụp màn hình và nhận diện template theo trạng thái hiện tại."""

    name = get_clone_step_registry().get_label(_STEP_SU_KIEN_SA_BAN_DIEN_VO)

    templates = (
        _TEMPLATE_MAIN_SA_BAN_DIEN_VO,
        _TEMPLATE_SA_BAN_DIEN_VO_LOI_VAO,
        _TEMPLATE_SA_BAN_DIEN_VO_MAN_HINH_CHINH,
        _TEMPLATE_SA_BAN_DIEN_VO_TRO_VE,
        _TEMPLATE_SA_BAN_DIEN_VO_MIEN_PHI,
        _TEMPLATE_SA_BAN_DIEN_VO_THOAT,
        _TEMPLATE_SA_BAN_DIEN_VO_HOI_THANH,
    )

    def __init__(self):
        super().__init__()
        self.state = "waiting_main_entry"
        self.tro_ve_clicked = False
        self.loaded_templates = get_templates(self.templates)
        missing = [
            template_id for template_id in self.templates
            if self.loaded_templates.get(template_id) is None
        ]
        if missing:
            raise ValueError(f"Thiếu template Sa Bàn Diễn Võ: {', '.join(missing)}")

    def check(self, context) -> dict | None:
        """Nhận diện các template phù hợp với state; không thực hiện thao tác."""
        account = context["account"]
        try:
            screen = screen_bgr(context["device"])
        except Exception as exc:
            context["log"](
                f"[{account.display_name}] [Sa bàn diễn võ] "
                f"Không chụp được màn hình: {exc}"
            )
            return None

        if self.state == "waiting_main_entry":
            found = match(
                screen,
                self.loaded_templates[_TEMPLATE_MAIN_SA_BAN_DIEN_VO],
                account=account,
                log=context["log"],
            )
            main = match(
                screen,
                self.loaded_templates[_TEMPLATE_SA_BAN_DIEN_VO_MAN_HINH_CHINH],
                account=account,
                log=context["log"],
            )
            loi_vao = match(
                screen,
                self.loaded_templates[_TEMPLATE_SA_BAN_DIEN_VO_LOI_VAO],
                account=account,
                log=context["log"],
            )
            return {
                "main_sa_ban_dien_vo": found,
                "man_hinh_chinh": main,
                "loi_vao": loi_vao,
            }

        if self.state == "waiting_entry":
            main = match(
                screen,
                self.loaded_templates[_TEMPLATE_SA_BAN_DIEN_VO_MAN_HINH_CHINH],
                account=account,
                log=context["log"],
            )
            loi_vao = match(
                screen,
                self.loaded_templates[_TEMPLATE_SA_BAN_DIEN_VO_LOI_VAO],
                account=account,
                log=context["log"],
            )
            return {
                "man_hinh_chinh": main,
                "loi_vao": loi_vao,
            }

        if self.state == "waiting_main":
            main = match(
                screen,
                self.loaded_templates[_TEMPLATE_SA_BAN_DIEN_VO_MAN_HINH_CHINH],
                account=account,
                log=context["log"],
            )
            if main is None:
                return {"man_hinh_chinh": None}

            observation = {"man_hinh_chinh": main}
            if not self.tro_ve_clicked:
                observation["tro_ve"] =  match(
                    screen,
                    self.loaded_templates[_TEMPLATE_SA_BAN_DIEN_VO_TRO_VE],
                    account=account,
                    log=context["log"],
                )
            observation["mien_phi"] = match(
                screen,
                self.loaded_templates[_TEMPLATE_SA_BAN_DIEN_VO_MIEN_PHI],
                account=account,
                log=context["log"],
            )
            observation["thoat"] = match(
                screen,
                self.loaded_templates[_TEMPLATE_SA_BAN_DIEN_VO_THOAT],
                account=account,
                log=context["log"],
            )
            return observation

        if self.state == "waiting_exit_disappear":
            found = match(
                screen,
                self.loaded_templates[_TEMPLATE_SA_BAN_DIEN_VO_THOAT],
                account=account,
                log=context["log"],
            )
            return {"thoat": found}

        if self.state == "waiting_hoi_thanh":
            found = match(
                screen,
                self.loaded_templates[_TEMPLATE_SA_BAN_DIEN_VO_HOI_THANH],
                account=account,
                log=context["log"],
            )
            return {"hoi_thanh": found}

        if self.state == "waiting_return":
            found = match(
                screen,
                self.loaded_templates[_TEMPLATE_MAIN_SA_BAN_DIEN_VO],
                account=account,
                log=context["log"],
            )
            return {"main_sa_ban_dien_vo": found}

        return {}
