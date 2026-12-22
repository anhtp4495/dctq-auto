"""Poller nhận diện các state của Anh hùng liệt truyện Quân đoàn."""

from dctq_auto.config.constants import (
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_MAN_HINH_CHINH,
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_LOI_VAO,
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_CHON_LIET_TRUYEN,
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_XAC_NHAN,
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_CHON_AI,
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_VUOT_AI,
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_NHAN_THUONG,
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_THOAT,
    _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
)
from dctq_auto.config.constants import _STEP_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN
from dctq_auto.tasks.common.battle.battle_utils import match, screen_bgr
from dctq_auto.tasks.common.poller import BasePoller
from dctq_auto.vision.template_store import get_templates


_ENTRY_TEMPLATES = (
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_MAN_HINH_CHINH,
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_LOI_VAO,
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_CHON_LIET_TRUYEN,
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_XAC_NHAN,
)
_BATTLE_TEMPLATES = (
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_CHON_AI,
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_VUOT_AI,
)
_REWARD_TEMPLATES = (
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_NHAN_THUONG,
)
_EXIT_TEMPLATES = (
    _TEMPLATE_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN_THOAT,
    _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
)
_ALL_TEMPLATES = (
    *_ENTRY_TEMPLATES,
    *_BATTLE_TEMPLATES,
    *_REWARD_TEMPLATES,
    *_EXIT_TEMPLATES,
)


class HeroLegendPoller(BasePoller):
    """Chỉ quét template của state hiện tại; không click hay điều phối."""

    step_id = _STEP_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN
    states = ("entry", "battle", "reward", "exiting")

    def __init__(self):
        super().__init__()
        self.templates = get_templates(_ALL_TEMPLATES)

    def _match_state_templates(self, screen, template_names, context):
        matches = {}
        for template_name in template_names:
            found = match(
                screen,
                self.templates.get(template_name),
                account=context["account"],
                log=context["log"],
            )
            if found is not None:
                matches[template_name] = found
        return matches

    def check(self, context) -> dict | None:
        state = context["state"]
        if state not in self.states:
            raise ValueError(f"State Anh hùng liệt truyện không hợp lệ: {state}")

        try:
            screen = screen_bgr(context["device"])
        except Exception as exc:
            context["log"](
                f"[{context['account'].display_name}] "
                f"Không chụp được màn hình Anh hùng liệt truyện: {exc}"
            )
            return None

        if state == "entry":
            return self._match_state_templates(
                screen, _ENTRY_TEMPLATES, context
            )

        if state == "battle":
            return self._match_state_templates(
                screen, _BATTLE_TEMPLATES, context
            )

        if state == "reward":
            return self._match_state_templates(
                screen, _REWARD_TEMPLATES, context
            )

        return self._match_state_templates(
            screen, _EXIT_TEMPLATES, context
        )
