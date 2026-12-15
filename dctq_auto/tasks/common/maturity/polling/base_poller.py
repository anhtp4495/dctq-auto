"""Lớp cơ sở cho các poller của Trưởng Thành."""

import time


class BaseMaturityPoller:
    """Định nghĩa polling và cập nhật tiến trình dùng chung."""

    poll_interval = 1.0
    category_key = ""
    progress_steps = ()

    def __init__(self):
        self.waiting_for_main = False
        self._progress_id = None
        self._progress_current = 0
        self._completed_steps = set()
        self._logged_started = False
        self._logged_finished = False

    def _ensure_progress(self, context) -> None:
        """Tạo tiến trình riêng cho category khi poller bắt đầu chạy."""
        if self._progress_id is not None:
            return

        if not self._logged_started:
            account = context["account"].display_name
            serial = context["worker"]._serial or "unknown-device"
            label = context.get("label", self.category_key)
            logging.getLogger("dctq_auto.poller").info(
                "[%s] [%s] | %s - Bắt đầu", serial, account, label
            )
            self._logged_started = True

        process_id = context.get("process_id")
        if process_id:
            self._progress_id = process_id
            return

        worker = context["worker"]
        label = context.get("label", self.category_key)
        self._progress_id = worker.UpdateOrCreateProcessProgress(
            name=f"Nhiệm vụ hằng ngày - {label}",
            status="running",
            current=0,
            total=1,
            message=f"Đang xử lý {label}",
            parent_id=context.get("parent_process_id"),
        )

    def has_completed_action(self, key: str) -> bool:
        """Cho biết một hành động đã được click và ghi nhận hay chưa."""
        return key in self._completed_steps

    def record_action(self, key: str, context) -> None:
        """Ghi nhận thao tác; tiến trình đếm số lần nhận Miễn phí."""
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
        """Cập nhật tiến trình và ghi log kết thúc đúng một lần."""
        self._ensure_progress(context)
        context["worker"].UpdateProcessStatus(self._progress_id, status)
        if self._logged_finished:
            return

        account = context["account"].display_name
        serial = context["worker"]._serial or "unknown-device"
        label = context.get("label", self.category_key)
        normalized_status = {
            "done": "success", "success": "success", "failed": "failed",
            "stopped": "stopped", "skipped": "skipped", "ignored": "skipped",
        }.get(status, str(status))
        logger = logging.getLogger("dctq_auto.poller")
        message_text = f"[{serial}] [{account}] | {label} - Kết thúc: {normalized_status}"
        if normalized_status == "failed" and message:
            message_text += f". Lỗi: {message}"
        if normalized_status == "failed":
            logger.error(message_text)
        else:
            logger.info(message_text)
        self._logged_finished = True

    def poll(self, context) -> dict | None:
        """Chờ một nhịp, kiểm tra trạng thái tạm dừng rồi lấy observation."""
        self._ensure_progress(context)
        if not context["worker"]._wait_if_paused():
            context["log"](
                f"[{context['account'].display_name}] "
                "Đã dừng khi polling Trưởng Thành."
            )
            self.finish(context, "stopped", "Đã dừng")
            return None

        time.sleep(self.poll_interval)
        observation = self.check(context)
        if observation is None:
            self.finish(context, "failed", "Không chụp được màn hình")
        return observation

    def check(self, context) -> dict | None:
        """Lớp con triển khai nhận diện trạng thái."""
        raise NotImplementedError
