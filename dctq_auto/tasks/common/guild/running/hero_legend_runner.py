"""Runner khung cho tác vụ Anh hùng liệt truyện Quân đoàn."""

import logging


class HeroLegendRunner:
    """Giữ step ở trạng thái chưa hoàn tất cho tới khi có template."""

    def __init__(self, poller):
        self.poller = poller

    def run(self, context) -> bool:
        """Khai báo state đầu vào; chưa thực thi khi chưa có template."""
        account = context["account"]
        worker = context["worker"]
        device = context["device"]
        serial = (
            getattr(device, "_serial", None)
            or getattr(worker, "_serial", None)
            or "unknown-device"
        )
        poller_logger = logging.getLogger("dctq_auto.guild")

        context["state"] = "entry"
        message = (
            "Anh hùng liệt truyện chưa có template; "
            "chưa thể triển khai các state entry, battle, reward, exiting."
        )
        poller_logger.log_format(
            logging.ERROR,
            serial,
            account.display_name,
            context["label"],
            f"Kết thúc: failed - {message}",
        )
        context["log"](
            f"[{account.display_name}] "
            f"[{context['label']}] {message}"
        )
        self.poller.finish(context, "failed", message)
        return False
