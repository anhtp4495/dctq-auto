"""Poller khung cho tác vụ Anh hùng liệt truyện Quân đoàn."""

from dctq_auto.config.constants import _STEP_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN
from dctq_auto.config.step_registry import get_clone_step_registry
from dctq_auto.tasks.common.poller.base_poller import BasePoller


class HeroLegendPoller(BasePoller):
    """Khai báo các state; bổ sung nhận diện khi có template."""

    name = get_clone_step_registry().get_label(_STEP_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN)
    step_id = _STEP_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN
    states = ("entry", "battle", "reward", "exiting")

    def check(self, context) -> dict:
        """Chưa nhận diện vì tác vụ chưa có template."""
        if context["state"] not in self.states:
            raise ValueError(
                f"State Anh hùng liệt truyện không hợp lệ: {context['state']}"
            )
        return {}
