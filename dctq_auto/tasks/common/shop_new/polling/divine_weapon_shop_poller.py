"""Poller khung cho shop Thần Binh; hiện chưa có template nhận diện."""

from dctq_auto.tasks.common.poller import BasePoller


class DivineWeaponShopPoller(BasePoller):
    """Poller giữ vòng đời polling/running cho shop Thần Binh."""

    poll_interval = 0.8
    category_key = "shop_divine_weapon"

    def check(self, context) -> dict | None:
        """Chưa có template nên trả observation rỗng cho state runner xử lý."""
        return {}
