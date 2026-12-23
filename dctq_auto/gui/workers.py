"""Background workers for GUI actions."""

import logging
import re
import shlex
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from threading import Event
from PySide6.QtCore import QThread, Signal

from dctq_auto.adb.client import AdbClient
from dctq_auto.tasks.activity.worker import ActivityWorkerMixin
from dctq_auto.progress import ProgressInfo, ProgressManager, ProgressStatus

logger = logging.getLogger(__name__)


class BotWorker(
    ActivityWorkerMixin,
    QThread,
):
    """Run configured tasks through ADB."""

    log_message = Signal(str)
    progress_changed = Signal(int, int, str)
    task_progress_changed = Signal(str, str, int, int)
    task_progress_item_added = Signal(str, int)
    clone_account_result = Signal(str, bool)
    clone_account_status = Signal(str, str)
    progress_info_added = Signal(object)
    progress_info_changed = Signal(object)
    stage_number_changed = Signal(int)
    unsupported_resolution = Signal(str, str)
    login_template_error = Signal(str, str)

    def __init__(
        self,
        serial: str | None,
        screenshot_dir: Path,
        config: dict,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._serial = serial
        self._screenshot_dir = screenshot_dir
        self._config = config
        self._resume_event = Event()
        self._resume_event.set()
        self._progress_total = 1
        self._progress_completed = 0
        self.progress_manager = ProgressManager()
        self._progress_root_id: str | None = None
        self._current_process_ids: dict[str, str] = {}
        self._regional_ranked_prediction_cache: dict = {}
        self._progress_items_by_key: dict[tuple[str, str], str] = {}
        self._progress_accounts: dict[str, str] = {}
        self._active_progress_account_id: str | None = None
        self._progress_failed = False
        self._clone_progress_steps_only = False
        self._clone_progress_force_emit = False

    def _ensure_progress_root(self) -> ProgressInfo:
        """Create the root item lazily so each worker run owns one progress tree."""
        if self._progress_root_id is None:
            root = self.progress_manager.add(
                ProgressInfo(name="Tiến trình", category="standalone")
            )
            self._progress_root_id = root.id
            self.progress_info_added.emit(replace(root))
        root = self.progress_manager.get(self._progress_root_id)
        assert root is not None
        return root

    def _emit_progress_item(self, item: ProgressInfo) -> None:
        self.progress_info_changed.emit(replace(item))

    def SearchProcessInfo(self, process_id: str) -> ProgressInfo | None:
        """Find a registered progress item by its ID."""
        return self.progress_manager.get(process_id)

    def UpdateProcessMessage(self, process_id: str, message: str) -> bool:
        """Update an existing progress item's message and notify the GUI."""
        item = self.SearchProcessInfo(process_id)
        if item is None:
            return False

        item = self.progress_manager.update(item.id, message=message)
        self._emit_progress_item(item)
        return True

    def UpdateProcessStatus(
        self, process_id: str, status: ProgressStatus | str
    ) -> bool:
        """Update an existing progress item's status and notify the GUI."""
        item = self.SearchProcessInfo(process_id)
        if item is None:
            return False

        item = self.progress_manager.update(item.id, status=status)
        self._emit_progress_item(item)
        return True

    def UpdateProcessInfo(
        self, process_id: str, current: int, total: int,
    ) -> bool:
        """Update an existing progress item's status and notify the GUI."""
        item = self.SearchProcessInfo(process_id)
        if item is None:
            return False

        item = self.progress_manager.update(item.id, current=max(0, current), total=max(0, total))
        self._emit_progress_item(item)
        return True

    def _emit_overall_progress(
        self, completed: int, total: int, message: str
    ) -> None:
        """Update the unified root progress and retain the legacy GUI signal."""
        root = self._ensure_progress_root()
        changes = {
            "current": max(0, completed),
            "total": max(0, total),
            "message": message,
        }
        if root.status in (ProgressStatus.PENDING, ProgressStatus.PAUSED):
            changes["status"] = ProgressStatus.RUNNING
        updated = self.progress_manager.update(root.id, **changes)
        self._emit_progress_item(updated)
        self.progress_changed.emit(completed, total, message)

    def _get_progress_task_name(self, name: str) -> str:
        """Remove the active Clone account prefix from a child task label."""
        account_id = self._active_progress_account_id
        if account_id is None:
            return name
        account = self.progress_manager.get(account_id)
        if account is None:
            return name
        account_name = account.account or account.name
        prefix = f"{account_name} - "
        return name[len(prefix):] if name.startswith(prefix) else name

    def UpdateOrCreateProcessProgress(
        self,
        name: str,
        status: ProgressStatus | str,
        current: int,
        total: int,
        message: str | None = None,
        parent_id: str | None = None,
    ) -> str:
        """Update an existing progress item or create it, returning its ID."""
        if parent_id is None:
            parent_id = self._active_progress_account_id or self._ensure_progress_root().id

        task_name = self._get_progress_task_name(name)
        key = (parent_id, task_name)
        progress_id = self._progress_items_by_key.get(key)

        status_map = {
            "pending": ProgressStatus.PENDING,
            "running": ProgressStatus.RUNNING,
            "done": ProgressStatus.SUCCESS,
            "success": ProgressStatus.SUCCESS,
            "failed": ProgressStatus.FAILED,
            "ignored": ProgressStatus.SKIPPED,
            "skipped": ProgressStatus.SKIPPED,
            "stopped": ProgressStatus.STOPPED,
        }
        progress_status = (
            status_map.get(status, ProgressStatus.RUNNING)
            if isinstance(status, str) else status
        )
        progress_message = task_name if message is None else message
        changes = {
            "status": progress_status,
            "current": max(0, current),
            "total": max(0, total),
            "message": progress_message,
            "error": (
                "Tác vụ thất bại"
                if progress_status == ProgressStatus.FAILED else None
            ),
        }

        if progress_id is None:
            item = self.progress_manager.add(
                ProgressInfo(
                    id=f"task-{len(self._progress_items_by_key) + 1}",
                    parent_id=parent_id,
                    name=task_name,
                    category="standalone",
                    **changes,
                )
            )
            self._progress_items_by_key[key] = item.id
            self.progress_info_added.emit(replace(item))
        else:
            item = self.progress_manager.update(progress_id, **changes)
            self._emit_progress_item(item)

        return item.id

    def _emit_task_progress(
        self, name: str, state: str, current: int, total: int,
        message: str | None = None,
    ) -> None:
        """Update a task node and retain the existing task progress signal."""
        if self._clone_progress_steps_only and not self._clone_progress_force_emit:
            self.task_progress_changed.emit(name, state, current, total)
            return
        self.UpdateOrCreateProcessProgress(
            name=name,
            status=state,
            current=current,
            total=total,
            message=message,
        )
        self.task_progress_changed.emit(name, state, current, total)

        # Keep the Clone account row informative while its child task runs.
        account_id = self._active_progress_account_id
        if account_id is not None:
            account_message = {
                "running": f"Đang chạy: {name}",
                "done": f"Hoàn thành: {name}",
                "success": f"Hoàn thành: {name}",
                "failed": f"Thất bại: {name}",
                "ignored": f"Đã bỏ qua: {name}",
                "skipped": f"Đã bỏ qua: {name}",
                "stopped": f"Đã dừng: {name}",
            }.get(state, f"Đang xử lý: {name}")
            account_item = self.progress_manager.get(account_id)
            if account_item is not None:
                account_item = self.progress_manager.update(
                    account_id, message=account_message
                )
                self._emit_progress_item(account_item)

    def _emit_clone_step_progress(
        self, name: str, state: str, current: int, total: int
    ) -> None:
        """Emit one selected Clone step while suppressing internal progress nodes."""
        previous = self._clone_progress_force_emit
        self._clone_progress_force_emit = True
        try:
            self._emit_task_progress(name, state, current, total)
        finally:
            self._clone_progress_force_emit = previous

    def _add_task_progress_item(self, name: str, total: int) -> None:
        """Register a pending task row while preserving the legacy list signal."""
        if self._clone_progress_steps_only:
            self.task_progress_item_added.emit(name, total)
            return
        root = self._ensure_progress_root()
        parent_id = self._active_progress_account_id or root.id
        task_name = self._get_progress_task_name(name)
        key = (parent_id, task_name)
        progress_id = self._progress_items_by_key.get(key)
        if progress_id is None:
            item = self.progress_manager.add(
                ProgressInfo(
                    id=f"task-{len(self._progress_items_by_key) + 1}",
                    parent_id=parent_id,
                    name=task_name,
                    category="standalone",
                    current=0,
                    total=max(0, total),
                    message=task_name,
                )
            )
            self._progress_items_by_key[key] = item.id
            self.progress_info_added.emit(replace(item))
        self.task_progress_item_added.emit(name, total)

    def _emit_clone_account_status(self, display_name: str, state: str) -> None:
        """Represent each Clone account as a child of the run progress."""
        root = self._ensure_progress_root()
        account_id = self._progress_accounts.get(display_name)
        status = (
            ProgressStatus.RUNNING if state == "running"
            else ProgressStatus.SKIPPED if state == "disabled"
            else ProgressStatus.PENDING
        )
        if account_id is None:
            item = self.progress_manager.add(
                ProgressInfo(
                    name=display_name,
                    category="account",
                    parent_id=root.id,
                    account=display_name,
                    status=status,
                    message=state,
                )
            )
            self._progress_accounts[display_name] = item.id
            self.progress_info_added.emit(item)
            account_id = item.id
        else:
            item = self.progress_manager.update(
                account_id, status=status, message=state
            )
            self._emit_progress_item(item)
        if state == "running":
            self._active_progress_account_id = account_id
        self.clone_account_status.emit(display_name, state)

    def _emit_clone_account_result(
        self, display_name: str, succeeded: bool
    ) -> None:
        account_id = self._progress_accounts.get(display_name)
        if account_id is not None:
            item = self.progress_manager.update(
                account_id,
                status=(
                    ProgressStatus.SUCCESS if succeeded
                    else ProgressStatus.FAILED
                ),
                current=1 if succeeded else 0,
                total=1,
                message="Hoàn thành" if succeeded else "Thất bại",
                error=None if succeeded else "Tài khoản xử lý thất bại",
            )
            self._emit_progress_item(item)
        if self._active_progress_account_id == account_id:
            self._active_progress_account_id = None
        self.clone_account_result.emit(display_name, succeeded)

    def _set_progress_root_message(self, message: str) -> None:
        """Update the root row's message without changing overall progress counts."""
        root = self._ensure_progress_root()
        item = self.progress_manager.update(root.id, message=message)
        self._emit_progress_item(item)

    def _set_root_status(self, status: ProgressStatus, message: str) -> None:
        if self._progress_root_id is None:
            return
        item = self.progress_manager.update(
            self._progress_root_id, status=status, message=message
        )
        self._emit_progress_item(item)

    def pause(self) -> None:
        self._resume_event.clear()
        self._set_root_status(ProgressStatus.PAUSED, "Đang tạm dừng")

    def resume(self) -> None:
        self._resume_event.set()
        self._set_root_status(ProgressStatus.RUNNING, "Đang tiếp tục")


    def _wait_if_paused(self) -> bool:
        while not self._resume_event.wait(0.1):
            if self.isInterruptionRequested():
                return False
        return not self.isInterruptionRequested()

    @staticmethod
    def _clear_focused_text(device) -> None:
        """Select and delete all text in the currently focused input field."""
        # Apply the same clearing sequence to both username and password fields.
        # Ctrl+A avoids leaving trailing characters when the old value is longer.
        device.shell("input keycombination KEYCODE_CTRL_LEFT KEYCODE_A")
        device.shell("input keyevent KEYCODE_DEL")

    @staticmethod
    def _input_text(device, value: str) -> None:
        """Send text safely through Android input; spaces use Android's %s syntax."""
        # Android's input command uses %s as the escape sequence for a space.
        value = value.replace(" ", "%s")
        device.shell(f"input text {shlex.quote(value)}")

    @staticmethod
    def _replace_focused_text(device, value: str) -> None:
        """Clear the focused field before entering a new username or password."""
        BotWorker._clear_focused_text(device)
        BotWorker._input_text(device, value)

    @staticmethod
    def _replace_password_text(device, value: str) -> None:
        """Clear password fields even when their widget ignores Ctrl+A."""
        # First try select-all. Some password widgets do not select their contents
        # with Ctrl+A, so also move to the end and send repeated Backspace events.
        BotWorker._clear_focused_text(device)
        device.shell("input keyevent KEYCODE_MOVE_END")
        device.shell("input keyevent " + " ".join(["KEYCODE_DEL"] * 64))
        BotWorker._input_text(device, value)

    def _run_clone_login(self, device) -> None:
        """Run the General (Tổng hợp) flow for the configured accounts."""
        from dctq_auto.tasks.general.flow import run_general_flow

        run_general_flow(self, device)


    def run(self) -> None:
        try:
            self._run_impl()
        except Exception as exc:
            self._progress_failed = True
            self.log_message.emit(f"Lỗi worker: {exc}")
        finally:
            if self._progress_root_id is not None:
                descendants = self.progress_manager.get_all()
                has_failed = any(
                    item.status == ProgressStatus.FAILED
                    for item in descendants
                )
                status = (
                    ProgressStatus.STOPPED
                    if self.isInterruptionRequested()
                    else ProgressStatus.FAILED
                    if self._progress_failed or has_failed
                    else ProgressStatus.SUCCESS
                )
                message = {
                    ProgressStatus.STOPPED: "Đã dừng",
                    ProgressStatus.FAILED: "Có tác vụ thất bại",
                    ProgressStatus.SUCCESS: "Hoàn tất",
                }[status]
                self._set_root_status(status, message)
            self._regional_ranked_prediction_cache.clear()

    def _select_template_config(self, device) -> bool:
        """Select the template config matching the connected Android resolution."""
        from dctq_auto.vision.template_store import set_template_config_path

        output = str(device.shell("wm size") or "")
        sizes = re.findall(r"(Physical|Override) size:\s*(\d+)x(\d+)", output)
        if not sizes:
            raise RuntimeError(
                f"Không xác định được độ phân giải từ lệnh wm size: {output.strip()}"
            )

        size_by_type = {
            kind: f"{width}x{height}"
            for kind, width, height in sizes
        }
        resolution = size_by_type.get("Override") or size_by_type.get("Physical")
        if not resolution:
            raise RuntimeError(
                f"Không xác định được độ phân giải từ lệnh wm size: {output.strip()}"
            )

        template_dir = Path(__file__).resolve().parents[1] / "config" / "templates"
        config_files = sorted(template_dir.glob("*.json"))
        supported = [path.stem for path in config_files]
        config_path = template_dir / f"{resolution}.json"
        if not config_path.is_file():
            supported_text = ", ".join(supported) if supported else "không có"
            self.log_message.emit(
                f"Độ phân giải {resolution} chưa được hỗ trợ. "
                f"Các resolution hiện có: {supported_text}."
            )
            self.unsupported_resolution.emit(resolution, supported_text)
            return False

        set_template_config_path(config_path)
        logger.info(
            "Đang sử dụng template %s cho độ phân giải %s.",
            config_path,
            resolution,
        )
        self.log_message.emit(
            f"Đã chọn cấu hình template {config_path.name} theo wm size."
        )
        return True

    def _run_impl(self) -> None:
        # Cache tọa độ dự đoán chỉ tồn tại trong một lượt chạy worker.
        self._regional_ranked_prediction_cache = {}
        self._emit_overall_progress(0, 2, "Đang kết nối ADB")
        if not self._wait_if_paused():
            self.log_message.emit("Đã yêu cầu dừng trước khi kết nối ADB.")
            return

        try:
            client = AdbClient(serial=self._serial)
            device = client.connect()
            self.log_message.emit(f"Đã kết nối ADB: {self._serial}")
            if not self._select_template_config(device):
                self._progress_failed = True
                return
            if self._config.get("state_war_mode"):
                from dctq_auto.config.constants import _STEP_CUSTOM_CHIEN_TRANH_QUOC_CHIEN
                from dctq_auto.tasks.common.state_war.task_state_war import (
                    run_state_war,
                )
                account = SimpleNamespace(username="Quốc chiến", display_name="Quốc chiến")
                steps = [_STEP_CUSTOM_CHIEN_TRANH_QUOC_CHIEN]
                run_state_war(
                    self,
                    account,
                    steps,
                    device,
                    self._config.get("state_war_strategy_path", ""),
                    self.log_message.emit,
                )
                return
            if self._config.get("strategy_mode"):
                from dctq_auto.config.step_registry import get_clone_step_registry
                from dctq_auto.tasks.common.war import task_war

                account = SimpleNamespace(username="Mưu Binh", display_name="Mưu Binh")
                steps = get_clone_step_registry().get_enabled_steps(self._config)
                self._emit_overall_progress(0, 100, "Bắt đầu quy trình Chiến Tranh — Mưu Binh")
                task_war.run(
                    self,
                    account,
                    steps,
                    device,
                    None,
                    self.log_message.emit,
                )
                self.log_message.emit("Mưu Binh: đã kết thúc quy trình Chiến Tranh.")
                return
            if self._config.get("clone_mode"):
                self._run_clone_login(device)
                return
            self._emit_overall_progress(1, 2, "Đã kết nối ADB")


            if not self._wait_if_paused():
                self.log_message.emit("Đã yêu cầu dừng trước khi chụp màn hình.")
                return

            screenshot = client.save_screenshot(device, self._screenshot_dir)
            self.log_message.emit(f"Đã lưu screenshot: {screenshot}")
            self._emit_overall_progress(2, 2, "Hoàn tất bước chuẩn bị")
            self.log_message.emit(
                "Chưa thực hiện nhiệm vụ trong game: logic gameplay thật chưa được triển khai."
            )
        except Exception as exc:
            self._progress_failed = True
            self.log_message.emit(f"Lỗi: {exc}")
