"""Poller dùng làm khung cho tác vụ nhận thưởng Dự đoán Tranh Bá Khu Vực."""

from dctq_auto.tasks.common.poller.base_poller import BasePoller


class RewardRegionalRankedBattlePredictionPoller(BasePoller):
    """Khai báo state và triển khai nhận diện cho tác vụ nhận thưởng."""

    # Thay các giá trị mẫu bằng thông tin nhận diện của tác vụ.
    name = "Nhận thưởng Dự đoán Tranh Bá Khu Vực"
    step_id = "reward_regional_ranked_battle_prediction"
    states = ("entry", "battle", "reward", "exiting")

    def check(self, context) -> dict:
        """Kiểm tra state hiện tại và trả về observation."""
        if context["state"] not in self.states:
            raise ValueError(
                f"State không hợp lệ: {context['state']}"
            )

        # TODO: Bổ sung nhận diện template theo từng state.
        return {}
