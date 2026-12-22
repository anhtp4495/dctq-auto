"""Template poller dùng làm khung cho poller của tác vụ mới."""

from dctq_auto.tasks.common.poller.base_poller import BasePoller


class TemplatePoller(BasePoller):
    """Khai báo state và triển khai nhận diện cho tác vụ mới."""

    # Thay các giá trị mẫu bằng thông tin của tác vụ.
    name = "Tên tác vụ"
    step_id = "step_id"
    states = ("entry", "battle", "reward", "exiting")

    def check(self, context) -> dict:
        """Kiểm tra state hiện tại và trả về observation."""
        if context["state"] not in self.states:
            raise ValueError(
                f"State không hợp lệ: {context['state']}"
            )

        # TODO: Bổ sung nhận diện template theo từng state.
        return {}
