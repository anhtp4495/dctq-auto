"""Poller nhận diện trạng thái Tranh Bá Khu Vực - Dự đoán."""

from dctq_auto.tasks.common.poller.base_poller import BasePoller


class RegionalRankedBattlePredictionPoller(BasePoller):
    """Poller khung; sẽ bổ sung template và nhận diện sau."""

    name = "Tranh Bá Khu Vực - Dự đoán"

    def check(self, context) -> dict | None:
        """Chưa có template nên tạm trả observation rỗng."""
        return {}
