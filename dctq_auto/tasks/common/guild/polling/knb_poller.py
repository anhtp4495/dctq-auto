"""Poller đóng góp KNB theo các state entry, donate và exiting."""

from dctq_auto.config.constants import (
    _STEP_QUAN_DOAN_DONG_GOP_KNB,
    _TEMPLATE_QUAN_DOAN_CHUA_DU_DIEU_KIEN_DONG_GOP_KNB,
    _TEMPLATE_QUAN_DOAN_DONG_GOP_10_KNB,
    _TEMPLATE_QUAN_DOAN_DONG_GOP_20_KNB,
    _TEMPLATE_QUAN_DOAN_DONG_GOP_KNB,
    _TEMPLATE_QUAN_DOAN_DONG_MAN_HINH_GOP_KNB,
    _TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH,
)
from dctq_auto.tasks.common.battle.battle_utils import match, screen_bgr
from dctq_auto.tasks.common.poller import BasePoller


class KnbPoller(BasePoller):
    poll_interval = 0.8
    step_id = _STEP_QUAN_DOAN_DONG_GOP_KNB
    category_key = "dong_gop_knb"

    def check(self, context) -> dict:
        state = context["state"]
        if state == "entry":
            template = context["templates"].get(_TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH)
            if template is None:
                raise ValueError(
                    f"Thiếu template {_TEMPLATE_QUAN_DOAN_MAN_HINH_CHINH}"
                )

            screen = screen_bgr(context["device"])
            entry_match = match(
                screen,
                template,
                account=context["account"],
                log=context["log"],
            )
            return {"entry_match": entry_match}

        if state == "donate":
            screen = screen_bgr(context["device"])

            insufficient_template = context["templates"].get(
                _TEMPLATE_QUAN_DOAN_CHUA_DU_DIEU_KIEN_DONG_GOP_KNB
            )
            if insufficient_template is None:
                raise ValueError(
                    "Thiếu template "
                    f"{_TEMPLATE_QUAN_DOAN_CHUA_DU_DIEU_KIEN_DONG_GOP_KNB}"
                )

            insufficient_conditions = match(
                screen,
                insufficient_template,
                account=context["account"],
                log=context["log"],
            )
            if insufficient_conditions is not None:
                return {"insufficient_conditions": insufficient_conditions}

            for template_name in (
                _TEMPLATE_QUAN_DOAN_DONG_GOP_10_KNB,
                _TEMPLATE_QUAN_DOAN_DONG_GOP_20_KNB,
                _TEMPLATE_QUAN_DOAN_DONG_GOP_KNB,
            ):
                template = context["templates"].get(template_name)
                if template is None:
                    raise ValueError(f"Thiếu template {template_name}")

                donate_match = match(
                    screen,
                    template,
                    account=context["account"],
                    log=context["log"],
                )
                if donate_match is not None:
                    return {"donate": donate_match}

            return {"donate": None}

        if state == "exiting":
            template = context["templates"].get(
                _TEMPLATE_QUAN_DOAN_DONG_MAN_HINH_GOP_KNB
            )
            if template is None:
                raise ValueError(
                    f"Thiếu template {_TEMPLATE_QUAN_DOAN_DONG_MAN_HINH_GOP_KNB}"
                )

            screen = screen_bgr(context["device"])
            close_match = match(
                screen,
                template,
                account=context["account"],
                log=context["log"],
            )
            return {"close_donation_screen": close_match}

        raise ValueError(f"State đóng góp KNB không hợp lệ: {state}")
