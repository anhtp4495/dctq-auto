"""Lớp cơ sở dùng chung cho các poller."""

import time
import logging


class BasePoller:
    """Định nghĩa polling và cập nhật tiến trình dùng chung."""

    poll_interval = 0.3
    log_poll_timing = False
    name = ""
    category_key = ""
    progress_steps = ()

    def __init__(self):
        self.waiting_for_main = False
        self._progress_id = None
        self._progress_current = 0
        self._completed_steps = set()

    def _ensure_progress(self, context) -> None:
        """Tạo tiến trình riêng khi poller bắt đầu chạy."""
        if self._progress_id is not None:
            return

        process_id = context.get("process_id")
        if process_id:
            self._progress_id = process_id
            context["worker"].UpdateProcessStatus(process_id, "running")
            return

        worker = context["worker"]
        progress_name = context.get("progress_name") or self.name
        self._progress_id = worker.UpdateOrCreateProcessProgress(
            name=progress_name,
            status="running",
            current=0,
            total=1,
            message=f"Đang xử lý {progress_name}",
            parent_id=context.get("parent_process_id"),
        )

    def start(self, context) -> None:
        """Ghi log bắt đầu polling."""
        logging.getLogger("dctq_auto.poller").log_format(
            logging.INFO,
            context["worker"]._serial or "unknown-device",
            context["account"].display_name,
            context.get("label", self.name or self.category_key),
            "Bắt đầu",
        )

    def has_completed_action(self, key: str) -> bool:
        """Cho biết một hành động đã được ghi nhận hay chưa."""
        return key in self._completed_steps

    def record_action(self, key: str, context) -> None:
        """Ghi nhận thao tác và cập nhật tiến trình."""
        self._ensure_progress(context)
        if key != "mien_phi":
            self._completed_steps.add(key)
            return

        self._progress_current = min(10, self._progress_current + 1)
        total = max(self._progress_current, 1)
        context["worker"].UpdateProcessInfo(
            self._progress_id,
            current=self._progress_current,
            total=total,
        )

    def finish(self, context, status: str, message: str) -> None:
        """Cập nhật trạng thái kết thúc của tiến trình."""
        self._ensure_progress(context)
        context["worker"].UpdateProcessStatus(self._progress_id, status)
        if context.get("log_poller_lifecycle"):
            normalized_status = {
                "done": "success", "success": "success", "failed": "failed",
                "stopped": "stopped", "skipped": "skipped", "ignored": "skipped",
            }.get(status, str(status))
            logging.getLogger("dctq_auto.poller").log_format(
                logging.ERROR if normalized_status == "failed" else logging.INFO,
                context["worker"]._serial or "unknown-device",
                context["account"].display_name,
                context.get("label", self.category_key),
                f"Kết thúc: {normalized_status}"
                + (
                    f". Lỗi: {message}"
                    if normalized_status == "failed" and message
                    else ""
                ),
            )

    def poll(self, context) -> dict | None:
        """Chờ một nhịp, kiểm tra trạng thái tạm dừng rồi lấy observation."""
        self._ensure_progress(context)
        if not context["worker"]._wait_if_paused():
            context["log"](
                f"[{context['account'].display_name}] "
                "Đã dừng khi polling."
            )
            self.finish(context, "stopped", "Đã dừng")
            return None

        sleep_started = time.perf_counter()
        time.sleep(self.poll_interval)
        sleep_elapsed = time.perf_counter() - sleep_started

        check_started = time.perf_counter()
        observation = self.check(context)
        check_elapsed = time.perf_counter() - check_started

        if self.log_poll_timing:
            context["log"](
                f"[{context['account'].display_name}] "
                f"[{context.get('label', self.name or self.category_key)}] "
                f"Poll timing: sleep={sleep_elapsed:.3f}s, "
                f"check={check_elapsed:.3f}s, "
                f"total={sleep_elapsed + check_elapsed:.3f}s."
            )

        if observation is None:
            self.finish(context, "failed", "Không chụp được màn hình")
        return observation

    def check(self, context) -> dict | None:
        """Lớp con triển khai nhận diện trạng thái."""
        raise NotImplementedError
