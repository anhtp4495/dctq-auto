"""Poller khung cho tác vụ Giftcode trong Hoạt động - Phúc lợi."""

from dctq_auto.config.constants import _STEP_HOAT_DONG_PHUC_LOI_GIFFCODE
from dctq_auto.tasks.common.poller.base_poller import BasePoller


class GiftcodePoller(BasePoller):
    """Khai báo state và bổ sung nhận diện template cho Giftcode."""

    name = "Hoạt động - Phúc lợi - Giftcode"
    step_id = _STEP_HOAT_DONG_PHUC_LOI_GIFFCODE
    states = ("entry", "battle", "reward", "exiting")

    def check(self, context) -> dict:
        """Kiểm tra state hiện tại và trả observation; không thao tác thiết bị."""
        if context["state"] not in self.states:
            raise ValueError(
                f"State Giftcode không hợp lệ: {context['state']}"
            )

        # TODO: Bổ sung nhận diện template theo từng state.
        return {}
