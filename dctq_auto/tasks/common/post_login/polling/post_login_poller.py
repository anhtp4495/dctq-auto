"""Poller nhận diện màn hình tải game và sự kiện Tặng quà hằng ngày."""

import time

from dctq_auto.config.constants import (
    _TEMPLATE_MAIN_QUAN_SU,
    _TEMPLATE_MAIN_SU_KIEN_AN_CHO_TRONG_DE_THOAT,
    _TEMPLATE_MAIN_SU_KIEN_TANG_QUA_HANG_NGAY,
    _TEMPLATE_MAIN_SU_KIEN_THOAT,
)
from dctq_auto.tasks.common.battle.battle_utils import match
from dctq_auto.tasks.common.poller import BasePoller
from dctq_auto.vision.template_store import get_templates


class PostLoginPoller(BasePoller):
    """Chỉ matching trên ảnh screen được Runner cung cấp; không tự chụp ảnh."""

    name = "Khởi tạo sau đăng nhập"
    poll_interval = 0.5

    TEMPLATE_NAMES = (
        _TEMPLATE_MAIN_QUAN_SU,
        _TEMPLATE_MAIN_SU_KIEN_TANG_QUA_HANG_NGAY,
        _TEMPLATE_MAIN_SU_KIEN_AN_CHO_TRONG_DE_THOAT,
        _TEMPLATE_MAIN_SU_KIEN_THOAT,
    )

    def __init__(self):
        super().__init__()
        self._templates = get_templates(self.TEMPLATE_NAMES)
        missing = [
            name for name in self.TEMPLATE_NAMES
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

        account = context["account"]
        log = context["log"]
        matches = {}

        for template_name in self.TEMPLATE_NAMES:
            template = self._templates[template_name]
            matches[template_name] = match(
                screen,
                template,
                account=account,
                log=log,
            )

        return matches
