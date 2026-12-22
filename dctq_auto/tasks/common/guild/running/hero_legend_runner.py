"""Runner khung cho tác vụ Anh hùng liệt truyện Quân đoàn."""


class HeroLegendRunner:
    """Giữ step ở trạng thái chưa hoàn tất cho tới khi có template."""

    def __init__(self, poller):
        self.poller = poller

    def run(self, context) -> bool:
        """Khai báo state đầu vào; chưa thực thi khi chưa có template."""
        context["state"] = "entry"
        message = (
            "Anh hùng liệt truyện chưa có template; "
            "chưa thể triển khai các state entry, battle, reward, exiting."
        )
        context["log"](
            f"[{context['account'].display_name}] "
            f"[{context['label']}] {message}"
        )
        self.poller.finish(context, "failed", message)
        return False
