"""Poller nhận diện trạng thái khởi tạo sau đăng nhập."""

import time

from dctq_auto.config.constants import (
    _TEMPLATE_DIALOG_X,
    _TEMPLATE_DIALOG_HOAT_DONG,
    _TEMPLATE_DIALOG_TRO_LUC_TAN_THU,
    _TEMPLATE_DIALOG_CAP_NHAT_THONG_TIN,
    _TEMPLATE_MAIN_QUAN_SU,
    _TEMPLATE_MAIN_SU_KIEN_TANG_QUA_HANG_NGAY,
    _TEMPLATE_MAIN_SU_KIEN_AN_CHO_TRONG_DE_THOAT,
    _TEMPLATE_MAIN_SU_KIEN_THOAT,
    _TEMPLATE_QUAN_SU_GIAO_TRANH_LOI_VAO,
    _TEMPLATE_QUAN_SU_TRANH_BA_LOI_VAO,
)
from dctq_auto.tasks.common.battle.battle_utils import match
from dctq_auto.tasks.common.poller import BasePoller
from dctq_auto.vision.template_store import get_templates


_DIALOG_TEMPLATES = (
    _TEMPLATE_DIALOG_X,
    _TEMPLATE_DIALOG_HOAT_DONG,
    _TEMPLATE_DIALOG_TRO_LUC_TAN_THU,
    _TEMPLATE_DIALOG_CAP_NHAT_THONG_TIN,
)

_EVENT_TEMPLATES = (
    _TEMPLATE_MAIN_SU_KIEN_TANG_QUA_HANG_NGAY,
    _TEMPLATE_MAIN_SU_KIEN_AN_CHO_TRONG_DE_THOAT,
    _TEMPLATE_MAIN_SU_KIEN_THOAT,
)

_MENU_TEMPLATES = (
    _TEMPLATE_QUAN_SU_GIAO_TRANH_LOI_VAO,
    _TEMPLATE_QUAN_SU_TRANH_BA_LOI_VAO,
)


class PostLoginPoller(BasePoller):
    """Chỉ matching trên screen Runner cung cấp; không tự chụp màn hình."""

    name = "Khởi tạo sau đăng nhập"
    poll_interval = 0.5

    TEMPLATES_BY_STATE = {
        "loading": (_TEMPLATE_MAIN_QUAN_SU,),
        "claiming": (
            *_DIALOG_TEMPLATES,
            *_EVENT_TEMPLATES,
            *_MENU_TEMPLATES,
            _TEMPLATE_MAIN_QUAN_SU,
        ),
        "exiting": (
            _TEMPLATE_MAIN_QUAN_SU,
            *_MENU_TEMPLATES,
        ),
    }

    def __init__(self):
        super().__init__()
        template_names = tuple(dict.fromkeys(
            name
            for names in self.TEMPLATES_BY_STATE.values()
            for name in names
        ))
        self._templates = get_templates(template_names)
        missing = [
            name for name in template_names
            if self._templates.get(name) is None
        ]
        if missing:
            raise ValueError(
                "Thiếu template Post-login: " + ", ".join(missing)
            )

    def poll(self, context):
        """Polling trên screen hiện tại; không chụp màn hình trong Poller."""
        time.sleep(self.poll_interval)
        return self.check(context)

    def check(self, context) -> dict:
        screen = context.get("screen")
        if screen is None:
            raise ValueError("PostLoginPoller chưa được cung cấp screen.")

        state = context["state"]
        template_names = self.TEMPLATES_BY_STATE.get(state)
        if template_names is None:
            raise ValueError(f"State Post-login không hợp lệ: {state}")

        account = context["account"]
        log = context["log"]
        matches = {}

        # Giữ thứ tự ưu tiên: dialog -> sự kiện -> menu Chiến tranh/Tranh bá.
        for template_name in template_names:
            template = self._templates[template_name]
            matches[template_name] = match(
                screen,
                template,
                account=account,
                log=log,
            )

        return matches
