"""Main PySide6 window with task tabs and shared controls."""

import logging
import os
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QSettings, QThread, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QIcon, QIntValidator, QPainter, QPixmap
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QLineEdit,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from dctq_auto.adb.client import AdbClient
from dctq_auto.config.constants import _CURRENT_ACCOUNT_DISPLAY_NAME
from dctq_auto.config.settings import Settings
from dctq_auto.gui.general_tab import GeneralTab
from dctq_auto.gui.screenshot_annotator import ScreenshotAnnotator
from dctq_auto.gui.toast_alert import ToastAlert
from dctq_auto.tasks.common.accounts import CURRENT_ACCOUNT, GameAccount, load_accounts
from dctq_auto.tasks.common.state_war.task_run_state_war import list_battle_strategies


SCREENSHOT_DIR = "artifacts/screenshots"


class ScreenshotCaptureWorker(QThread):
    """Capture an ADB screenshot or save a desktop image without blocking the UI."""

    saved = Signal(str)
    failed = Signal(str)

    def __init__(self, path: str, serial: str | None = None, desktop_image=None, parent=None):
        super().__init__(parent)
        self.path = path
        self.serial = serial
        self.desktop_image = desktop_image

    def run(self) -> None:
        try:
            from pathlib import Path
            target = Path(self.path)
            target.parent.mkdir(parents=True, exist_ok=True)
            if self.serial is not None:
                image = AdbClient(self.serial).connect().screenshot()
                image.save(str(target))
            else:
                if self.desktop_image is None or not self.desktop_image.save(str(target), "PNG"):
                    raise RuntimeError("Không lưu được ảnh chụp desktop.")
            self.saved.emit(str(target))
        except Exception as exc:
            self.failed.emit(str(exc))




class GameControlWorker(QThread):
    """Check or change the game process without blocking the GUI."""

    completed = Signal(str, str)
    failed = Signal(str, str)

    def __init__(self, serial: str, action: str, parent=None) -> None:
        super().__init__(parent)
        self.serial = serial
        self.action = action

    def run(self) -> None:
        try:
            device = AdbClient(self.serial).connect()
            if self.action == "start":
                output = device.shell(
                    "am start -n com.daichien.mobile/com.qtz.game.main.Logo"
                )
            elif self.action == "stop":
                output = device.shell("am force-stop com.daichien.mobile")
            else:
                output = device.shell("pidof com.daichien.mobile")
            self.completed.emit(self.action, str(output or "").strip())
        except Exception as exc:
            self.failed.emit(self.action, str(exc))


class MainWindow(QMainWindow):
    def __init__(self, log_level: str | int = "info") -> None:
        super().__init__()
        self.setWindowTitle("DCTQ Auto")
        self.setStyleSheet("QGroupBox { border: 0; margin-top: 8px; padding-top: 4px; } QGroupBox::title { subcontrol-origin: margin; subcontrol-position: top left; padding: 0; }")
        app_data_dir = Path(os.getenv("APPDATA") or (Path.home() / "AppData" / "Roaming")) / "DCTQAuto"
        app_data_dir.mkdir(parents=True, exist_ok=True)
        from dctq_auto.logging_config import configure_logging

        configure_logging(app_data_dir / "logs", level=log_level)
        self._ui_settings = QSettings(
            str(app_data_dir / "settings.ini"),
            QSettings.Format.IniFormat,
        )
        self._settings = Settings.from_env()
        self._worker = None
        self._workers: dict[str, object] = {}
        self._selected_serial: str | None = None
        self._paused = False
        self._run_started_at: float | None = None
        self._pause_started_at: float | None = None
        self._active_clone_mode = False
        self._clone_total_accounts = 0
        self._paused_duration = 0.0
        self._screenshot_worker = None
        self._screenshot_annotator = None
        self._analysis_lock_states: dict[QWidget, bool] = {}
        self.last_screen_short: str | None = None
        self._toast_alert = ToastAlert(self)

        central = QWidget(self)
        root = QVBoxLayout(central)

        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        top_row = QVBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(0)

        device_panel = QGroupBox("Quét thiết bị")
        device_layout = QVBoxLayout(device_panel)
        device_layout.setContentsMargins(8, 8, 8, 8)
        self.scan_button = QPushButton("Quét thiết bị")
        self.scan_button.clicked.connect(self.scan_adb_devices)
        device_layout.addWidget(self.scan_button)

        self.device_list = QListWidget()
        self.device_list.setMinimumHeight(66)
        self.device_list.setMaximumHeight(72)
        self.device_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.device_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        device_layout.addWidget(self.device_list)

        game_control_row = QHBoxLayout()
        self.game_control_button = QPushButton("Start Game")
        self.game_control_button.clicked.connect(self.toggle_game)
        game_control_row.addWidget(self.game_control_button)
        device_layout.addLayout(game_control_row)
        self._game_control_worker = None
        self._game_running = False
        self._game_status_timer = QTimer(self)
        self._game_status_timer.setInterval(3000)
        self._game_status_timer.timeout.connect(self._check_game_status)
        self._game_status_timer.start()

        # Keep the device list compact; don't let it stretch and create a gap above the buttons.
        top_row.addWidget(device_panel, 0)

        # Keep the combo as the settings-compatible source of the selected serial.
        # The visible QListWidget provides a compact, scrollable device list.
        self.device_combo = QComboBox(self)
        self.device_combo.hide()
        self.device_combo.currentIndexChanged.connect(self._on_device_changed)
        self.device_list.currentItemChanged.connect(self._on_device_list_selection_changed)
        self._sync_device_list_from_combo()
        controls_panel = QWidget()
        capture_row = QHBoxLayout(controls_panel)
        capture_row.setContentsMargins(8, 0, 8, 8)
        capture_row.setSpacing(5)
        # Keep the control icons anchored to the right edge as the window resizes.
        capture_row.addStretch(1)
        self.start_button = QPushButton("▶")
        self.start_button.setFixedSize(38, 30)
        self.start_button.setToolTip("Bắt đầu")
        self.start_button.clicked.connect(self.start_bot)
        capture_row.addWidget(self.start_button)

        self.pause_button = QPushButton("⏸")
        self.pause_button.setFixedSize(38, 30)
        self.pause_button.setToolTip("Tạm dừng")
        self.pause_button.setEnabled(False)
        self.pause_button.clicked.connect(self.toggle_pause_bot)
        self.pause_button.setToolTip("Tạm dừng")
        capture_row.addWidget(self.pause_button)

        self.stop_button = QPushButton("⏹")
        self.stop_button.setFixedSize(38, 30)
        self.stop_button.setToolTip("Dừng hẳn")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop_bot)
        capture_row.addWidget(self.stop_button)

        # Use the same native button appearance as the screenshot/analyze controls.
        # Qt handles the disabled appearance automatically.

        self.capture_annotate_button = QPushButton("📷")
        self.capture_annotate_button.setFixedSize(38, 30)
        self.capture_annotate_button.setToolTip(
            "Chụp màn hình và lưu một ảnh vào artifacts/screenshots."
        )
        self.capture_annotate_button.clicked.connect(self.capture_screenshot_to_file)
        capture_row.addWidget(self.capture_annotate_button)
        self.choose_position_button = QPushButton("🔍")
        self.choose_position_button.setFixedSize(38, 30)
        self.choose_position_button.setToolTip(
            "Phân tích ảnh chụp và chọn tọa độ (Analyze)."
        )
        self.choose_position_button.clicked.connect(self.open_screenshot_annotator)
        capture_row.addWidget(self.choose_position_button)
        top_row.addWidget(controls_panel, 0)
        root.addLayout(top_row)
        root.setSpacing(0)

        self.tabs = QTabWidget(central)
        root.addWidget(self.tabs, 1)

        self.giao_tranh = QSpinBox()
        self.giao_tranh.setRange(1, 60)
        self.giao_tranh.setValue(15)
        self.giao_tranh.setKeyboardTracking(False)
        self.giao_tranh.editingFinished.connect(self.giao_tranh.clearFocus)

        self.tranh_ba = QSpinBox()
        self.tranh_ba.setRange(1, 15)
        self.tranh_ba.setValue(6)
        self.tranh_ba.setKeyboardTracking(False)
        self.tranh_ba.editingFinished.connect(self.tranh_ba.clearFocus)

        self.chon_nha_npc = QCheckBox("Chọn nhà NPC")
        self.giao_tranh_nhanh_1_co = QCheckBox("Nhanh 1 cờ")
        self.ba_co = QCheckBox("Bình thường 3 cờ")
        self.thoi_gian_mode = QCheckBox("Thời gian tối đa:")
        self.giao_tranh_nhanh_1_co.setToolTip("Chỉ cần thắng trận là kết thúc.")
        self.giao_tranh_nhanh_1_co.setChecked(False)
        self.ba_co.setChecked(True)
        self.giao_tranh_mode_group = QButtonGroup(self)
        # Cho phép bỏ chọn tất cả, nhưng khi chọn một chế độ thì bỏ hai chế độ còn lại.
        self.giao_tranh_mode_group.setExclusive(False)
        self.giao_tranh_mode_group.addButton(self.giao_tranh_nhanh_1_co)
        self.giao_tranh_mode_group.addButton(self.ba_co)
        self.giao_tranh_mode_group.addButton(self.thoi_gian_mode)
        self.giao_tranh_nhanh_1_co.toggled.connect(self._on_giao_tranh_mode_toggled)
        self.ba_co.toggled.connect(self._on_giao_tranh_mode_toggled)
        self.thoi_gian_mode.toggled.connect(self._on_giao_tranh_mode_toggled)
        self.su_dung_canh_bat_tran = QCheckBox("Sử dụng Canh Bát Trân")
        self.thoi_gian_giao_tranh = QSpinBox()
        self.thoi_gian_giao_tranh.setRange(15, 180)
        self.thoi_gian_giao_tranh.setValue(15)
        self.thoi_gian_giao_tranh.setSuffix("")
        self.thoi_gian_giao_tranh.setKeyboardTracking(False)
        self.thoi_gian_giao_tranh.editingFinished.connect(
            self.thoi_gian_giao_tranh.clearFocus
        )
        self.thoi_gian_giao_tranh.setEnabled(False)
        self.thoi_gian_mode.toggled.connect(
            self.thoi_gian_giao_tranh.setEnabled
        )
        self.giao_tranh_nhanh_1_co.toggled.connect(
            self._update_giao_tranh_mode_description
        )
        self.ba_co.toggled.connect(self._update_giao_tranh_mode_description)
        self.thoi_gian_mode.toggled.connect(
            self._update_giao_tranh_mode_description
        )
        self.giao_tranh_mode_description = QLabel()
        self.giao_tranh_mode_description.setWordWrap(True)
        self._update_giao_tranh_mode_description()
        self.ha_chien_cong = QCheckBox("Hạ chiến công")
        self.chien_cong = QSpinBox()
        self.chien_cong.setRange(200, 4000)
        self.chien_cong.setValue(200)
        self.chien_cong.setKeyboardTracking(False)
        self.chien_cong.editingFinished.connect(self.chien_cong.clearFocus)

        self.chien_cong.setEnabled(False)
        self.ha_chien_cong.toggled.connect(self._toggle_chien_cong_mode)

        self.mua_luot_knb = QCheckBox("Mua lượt bằng KNB")
        self.mua_luot_knb.setChecked(False)
        self.tranh_ba_1_co = QCheckBox("Nhanh 1 cờ")
        self.tranh_ba_1_co.setToolTip("Chỉ cần thắng trận là kết thúc.")
        self.tranh_ba_4_co = QCheckBox("Bình thường 4 cờ")
        self.tranh_ba_4_co.setMinimumWidth(self.ba_co.sizeHint().width())
        self.tranh_ba_thoi_gian_mode = QCheckBox("Thời gian tối đa:")
        self.tranh_ba_mode_group = QButtonGroup(self)
        self.tranh_ba_mode_group.setExclusive(True)
        self.tranh_ba_mode_group.addButton(self.tranh_ba_1_co)
        self.tranh_ba_mode_group.addButton(self.tranh_ba_4_co)
        self.tranh_ba_mode_group.addButton(self.tranh_ba_thoi_gian_mode)
        self.tranh_ba_thoi_gian = QSpinBox()
        self.tranh_ba_thoi_gian.setRange(15, 180)
        self.tranh_ba_thoi_gian.setValue(15)
        self.tranh_ba_thoi_gian.setSuffix("")
        self.tranh_ba_thoi_gian.setKeyboardTracking(False)
        self.tranh_ba_thoi_gian.editingFinished.connect(
            self.tranh_ba_thoi_gian.clearFocus
        )
        self.tranh_ba_thoi_gian.setEnabled(False)
        self.tranh_ba_thoi_gian_mode.toggled.connect(
            self.tranh_ba_thoi_gian.setEnabled
        )
        self.tranh_ba_thoi_gian_mode.setToolTip(
            "Kết thúc trận khi đạt giới hạn thời gian đã chọn."
        )
        self.tranh_ba_1_co.toggled.connect(
            self._update_tranh_ba_mode_description
        )
        self.tranh_ba_4_co.toggled.connect(
            self._update_tranh_ba_mode_description
        )
        self.tranh_ba_thoi_gian_mode.toggled.connect(
            self._update_tranh_ba_mode_description
        )
        self.tranh_ba_mode_description = QLabel()
        self.tranh_ba_mode_description.setWordWrap(True)
        self.tranh_ba_4_co.setChecked(True)
        self._update_tranh_ba_mode_description()

        self.diem_danh = QCheckBox("Điểm danh hằng ngày")
        self.diem_danh.setChecked(True)
        self.bao_danh_quan_doan = QCheckBox("Báo danh quân đoàn")
        self.bao_danh_quan_doan.setChecked(True)

        self.dong_gop_knb = QCheckBox("Đóng góp KNB")
        self.so_lan_dong_gop_knb = QSpinBox()
        self.so_lan_dong_gop_knb.setRange(1, 10)
        self.so_lan_dong_gop_knb.setValue(1)
        self.so_lan_dong_gop_knb.setEnabled(False)
        self.so_lan_dong_gop_knb.setKeyboardTracking(False)
        self.dong_gop_knb.toggled.connect(self.so_lan_dong_gop_knb.setEnabled)

        self.tham_do_lanh_dia = QCheckBox("Thăm dò lãnh địa")
        self.so_lan_tham_do_lanh_dia = QSpinBox()
        self.so_lan_tham_do_lanh_dia.setRange(1, 10)
        self.so_lan_tham_do_lanh_dia.setValue(1)
        self.so_lan_tham_do_lanh_dia.setEnabled(False)
        self.so_lan_tham_do_lanh_dia.setKeyboardTracking(False)
        self.tham_do_lanh_dia.toggled.connect(
            self.so_lan_tham_do_lanh_dia.setEnabled
        )
        self.tham_do_lanh_dia_knb = QCheckBox("Mua lượt thiếu bằng KNB")
        self.tham_do_lanh_dia_knb.setEnabled(False)
        self.tham_do_lanh_dia.toggled.connect(
            self.tham_do_lanh_dia_knb.setEnabled
        )
        self.tham_do_lanh_dia_description = QLabel()
        self.tham_do_lanh_dia_description.setWordWrap(True)
        self.tham_do_lanh_dia_knb.toggled.connect(
            self._update_tham_do_lanh_dia_description
        )
        self._update_tham_do_lanh_dia_description()

        self.nhiem_vu_luu_ly_thap = QCheckBox("Nhiệm vụ Lưu Ly Tháp")
        self.so_lan_luu_ly_thap = QSpinBox()
        self.so_lan_luu_ly_thap.setRange(6, 10)
        self.so_lan_luu_ly_thap.setValue(6)
        self.so_lan_luu_ly_thap.setEnabled(False)
        self.so_lan_luu_ly_thap.setKeyboardTracking(False)
        self.nhiem_vu_luu_ly_thap.toggled.connect(
            self.so_lan_luu_ly_thap.setEnabled
        )
        self.luu_ly_thap_knb = QCheckBox("Mua lượt thiếu bằng KNB")
        self.luu_ly_thap_knb.setEnabled(False)
        self.nhiem_vu_luu_ly_thap.toggled.connect(
            self.luu_ly_thap_knb.setEnabled
        )
        self.luu_ly_thap_description = QLabel()
        self.luu_ly_thap_description.setWordWrap(True)
        self.luu_ly_thap_knb.toggled.connect(
            self._update_luu_ly_thap_description
        )
        self._update_luu_ly_thap_description()

        # Giữ trạng thái bật/tắt của các nhóm cấu hình dùng bởi _game_config().
        self.giao_tranh_group = QGroupBox("Giao tranh")
        self.giao_tranh_group.setCheckable(True)
        self.giao_tranh_group.setChecked(True)
        self.tranh_ba_group = QGroupBox("Tranh bá")
        self.tranh_ba_group.setCheckable(True)
        self.tranh_ba_group.setChecked(True)
        self.general_tab = GeneralTab()
        self.tabs.addTab(self.general_tab, "Tổng hợp")
        self.tabs.addTab(self._build_strategy_tab(), "Mưu Binh")
        self.tabs.addTab(self._build_war_tab(), "Quốc chiến")

        progress_group = QGroupBox("Tiến trình")
        progress_layout = QVBoxLayout(progress_group)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("%p%")
        progress_layout.addWidget(self.progress_bar)
        self.current_activity_label = QLabel("Đang xử lý: Chưa chạy")
        self.current_activity_label.setWordWrap(True)
        progress_layout.addWidget(self.current_activity_label)
        self.clone_result_list = QListWidget()
        self.clone_result_list.setObjectName("cloneAccountResults")
        self.clone_result_list.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.clone_result_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.clone_result_list.setUniformItemSizes(True)
        self.clone_result_list.setFixedHeight(5 * 24 + 4)
        self.clone_result_list.hide()
        progress_layout.addWidget(self.clone_result_list)
        self.task_progress_list = QListWidget()
        self.task_progress_list.setObjectName("taskProgressList")
        self.task_progress_list.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.task_progress_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.task_progress_list.setUniformItemSizes(True)
        self.task_progress_list.setFixedHeight(5 * 24 + 4)
        progress_layout.addWidget(self.task_progress_list)
        self.task_progress_labels: dict[str, QListWidgetItem] = {}
        timing_layout = QHBoxLayout()
        self.elapsed_time_label = QLabel("Thời gian đã chạy: 00:00:00")
        self.eta_label = QLabel("Dự kiến kết thúc: Chưa ước tính")
        timing_layout.addWidget(self.elapsed_time_label)
        timing_layout.addStretch(1)
        timing_layout.addWidget(self.eta_label)
        progress_layout.addLayout(timing_layout)
        root.addWidget(progress_group, 0)

        self.elapsed_timer = QTimer(self)
        self.elapsed_timer.setInterval(1000)
        self.elapsed_timer.timeout.connect(self._update_elapsed_time)

        self.setCentralWidget(central)
        self._restore_settings()
        # Sync dependent controls after persisted checkbox states are restored.
        self._place_window_on_right()
        # Restore saved geometry after the native Windows frame has been created.
        # Restoring before show() can shift the outer frame vertically by the
        # title-bar height on some DPI settings.
        QTimer.singleShot(0, self._restore_window_geometry_after_show)
        self._connect_settings_persistence()
        self.tabs.currentChanged.connect(self._save_settings)
        self.general_tab.account_file_combo.currentIndexChanged.connect(self._save_settings)
        self.general_tab.giftcode_file_combo.currentIndexChanged.connect(self._save_settings)
        self._on_device_changed()
        self._log(
            "Ứng dụng đã khởi động. Quét thiết bị ADB và chọn thiết bị cần chạy."
        )


    def _place_window_on_right(self) -> None:
        """Use a safe initial placement; saved geometry is restored after show()."""
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            self.resize(333, 760)
            return

        area = screen.availableGeometry()
        width = min(333, area.width())
        self.setMinimumWidth(min(300, width))

        saved_geometry = self._ui_settings.value("ui/window_geometry")
        if saved_geometry:
            # Defer restoreGeometry until the native window frame exists.
            self._has_saved_window_geometry = True
            self.resize(width, max(1, area.height() - 48))
            self.move(area.right() - width + 1, area.top())
            return

        self._has_saved_window_geometry = False
        # QWidget.resize() sets the client size; the native frame adds height.
        height = max(1, area.height() - 48)
        self.resize(width, height)
        self.move(area.right() - width + 1, area.top())

    def _restore_window_geometry_after_show(self) -> None:
        """Restore saved geometry once Windows has initialized the native frame."""
        if not getattr(self, "_has_saved_window_geometry", False):
            return

        saved_geometry = self._ui_settings.value("ui/window_geometry")
        if not saved_geometry or not self.restoreGeometry(saved_geometry):
            return

        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is None:
            return

        area = screen.availableGeometry()
        frame = self.frameGeometry()
        if frame.width() > area.width() or frame.height() > area.height():
            self.resize(
                min(self.width(), area.width()),
                max(1, min(self.height(), area.height() - 30)),
            )
            frame = self.frameGeometry()

        # Clamp the outer frame, not the client rectangle, to avoid title-bar
        # offsets causing the window to drift on each launch.
        x = min(max(frame.x(), area.left()), area.right() - frame.width() + 1)
        y = min(max(frame.y(), area.top()), area.bottom() - frame.height() + 1)
        self.move(x, y)

    def _print_window_geometry(self) -> None:
        """Write actual window and screen geometry at TRACE level for diagnostics."""
        screen = self.screen() or QGuiApplication.primaryScreen()
        area = screen.availableGeometry() if screen is not None else None
        frame = self.frameGeometry()
        client = self.geometry()
        details = (
            "\n[DCTQ Auto window geometry]"
            f"\n  screen: {screen.name() if screen is not None else 'None'}"
            f"\n  availableGeometry: {area.getRect() if area is not None else 'None'}"
            f"\n  geometry (client): {client.getRect()}"
            f"\n  frameGeometry (outer): {frame.getRect()}"
            f"\n  pos: ({self.x()}, {self.y()})"
            f"\n  size: ({self.width()}, {self.height()})"
            f"\n  frameSize: ({frame.width()}, {frame.height()})"
            f"\n  devicePixelRatio: {screen.devicePixelRatio() if screen is not None else 'None'}"
            f"\n  visible: {self.isVisible()}"
            f"\n  windowState: {self.windowState()}"
        )
        logging.getLogger("dctq_auto").trace(details)

    def _settings_widgets(self) -> dict[str, QWidget]:
        """Return named controls whose values should persist between launches."""
        supported = (QCheckBox, QRadioButton, QSpinBox, QComboBox, QGroupBox, QLineEdit)
        widgets: dict[str, QWidget] = {}
        for name, widget in self.__dict__.items():
            if not isinstance(widget, supported):
                continue
            if isinstance(widget, QGroupBox) and not widget.isCheckable():
                continue
            if name in {"device_combo"}:
                continue
            widgets[name] = widget
        return widgets

    def _restore_settings(self) -> None:
        for name, widget in self._settings_widgets().items():
            key = f"controls/{name}"
            if not self._ui_settings.contains(key):
                continue
            value = self._ui_settings.value(key)
            if isinstance(widget, (QCheckBox, QRadioButton, QGroupBox)):
                widget.setChecked(str(value).lower() in {"true", "1", "yes"})
            elif isinstance(widget, QSpinBox):
                try:
                    widget.setValue(int(value))
                except (TypeError, ValueError):
                    pass
            elif isinstance(widget, QComboBox):
                index = widget.findData(value)
                if index < 0:
                    index = widget.findText(str(value))
                if index >= 0:
                    widget.setCurrentIndex(index)
            elif isinstance(widget, QLineEdit):
                widget.setText(str(value))

        tab_index = self._ui_settings.value("ui/selected_tab", 0)
        try:
            tab_index = int(tab_index)
        except (TypeError, ValueError):
            tab_index = 0
        if hasattr(self, "tabs") and self.tabs.count():
            self.tabs.setCurrentIndex(max(0, min(tab_index, self.tabs.count() - 1)))

        if hasattr(self, "general_tab"):
            account_files = self._ui_settings.value("general/account_files", [])
            if isinstance(account_files, str):
                account_files = [account_files] if account_files else []
            account_file = self._ui_settings.value("clone/account_file", "")
            self.general_tab.set_account_files(list(account_files or []), str(account_file or ""))
            giftcode_files = self._ui_settings.value("general/giftcode_files", [])
            if isinstance(giftcode_files, str):
                giftcode_files = [giftcode_files] if giftcode_files else []
            giftcode_file = self._ui_settings.value("clone/giftcode_file", "")
            self.general_tab.set_giftcode_files(list(giftcode_files or []), str(giftcode_file or ""))
            for step_id, widget in self._general_settings_widgets().items():
                key = f"clone/controls/{step_id}"
                if self._ui_settings.contains(key):
                    value = self._ui_settings.value(key)
                    widget.setChecked(str(value).lower() in {"true", "1", "yes"})

            # Xác định giai đoạn theo ngày hiện tại trước khi khôi phục lựa chọn.
            table_combo = self.general_tab.clone_regional_ranked_battle_table
            rank_combo = self.general_tab.clone_regional_ranked_battle_rank
            mode = self.general_tab._regional_prediction_mode[0]
            if mode in {"tables", "regional_champion", "world_champion"}:
                saved_global_rank = self._ui_settings.value(
                    "clone/regional_prediction_global_rank"
                )
                try:
                    saved_global_rank = int(saved_global_rank)
                except (TypeError, ValueError):
                    saved_global_rank = 1

                if mode == "tables" and 1 <= saved_global_rank <= 64:
                    table_index = (saved_global_rank - 1) // 16
                    local_rank = (saved_global_rank - 1) % 16 + 1
                    table_combo.setCurrentIndex(table_index)
                    rank_index = rank_combo.findData(local_rank)
                elif mode in {"regional_champion", "world_champion"} and 1 <= saved_global_rank <= 4:
                    rank_index = rank_combo.findData(saved_global_rank)
                else:
                    rank_index = 0

                # Khôi phục từ thứ hạng tổng; nếu không hợp lệ ở giai đoạn
                # hiện tại thì mặc định Top 1.
                rank_combo.setCurrentIndex(rank_index if rank_index >= 0 else 0)

    def _general_settings_widgets(self) -> dict[str, QCheckBox]:
        """Return General tab task toggles keyed by their steps.json IDs."""
        if not hasattr(self, "general_tab"):
            return {}
        return {
            str(widget.property("step_id")): widget
            for widget in self.general_tab.findChildren(QCheckBox)
            if widget.property("step_id")
        }

    def _connect_settings_persistence(self) -> None:
        for widget in self._settings_widgets().values():
            if isinstance(widget, (QCheckBox, QRadioButton, QGroupBox)):
                widget.toggled.connect(self._save_settings)
            elif isinstance(widget, QSpinBox):
                widget.valueChanged.connect(self._save_settings)
            elif isinstance(widget, QComboBox):
                widget.currentIndexChanged.connect(self._save_settings)
            elif isinstance(widget, QLineEdit):
                widget.editingFinished.connect(self._save_settings)
        for widget in self._general_settings_widgets().values():
            widget.toggled.connect(self._save_settings)
        if hasattr(self, "general_tab"):
            self.general_tab.clone_regional_ranked_battle_table.currentIndexChanged.connect(
                self._save_settings
            )
            self.general_tab.clone_regional_ranked_battle_rank.currentIndexChanged.connect(
                self._save_settings
            )

    def _save_settings(self, *_args) -> None:
        for name, widget in self._settings_widgets().items():
            if isinstance(widget, (QCheckBox, QRadioButton, QGroupBox)):
                value = widget.isChecked()
            elif isinstance(widget, QSpinBox):
                value = widget.value()
            elif isinstance(widget, QComboBox):
                value = widget.currentData()
                if value is None:
                    value = widget.currentText()
            elif isinstance(widget, QLineEdit):
                value = widget.text()
            else:
                continue
            self._ui_settings.setValue(f"controls/{name}", value)
        if hasattr(self, "tabs"):
            self._ui_settings.setValue("ui/selected_tab", self.tabs.currentIndex())
        if hasattr(self, "general_tab"):
            self._ui_settings.setValue(
                "clone/account_file", self.general_tab.account_file()
            )
            self._ui_settings.setValue(
                "general/account_files", self.general_tab.account_files()
            )
            self._ui_settings.setValue(
                "clone/giftcode_file", self.general_tab.giftcode_file()
            )
            self._ui_settings.setValue(
                "general/giftcode_files", self.general_tab.giftcode_files()
            )
            for step_id, widget in self._general_settings_widgets().items():
                self._ui_settings.setValue(f"clone/controls/{step_id}", widget.isChecked())
            mode = self.general_tab._regional_prediction_mode[0]
            if mode == "tables":
                global_rank = self.general_tab.current_config().get(
                    "regional_ranked_battle_prediction_global_rank"
                )
            elif mode in {"regional_champion", "world_champion"}:
                global_rank = self.general_tab.clone_regional_ranked_battle_rank.currentData()
            else:
                global_rank = None

            if global_rank is not None:
                self._ui_settings.setValue(
                    "clone/regional_prediction_global_rank", global_rank
                )
            # Xóa các khóa cũ từng lưu riêng bảng và Top.
            self._ui_settings.remove("clone/regional_prediction_table")
            self._ui_settings.remove("clone/regional_prediction_rank")
        self._ui_settings.sync()

    def closeEvent(self, event) -> None:
        # Stop periodic game-status polling when the application window closes.
        self._game_status_timer.stop()
        self._ui_settings.setValue("ui/window_geometry", self.saveGeometry())
        self._ui_settings.sync()
        self._save_settings()
        super().closeEvent(event)

    def _on_giao_tranh_mode_toggled(self, checked: bool) -> None:
        """Keep Giao Tranh modes mutually exclusive while allowing all to be unchecked."""
        if checked:
            selected = self.sender()
            for button in (
                self.giao_tranh_nhanh_1_co,
                self.ba_co,
                self.thoi_gian_mode,
            ):
                if button is not selected and button.isChecked():
                    button.setChecked(False)
        self._update_giao_tranh_mode_description()

    def _update_giao_tranh_mode_description(self, *_args) -> None:
        if not (
            self.thoi_gian_mode.isChecked()
            or self.giao_tranh_nhanh_1_co.isChecked()
            or self.ba_co.isChecked()
        ):
            self.giao_tranh_mode_description.setText(
                "Không chọn chế độ cụ thể; sử dụng cách kết thúc trận mặc định của game."
            )
        elif self.thoi_gian_mode.isChecked():
            self.giao_tranh_mode_description.setText(
                "Kết thúc trận khi đạt giới hạn thời gian đã chọn, dù đã thắng hay chưa."
            )
        elif self.giao_tranh_nhanh_1_co.isChecked():
            self.giao_tranh_mode_description.setText(
                "Chỉ cần thắng trận là kết thúc, không cần đủ 3 cờ."
            )
        else:
            self.giao_tranh_mode_description.setText(
                "Đánh đến khi chắc chắn thắng và đạt đủ 3 cờ mới kết thúc."
            )

    def _update_tham_do_lanh_dia_description(self, *_args) -> None:
        if self.tham_do_lanh_dia_knb.isChecked():
            self.tham_do_lanh_dia_description.setText(
                "Nếu không đủ phiếu thăm dò, tự động mua các lượt còn thiếu bằng KNB."
            )
        else:
            self.tham_do_lanh_dia_description.setText(
                "Chỉ sử dụng phiếu thăm dò miễn phí, không mua thêm lượt bằng KNB."
            )

    def _update_luu_ly_thap_description(self, *_args) -> None:
        if self.luu_ly_thap_knb.isChecked():
            self.luu_ly_thap_description.setText(
                "Nếu không đủ lượt miễn phí, tự động mua các lượt còn thiếu bằng KNB."
            )
        else:
            self.luu_ly_thap_description.setText(
                "Chỉ sử dụng lượt miễn phí, không mua thêm lượt bằng KNB."
            )

    def _update_tranh_ba_mode_description(self, *_args) -> None:
        if self.tranh_ba_thoi_gian_mode.isChecked():
            self.tranh_ba_mode_description.setText(
                "Kết thúc trận khi đạt giới hạn thời gian đã chọn, dù đã thắng hay chưa."
            )
        elif self.tranh_ba_1_co.isChecked():
            self.tranh_ba_mode_description.setText(
                "Chỉ cần thắng trận là kết thúc, không cần đủ 4 cờ."
            )
        else:
            self.tranh_ba_mode_description.setText(
                "Đánh đến khi chắc chắn thắng và đạt đủ 4 cờ mới kết thúc."
            )

    def _toggle_chien_cong_mode(self, enabled: bool) -> None:
        self.chon_nha_npc.setEnabled(not enabled)
        self.giao_tranh_nhanh_1_co.setEnabled(not enabled)
        self.ba_co.setEnabled(not enabled)
        self.thoi_gian_mode.setEnabled(not enabled)
        self.thoi_gian_giao_tranh.setEnabled(
            not enabled and self.thoi_gian_mode.isChecked()
        )
        self.su_dung_canh_bat_tran.setEnabled(not enabled)
        self.chien_cong.setEnabled(enabled)

    @staticmethod
    def _make_scrollable_tab(page: QWidget) -> QScrollArea:
        """Keep feature tabs aligned and scrollable like the daily-task tab."""
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll_area.setWidget(page)
        return scroll_area

    def _build_strategy_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        note = QLabel("Tự động vượt lần lượt Ải 1 đến Ải 100.")
        note.setWordWrap(True)
        layout.addWidget(note)

        capture_row = QHBoxLayout()
        self.muu_binh_save_screenshot = QCheckBox("Lưu màn hình")
        self.muu_binh_save_screenshot.hide()
        capture_row.addWidget(self.muu_binh_save_screenshot)
        stage_label = QLabel("Ải:")
        stage_label.hide()
        capture_row.addWidget(stage_label)
        self.muu_binh_stage_number = QLineEdit("1")
        self.muu_binh_stage_number.setValidator(QIntValidator(1, 100, self))
        self.muu_binh_stage_number.setMaximumWidth(72)
        self.muu_binh_stage_number.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.muu_binh_stage_number.hide()
        capture_row.addWidget(self.muu_binh_stage_number)
        capture_row.addStretch(1)
        layout.addLayout(capture_row)

        layout.addStretch(1)
        return self._make_scrollable_tab(page)

    def _build_war_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        group = QGroupBox("Chiến thuật Quốc chiến")
        group_layout = QVBoxLayout(group)
        strategy_row = QHBoxLayout()
        self.state_war_strategy_combo = QComboBox()
        self.state_war_strategy_combo.setMinimumContentsLength(14)
        self.state_war_strategy_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.state_war_strategy_combo.currentIndexChanged.connect(
            self._update_state_war_description
        )
        strategy_row.addWidget(self.state_war_strategy_combo, 1)
        self.state_war_refresh_button = QPushButton("↻")
        self.state_war_refresh_button.setFixedWidth(34)
        self.state_war_refresh_button.setToolTip("Tải lại danh sách chiến thuật JSON")
        self.state_war_refresh_button.clicked.connect(self._refresh_state_war_strategies)
        strategy_row.addWidget(self.state_war_refresh_button)
        group_layout.addLayout(strategy_row)

        self.state_war_description = QLabel("Chưa có chiến thuật JSON.")
        self.state_war_description.setWordWrap(True)
        group_layout.addWidget(self.state_war_description)
        note = QLabel(
            "Mỗi file JSON là một chiến thuật gồm các thao tác click/swipe. "
            "Hãy mở sẵn màn hình Quốc chiến trong game trước khi chạy."
        )
        note.setWordWrap(True)
        group_layout.addWidget(note)
        layout.addWidget(group)
        layout.addStretch(1)

        self._refresh_state_war_strategies()
        return self._make_scrollable_tab(page)

    def _refresh_state_war_strategies(self) -> None:
        """Reload JSON strategy files while preserving the current selection."""
        selected_path = self.state_war_strategy_combo.currentData()
        self.state_war_strategy_combo.blockSignals(True)
        self.state_war_strategy_combo.clear()
        strategies = list_battle_strategies()
        for strategy in strategies:
            label = strategy["name"] or strategy["path"].rsplit("/", 1)[-1].rsplit(".", 1)[0]
            self.state_war_strategy_combo.addItem(label, strategy["path"])
        selected_index = self.state_war_strategy_combo.findData(selected_path)
        if selected_index < 0 and self.state_war_strategy_combo.count():
            selected_index = 0
        if selected_index >= 0:
            self.state_war_strategy_combo.setCurrentIndex(selected_index)
        self.state_war_strategy_combo.blockSignals(False)
        self._update_state_war_description()

    def _update_state_war_description(self, *_args) -> None:
        """Show the description belonging to the selected JSON strategy."""
        path = self.state_war_strategy_combo.currentData()
        if not path:
            self.state_war_description.setText(
                "Chưa có chiến thuật. Thêm file *.json vào common/battle/battle_strategies/state_war/."
            )
            return
        for strategy in list_battle_strategies():
            if strategy["path"] == path:
                self.state_war_description.setText(
                    strategy["description"] or "Không có mô tả cho chiến thuật này."
                )
                return
        self.state_war_description.setText("Không đọc được thông tin chiến thuật đã chọn.")

    def _on_device_changed(self, *_args) -> None:
        serial = self.device_combo.currentData()
        self._selected_serial = str(serial) if serial is not None else None
        self._worker = self._workers.get(self._selected_serial)
        self._refresh_selected_worker_view()
        self.scan_button.setEnabled(True)
        self._update_game_control_buttons()
        self._check_game_status()
        if serial:
            self._log(f"Đã chọn thiết bị ADB: {serial}")

    def _refresh_selected_worker_view(self) -> None:
        worker = self._worker
        running = worker is not None and worker.isRunning()
        clone = bool(getattr(worker, "_gui_clone_mode", False))
        self._active_clone_mode = clone
        self._clone_total_accounts = int(getattr(worker, "_gui_clone_total_accounts", 0))
        self._paused = bool(getattr(worker, "_gui_paused", False))
        self._run_started_at = getattr(worker, "_gui_started_at", None)
        self._pause_started_at = getattr(worker, "_gui_pause_started_at", None)
        self._paused_duration = float(getattr(worker, "_gui_paused_duration", 0.0))
        stopping = bool(getattr(worker, "_gui_stopping", False))
        self.start_button.setEnabled(not running)
        self.pause_button.setEnabled(running and not stopping)
        self.stop_button.setEnabled(running and not stopping)
        self.pause_button.setText("▶" if self._paused else "⏸")
        self.pause_button.setToolTip("Tiếp tục" if self._paused else "Tạm dừng")
        (self.elapsed_timer.start if running else self.elapsed_timer.stop)()
        self.task_progress_list.clear()
        self.task_progress_labels.clear()
        self.clone_result_list.clear()
        self.clone_result_list.setVisible(clone)
        self.task_progress_list.setVisible(not clone)
        self._show_progress_root_row = bool(getattr(worker, "_gui_show_progress_root", False))
        if worker is None:
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(0)
            self.progress_bar.setFormat("%p%")
            self.current_activity_label.setText("Đang xử lý: Chưa chạy")
            self.elapsed_time_label.setText("Thời gian đã chạy: 00:00:00")
            self.eta_label.setText("Dự kiến kết thúc: Chưa ước tính")
            return
        total = max(1, int(getattr(worker, "_progress_total", 1)))
        completed = max(0, int(getattr(worker, "_progress_completed", 0)))
        if clone:
            total = max(1, self._clone_total_accounts)
            # Clone dùng ProgressInfo root làm nguồn dữ liệu tiến trình tổng.
            # _progress_completed chỉ phục vụ luồng mô phỏng/legacy nên thường
            manager = getattr(worker, "progress_manager", None)
            root_id = getattr(worker, "_progress_root_id", None)
            root = manager.get(root_id) if manager is not None and root_id else None
            if root is not None:
                total = max(1, root.total)
                completed = root.current
        self.progress_bar.setRange(0, total)
        self.progress_bar.setFormat("%v/%m (%p%)")
        self.progress_bar.setValue(min(total, completed))
        self.current_activity_label.setText("Đang xử lý: " + ("Chuẩn bị…" if running else "Đã kết thúc"))
        manager = getattr(worker, "progress_manager", None)
        if manager is not None:
            progress_items = manager.get_all()
            if clone:
                # Giữ các tài khoản được bật (success/failed) ở trên,
                # tài khoản disabled ở cuối danh sách sau khi refresh.
                account_items = [
                    info for info in progress_items
                    if getattr(info, "category", None) == "account"
                ]
                account_items.sort(
                    key=lambda info: info.status.value in ("disabled", "skipped")
                )
                for account_info in account_items:
                    self._add_clone_progress_item(account_info)
                    for child_info in progress_items:
                        if child_info.parent_id == account_info.id:
                            self._add_clone_progress_item(child_info)
            else:
                for info in progress_items:
                    self._add_standalone_progress_item(info)
        if self._run_started_at is not None:
            self._update_elapsed_time()
        else:
            self.elapsed_time_label.setText("Thời gian đã chạy: 00:00:00")
        if not running:
            self.eta_label.setText("Dự kiến kết thúc: Chưa ước tính")

    def _handle_worker_log(self, serial: str, message: str) -> None:
        if serial == self._selected_serial:
            self._log(f"[{serial}] {message}")

    def _handle_worker_progress(self, serial: str, completed: int, total: int, status: str) -> None:
        if serial == self._selected_serial:
            self._update_progress(completed, total, status)

    def _handle_worker_progress_info(self, serial: str, info, added: bool, clone: bool) -> None:
        if serial != self._selected_serial:
            return
        if clone:
            (self._add_clone_progress_item if added else self._update_clone_progress_item)(info)
        else:
            (self._add_standalone_progress_item if added else self._update_standalone_progress_item)(info)

    def _handle_worker_stage_number(self, serial: str, value: int) -> None:
        if serial == self._selected_serial:
            self.muu_binh_stage_number.setText(str(value))
            self._save_settings()

    def capture_screenshot_to_file(self) -> None:
        """Save one screenshot per click and disable the camera icon until saving ends."""
        if self._screenshot_worker is not None and self._screenshot_worker.isRunning():
            return
        from datetime import datetime
        from pathlib import Path

        serial = self.device_combo.currentData()
        serial = str(serial) if serial is not None else None
        desktop_image = None
        if serial is None:
            screen = QGuiApplication.primaryScreen()
            if screen is None:
                QMessageBox.warning(self, "Không chụp được ảnh", "Không tìm thấy màn hình desktop.")
                return
            desktop_image = screen.grabWindow(0).toImage()
        Path(SCREENSHOT_DIR).mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        path = str(Path(SCREENSHOT_DIR) / f"screenshot_{timestamp}.png")

        self.capture_annotate_button.setEnabled(False)
        self.capture_annotate_button.setToolTip("Đang lưu ảnh chụp…")
        self._log("Đang chụp và lưu ảnh màn hình…")
        worker = ScreenshotCaptureWorker(path, serial, desktop_image, self)
        self._screenshot_worker = worker
        worker.saved.connect(self._on_screenshot_saved)
        worker.failed.connect(self._on_screenshot_failed)
        worker.finished.connect(self._on_screenshot_worker_finished)
        worker.start()

    def _on_screenshot_saved(self, path: str) -> None:
        self.last_screen_short = path
        self._log(f"Đã lưu ảnh màn hình: {path}")

    def _on_screenshot_failed(self, error: str) -> None:
        self._log(f"Lỗi chụp/lưu ảnh màn hình: {error}")
        QMessageBox.warning(self, "Không lưu được ảnh", error)

    def _on_screenshot_worker_finished(self) -> None:
        self.capture_annotate_button.setEnabled(True)
        self.capture_annotate_button.setToolTip(
            "Chụp màn hình và lưu một ảnh vào artifacts/screenshots."
        )
        self._screenshot_worker = None

    def open_screenshot_annotator(self) -> None:
        from pathlib import Path

        SCREENSHOT_DIR_PATH = Path(SCREENSHOT_DIR)
        SCREENSHOT_DIR_PATH.mkdir(parents=True, exist_ok=True)
        latest = None
        if self.last_screen_short and Path(self.last_screen_short).is_file():
            latest = Path(self.last_screen_short)
        else:
            candidates = [
                path for path in SCREENSHOT_DIR_PATH.iterdir()
                if path.is_file() and path.suffix.lower() in {".png", ".jpg", ".jpeg", ".bmp", ".webp"}
            ]
            if candidates:
                latest = max(candidates, key=lambda path: path.stat().st_mtime)
                self.last_screen_short = str(latest)

        serial = self.device_combo.currentData()
        self._open_screenshot_annotator(
            str(serial) if serial is not None else None,
            initial_image=latest,
        )

    def _open_screenshot_annotator(self, serial: str | None, initial_image=None) -> None:
        # Reuse the existing analysis window instead of opening duplicates.
        if self._screenshot_annotator is not None:
            try:
                if self._screenshot_annotator.isVisible():
                    self._screenshot_annotator.raise_()
                    self._screenshot_annotator.activateWindow()
                    return
            except RuntimeError:
                # Qt object was already destroyed.
                self._screenshot_annotator = None

        dialog = ScreenshotAnnotator(
            serial, self,
            on_location_result=self._log_coordinate_result,
            initial_image=initial_image,
        )
        dialog.setModal(False)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        dialog.finished.connect(self._clear_screenshot_annotator_reference)
        dialog.destroyed.connect(self._clear_screenshot_annotator_reference)
        self._screenshot_annotator = dialog
        self._set_analysis_window_lock(True)
        dialog.show()

    def _set_analysis_window_lock(self, locked: bool) -> None:
        """Disable the main UI while the screenshot analyzer is open, except the activity log."""
        if locked:
            if self._analysis_lock_states:
                return
            central = self.centralWidget()
            if central is None:
                return
            widgets_to_lock = list(central.findChildren(QWidget))

            # Snapshot every widget's enabled state before disabling any parent.
            # QWidget.isEnabled() reports effective state, so recording it while
            # ancestors are already disabled would incorrectly save children as disabled.
            self._analysis_lock_states = {
                widget: widget.isEnabled() for widget in widgets_to_lock
            }
            for widget in widgets_to_lock:
                widget.setEnabled(False)
            return

        for widget, was_enabled in list(self._analysis_lock_states.items()):
            try:
                widget.setEnabled(was_enabled)
            except RuntimeError:
                pass
        self._analysis_lock_states.clear()

    def _clear_screenshot_annotator_reference(self, *_args) -> None:
        self._set_analysis_window_lock(False)
        self._screenshot_annotator = None

    def _log_coordinate_result(
        self, text: str, name: str, x: int, y: int,
        ratio_x: float, ratio_y: float, message: str | None = None
    ) -> None:
        if message:
            action = message
        else:
            action = (
                f"Đã chọn tọa độ: {text} -> {name}; pixel=({x}, {y}); "
                f"ratio=({ratio_x:.6f}, {ratio_y:.6f})"
            )

        logging.getLogger("dctq_auto.gui").log_format(
            logging.INFO,
            str(self._selected_device_serial() or "desktop"),
            "GUI",
            "ScreenshotAnnotator",
            action,
        )


    def _selected_device_serial(self):
        return self.device_combo.currentData()

    def _sync_device_list_from_combo(self) -> None:
        self.device_list.blockSignals(True)
        self.device_list.clear()
        for index in range(self.device_combo.count()):
            serial = self.device_combo.itemData(index)
            label = self.device_combo.itemText(index)
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, serial)
            self.device_list.addItem(item)
            if index == self.device_combo.currentIndex():
                self.device_list.setCurrentItem(item)
        self.device_list.blockSignals(False)

    def _update_game_control_buttons(self) -> None:
        worker = self._game_control_worker
        busy = worker is not None and worker.isRunning()
        has_device = self.device_combo.currentData() is not None
        self.game_control_button.setText(
            "Stop Game" if self._game_running else "Start Game"
        )
        self.game_control_button.setEnabled(has_device and not busy)

    def toggle_game(self) -> None:
        if self._game_running:
            answer = QMessageBox.question(
                self,
                "Xác nhận tắt game",
                "Bạn có chắc chắn muốn tắt hoàn toàn game không?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            self._run_game_control("stop")
        else:
            self._run_game_control("start")

    def _check_game_status(self) -> None:
        serial = self.device_combo.currentData()
        worker = self._game_control_worker
        if not serial or (worker is not None and worker.isRunning()):
            return
        self._run_game_control("status")

    def _run_game_control(self, action: str) -> None:
        serial = self.device_combo.currentData()
        if not serial:
            return
        worker = self._game_control_worker
        if worker is not None and worker.isRunning():
            return

        self._update_game_control_buttons()
        self.game_control_button.setEnabled(False)
        if action != "status":
            label = "mở" if action == "start" else "tắt"
            self._log(f"[{serial}] Đang {label} game…")

        worker = GameControlWorker(str(serial), action, self)
        self._game_control_worker = worker
        worker.completed.connect(self._on_game_control_completed)
        worker.failed.connect(self._on_game_control_failed)
        worker.finished.connect(self._on_game_control_finished)
        worker.start()

    def _on_game_control_completed(self, action: str, output: str) -> None:
        if action == "status":
            self._game_running = bool(output.strip())
            self._update_game_control_buttons()
            return

        label = "Start Game" if action == "start" else "Stop Game"
        self._log(f"{label} đã gửi lệnh." + (f" Kết quả: {output}" if output else ""))
        self._check_game_status()

    def _on_game_control_failed(self, action: str, error: str) -> None:
        if action == "status":
            self._game_running = False
            self._update_game_control_buttons()
            self._log(f"Không kiểm tra được trạng thái game: {error}")
            return
        label = "Start Game" if action == "start" else "Stop Game"
        self._log(f"Lỗi {label}: {error}")
        QMessageBox.warning(self, f"Lỗi {label}", error)

    def _on_game_control_finished(self) -> None:
        self._game_control_worker = None
        self._update_game_control_buttons()

    def _on_device_list_selection_changed(self, current, _previous=None) -> None:
        if current is None:
            return
        index = self.device_combo.findData(current.data(Qt.ItemDataRole.UserRole))
        if index >= 0 and index != self.device_combo.currentIndex():
            self.device_combo.setCurrentIndex(index)

    def scan_adb_devices(self) -> None:
        current_serial = self.device_combo.currentData()
        self.scan_button.setEnabled(False)
        self.device_list.setEnabled(False)
        self.device_combo.setEnabled(False)
        try:
            devices = AdbClient.list_devices()
            self.device_combo.clear()
            online_count = 0
            for device in devices:
                serial = device.serial
                try:
                    state = device.get_state()
                except Exception:
                    state = "unavailable"
                online = state == "device"
                status = "đang hoạt động" if online else "mất kết nối"
                self.device_combo.addItem(f"{serial} ({status})", serial)
                if online:
                    online_count += 1

            preferred = current_serial or self._settings.adb_serial
            index = self.device_combo.findData(preferred) if preferred else -1
            self.device_combo.setCurrentIndex(index if index >= 0 else 0)
            self._sync_device_list_from_combo()
            self._log(f"Quét thiết bị: tìm thấy {online_count} thiết bị online.")
        except Exception as exc:
            self.device_combo.clear()
            self._sync_device_list_from_combo()
            self._log(f"Lỗi quét ADB: {exc}.")
        finally:
            self.scan_button.setEnabled(True)
            self.device_list.setEnabled(True)
            self.device_combo.setEnabled(True)
            self._update_game_control_buttons()

    def _current_config(self) -> dict:
        if self.tabs.currentWidget() is self.general_tab:
            return self.general_tab.current_config()
        if self.tabs.tabText(self.tabs.currentIndex()) == "Mưu Binh":
            config = self._game_config()
            config.update({
                "strategy_mode": True,
                "chien_tranh_muu_binh": True,
                "muu_binh_save_screenshot": self.muu_binh_save_screenshot.isChecked(),
                "muu_binh_stage_number": int(self.muu_binh_stage_number.text() or "1"),
            })
            return config
        if self.tabs.tabText(self.tabs.currentIndex()) == "Quốc chiến":
            config = self._game_config()
            config.update({
                "state_war_mode": True,
                "state_war_strategy_path": str(
                    self.state_war_strategy_combo.currentData() or ""
                ),
            })
            return config
        return self._game_config()

    def _game_config(self) -> dict:
        if self.ha_chien_cong.isChecked():
            giao_tranh_mode = {
                "ha_chien_cong": True,
                "chien_cong": self.chien_cong.value(),
                "chon_nha_npc": False,
                "giao_tranh_nhanh_1_co": False,
                "ba_co": False,
                "thoi_gian_giao_tranh": None,
                "su_dung_canh_bat_tran": False,
            }
        else:
            giao_tranh_mode = {
                "ha_chien_cong": False,
                "chien_cong": self.chien_cong.value(),
                "chon_nha_npc": self.chon_nha_npc.isChecked(),
                "giao_tranh_nhanh_1_co": self.giao_tranh_nhanh_1_co.isChecked(),
                "ba_co": self.ba_co.isChecked(),
                "thoi_gian_giao_tranh": (
                    self.thoi_gian_giao_tranh.value()
                    if self.thoi_gian_mode.isChecked()
                    else None
                ),
                "su_dung_canh_bat_tran": self.su_dung_canh_bat_tran.isChecked(),
            }

        if self.tranh_ba_1_co.isChecked():
            tranh_ba_fast_mode = 1
        else:
            tranh_ba_fast_mode = 4

        return {
            "thuc_hien_giao_tranh": self.giao_tranh_group.isChecked(),
            "giao_tranh": self.giao_tranh.value(),
            **giao_tranh_mode,
            "thuc_hien_tranh_ba": self.tranh_ba_group.isChecked(),
            "tranh_ba": self.tranh_ba.value(),
            "mua_luot_knb": self.mua_luot_knb.isChecked(),
            "tranh_ba_fast_mode": tranh_ba_fast_mode,
            "thoi_gian_tranh_ba": (
                self.tranh_ba_thoi_gian.value()
                if self.tranh_ba_thoi_gian_mode.isChecked()
                else None
            ),
            "diem_danh": self.diem_danh.isChecked(),
            "bao_danh_quan_doan": self.bao_danh_quan_doan.isChecked(),
            "dong_gop_knb": self.dong_gop_knb.isChecked(),
            "so_lan_dong_gop_knb": self.so_lan_dong_gop_knb.value(),
            "tham_do_lanh_dia": self.tham_do_lanh_dia.isChecked(),
            "so_lan_tham_do_lanh_dia": self.so_lan_tham_do_lanh_dia.value(),
            "tham_do_lanh_dia_knb": self.tham_do_lanh_dia_knb.isChecked(),
            "nhiem_vu_luu_ly_thap": self.nhiem_vu_luu_ly_thap.isChecked(),
            "so_lan_luu_ly_thap": self.so_lan_luu_ly_thap.value(),
            "luu_ly_thap_knb": self.luu_ly_thap_knb.isChecked(),
        }

    def _prompt_login_credentials(self) -> tuple[str, str] | None:
        dialog = QDialog(self)
        dialog.setWindowTitle("Đăng nhập")
        form = QFormLayout(dialog)
        username = QLineEdit(dialog)
        username.setPlaceholderText("Nhập username")
        password = QLineEdit(dialog)
        password.setEchoMode(QLineEdit.EchoMode.Password)
        password.setPlaceholderText("Nhập password")
        form.addRow("Username:", username)
        form.addRow("Password:", password)
        buttons = QHBoxLayout()
        ok_button = QPushButton("Đăng nhập", dialog)
        cancel_button = QPushButton("Hủy", dialog)
        ok_button.clicked.connect(dialog.accept)
        cancel_button.clicked.connect(dialog.reject)
        buttons.addWidget(ok_button)
        buttons.addWidget(cancel_button)
        form.addRow(buttons)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        user, secret = username.text().strip(), password.text()
        if not user or not secret:
            QMessageBox.warning(self, "Thiếu thông tin", "Vui lòng nhập cả username và password.")
            return None
        return user, secret

    def start_bot(self) -> None:
        serial = self.device_combo.currentData()
        if not serial:
            QMessageBox.warning(
                self,
                "Chưa chọn thiết bị",
                "Hãy quét ADB và chọn thiết bị cần chạy.",
            )
            return
        key = str(serial)
        current = self._workers.get(key)
        if current is not None and current.isRunning():
            return
        config = self._current_config()
        if config.get("state_war_mode") and not config.get("state_war_strategy_path"):
            QMessageBox.warning(self, "Chưa chọn chiến thuật", "Hãy thêm/chọn một file JSON chiến thuật trong tab Quốc chiến.")
            return
        clone = bool(config.get("clone_mode"))
        accounts = []
        clone_total = 0
        if clone:
            account_file = config.get("general_account_file", "")
            if account_file == CURRENT_ACCOUNT:
                accounts = [GameAccount("", "", True, _CURRENT_ACCOUNT_DISPLAY_NAME)]
                config["clone_login"] = config["clone_logout"] = False
            else:
                try:
                    accounts = load_accounts(account_file)
                except (OSError, UnicodeError, ValueError) as exc:
                    QMessageBox.warning(self, "Danh sách tài khoản không hợp lệ", str(exc))
                    return
            clone_total = sum(account.enabled for account in accounts)
            from dctq_auto.config.step_registry import get_clone_step_registry

            steps = get_clone_step_registry().get_enabled_steps(config)
            if len(steps) == 0:
                QMessageBox.warning(
                    self,
                    "Chưa chọn nhiệm vụ",
                    "Hãy chọn ít nhất một nhiệm vụ trong tab Tổng hợp.",
                )
                return
            self._log(f"Tab Clone: đã nạp {len(accounts)} tài khoản. Mật khẩu không được ghi vào nhật ký.")

        from dctq_auto.gui.workers import BotWorker
        worker = BotWorker(
            serial=serial,
            screenshot_dir=self._settings.screenshot_dir,
            config=config,
            parent=self,
        )
        worker._gui_clone_mode = clone
        worker._gui_clone_total_accounts = clone_total
        worker._gui_show_progress_root = bool(config.get("strategy_mode"))
        worker._gui_paused = False
        worker._gui_stopping = False
        worker._gui_started_at = time.monotonic()
        worker._gui_pause_started_at = None
        worker._gui_paused_duration = 0.0
        self._workers[key] = worker
        self._worker = worker
        self._selected_serial = key
        worker.log_message.connect(lambda msg, k=key: self._handle_worker_log(k, msg))
        worker.unsupported_resolution.connect(self._show_unsupported_resolution)
        worker.login_template_error.connect(self._show_login_template_error)
        worker.stage_number_changed.connect(lambda value, k=key: self._handle_worker_stage_number(k, value))
        worker.progress_changed.connect(lambda c, t, m, k=key: self._handle_worker_progress(k, c, t, m))
        worker.progress_info_added.connect(lambda info, k=key, cl=clone: self._handle_worker_progress_info(k, info, True, cl))
        worker.progress_info_changed.connect(lambda info, k=key, cl=clone: self._handle_worker_progress_info(k, info, False, cl))
        worker.finished.connect(lambda k=key: self._on_worker_finished(k))
        self._refresh_selected_worker_view()
        self.current_activity_label.setText("Đang xử lý: Chuẩn bị…")
        self.elapsed_time_label.setText("Thời gian đã chạy: 00:00:00")
        self.eta_label.setText("Dự kiến kết thúc: Chưa ước tính")
        if clone:
            for account in accounts:
                item = QListWidgetItem(account.display_name)
                item.setIcon(self._status_icon("·", "#6e7781") if account.enabled else self._status_icon("×", "#8c959f"))
                item.setData(Qt.ItemDataRole.UserRole, account.display_name)
                item.setData(Qt.ItemDataRole.UserRole + 1, account.enabled)
                self.clone_result_list.addItem(item)
        self._log(f"Đang chạy tác vụ nền trên thiết bị {serial}…")
        worker.start()

        # Refresh worker state after starting the thread so isRunning() is true
        # and the Pause/Stop controls are enabled immediately.
        self.start_button.setEnabled(False)
        self.pause_button.setEnabled(True)
        self.stop_button.setEnabled(True)
        self.elapsed_timer.start()

    def toggle_pause_bot(self) -> None:
        if self._worker is None or not self._worker.isRunning():
            return
        self.resume_bot() if self._paused else self.pause_bot()

    def pause_bot(self) -> None:
        worker = self._worker
        if worker is None or not worker.isRunning() or self._paused:
            return
        worker.pause()
        worker._gui_paused = True
        worker._gui_pause_started_at = time.monotonic()
        self._paused = True
        self._pause_started_at = worker._gui_pause_started_at
        self.pause_button.setText("▶")
        self.pause_button.setToolTip("Tiếp tục")
        self._log(f"[{self._selected_serial}] Đã tạm dừng.")

    def resume_bot(self) -> None:
        worker = self._worker
        if worker is None or not worker.isRunning() or not self._paused:
            return
        now = time.monotonic()
        paused_at = worker._gui_pause_started_at
        if paused_at is not None:
            worker._gui_paused_duration += now - paused_at
        worker._gui_pause_started_at = None
        worker._gui_paused = False
        worker.resume()
        self._paused = False
        self._pause_started_at = None
        self._paused_duration = worker._gui_paused_duration
        self.pause_button.setText("⏸")
        self.pause_button.setToolTip("Tạm dừng")
        self._log(f"[{self._selected_serial}] Tiếp tục tác vụ.")

    def stop_bot(self) -> None:
        worker = self._worker
        if worker is not None and worker.isRunning():
            worker._gui_stopping = True
            worker.resume()
            worker.requestInterruption()
            self.pause_button.setEnabled(False)
            self.stop_button.setEnabled(False)
            self._log(f"[{self._selected_serial}] Đã gửi yêu cầu dừng hẳn.")

    @staticmethod
    def _status_icon(glyph: str, color: str, indent: int = 0) -> QIcon:
        pixmap = QPixmap(18 + indent, 18)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setPen(QColor(color))
        font = QFont()
        font.setBold(True)
        font.setPixelSize(16)
        painter.setFont(font)
        icon_rect = pixmap.rect().adjusted(indent, 0, 0, 0)
        painter.drawText(icon_rect, Qt.AlignmentFlag.AlignCenter, glyph)
        painter.end()
        return QIcon(pixmap)

    def _render_task_progress(self, name: str, state: str, completed: int, total: int) -> None:
        item = self.task_progress_labels.get(name)
        if item is None:
            # Worker status labels can differ slightly in accents/capitalization
            # or legacy wording; resolve them to the visible progress row.
            import unicodedata

            def normalize_label(value: str) -> str:
                value = unicodedata.normalize("NFD", value.casefold())
                return "".join(
                    char for char in value
                    if unicodedata.category(char) != "Mn"
                ).strip()

            normalized_name = normalize_label(name)
            aliases = {
                "ket thuc giao tranh": "ket thuc tran giao tranh",
                "ket thuc tran": "ket thuc tran giao tranh",
                "tim doi thu": "tim doi thu giao tranh",
                "su dung canh bat tran": "su dung canh bat tran",
            }
            normalized_name = aliases.get(normalized_name, normalized_name)
            for visible_name, visible_item in self.task_progress_labels.items():
                normalized_visible = normalize_label(visible_name)
                if normalized_name == normalized_visible:
                    item = visible_item
                    break
            if item is None:
                return
        if state == "done":
            item.setIcon(self._status_icon("✓", "#22863a"))
            prefix = ""
        elif state == "failed":
            item.setIcon(self._status_icon("✗", "#d1242f"))
            prefix = ""
        elif state == "running":
            item.setIcon(self._status_icon("→", "#0969da"))
            prefix = ""
        else:
            item.setIcon(QIcon())
            prefix = "■ " if state == "stopped" else "· "
        show_count = total > 1 or name == "Thăm dò lãnh địa"
        if name in ("Bắt đầu trận Giao Tranh", "Bắt đầu trận Tranh Bá") and show_count:
            detail = f" [{completed}/{total}]"
        else:
            detail = f" {completed}/{total}" if show_count else ""
        item.setText(f"{prefix}{name}{detail}")
        if state == "running":
            self.task_progress_list.scrollToItem(
                item, QAbstractItemView.ScrollHint.PositionAtCenter
            )

    def _render_clone_account_status(self, username: str, state: str) -> None:
        """Render one status icon and plain text for a Clone account."""
        states = {
            "pending": ("·", "#6e7781"),
            "running": ("→", "#0969da"),
            "failed": ("✗", "#d1242f"),
            "success": ("✓", "#22863a"),
            "done": ("✓", "#22863a"),
            "skipped": ("×", "#8c959f"),
            "disabled": ("×", "#8c959f"),
            "stopped": ("■", "#8c959f"),
            "paused": ("Ⅱ", "#bf8700"),
        }
        state_info = states.get(state)
        if state_info is None:
            return
        glyph, color = state_info
        for index in range(self.clone_result_list.count()):
            item = self.clone_result_list.item(index)
            if item.data(Qt.ItemDataRole.UserRole) == username:
                item.setIcon(self._status_icon(glyph, color))
                item.setText(username)
                if state == "running":
                    self.current_activity_label.setText(f"Đang xử lý: {username}")
                    self.clone_result_list.scrollToItem(
                        item, QAbstractItemView.ScrollHint.PositionAtCenter
                    )
                return

    def _add_standalone_progress_item(self, progress_info) -> None:
        if progress_info.category != "standalone":
            return
        if progress_info.parent_id is None:
            if not self._show_progress_root_row:
                return
            row_name = "__progress_root__"
        else:
            row_name = progress_info.name
        if row_name not in self.task_progress_labels:
            item = QListWidgetItem()
            self.task_progress_list.addItem(item)
            self.task_progress_labels[row_name] = item
        self._update_standalone_progress_item(progress_info)

    @staticmethod
    def _format_progress_duration(started_at, finished_at) -> str | None:
        if started_at is None or finished_at is None:
            return None
        elapsed = max(0, int((finished_at - started_at).total_seconds()))
        if elapsed < 3600:
            minutes, seconds = divmod(elapsed, 60)
            return f"{minutes:02d}:{seconds:02d}"
        hours, remainder = divmod(elapsed, 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

    def _update_standalone_progress_item(self, progress_info) -> None:
        if progress_info.category != "standalone":
            return
        if progress_info.parent_id is None:
            if not self._show_progress_root_row:
                return
            row_name = "__progress_root__"
            display_name = progress_info.message or "Ải ?"
        else:
            row_name = progress_info.name
            display_name = progress_info.name
        state = {
            "pending": "pending",
            "running": "running",
            "paused": "paused",
            "success": "done",
            "failed": "failed",
            "skipped": "skipped",
            "stopped": "stopped",
        }.get(progress_info.status.value, "pending")
        self._render_task_progress(
            row_name, state, progress_info.current, progress_info.total
        )
        item = self.task_progress_labels.get(row_name)
        if item is not None and progress_info.parent_id is None:
            prefix = {
                "pending": "· ",
                "stopped": "■ ",
            }.get(state, "")
            item.setText(f"{prefix}{display_name}")
        if item is not None:
            item.setData(Qt.ItemDataRole.UserRole + 2, progress_info.id)
            item.setData(Qt.ItemDataRole.UserRole + 3, progress_info.parent_id)
            details = [progress_info.message] if progress_info.message else []
            if progress_info.total > 1 or progress_info.current:
                details.append(f"Tiến độ: {progress_info.current}/{progress_info.total}")
            if progress_info.error:
                details.append(f"Lỗi: {progress_info.error}")
            if progress_info.started_at:
                details.append(f"Bắt đầu: {progress_info.started_at:%H:%M:%S}")
            if progress_info.finished_at:
                details.append(f"Kết thúc: {progress_info.finished_at:%H:%M:%S}")
            duration = self._format_progress_duration(
                progress_info.started_at, progress_info.finished_at
            )
            if duration is not None:
                details.append(f"Thời lượng: {duration}")
            item.setToolTip("\n".join(details))

    def _add_clone_progress_item(self, progress_info) -> None:
        category = getattr(progress_info, "category", None)
        if category == "standalone" and progress_info.parent_id is not None:
            self._add_clone_child_progress_item(progress_info)
            return
        if category != "account":
            return
        username = getattr(progress_info, "account", None) or progress_info.name
        if not any(
            self.clone_result_list.item(index).data(Qt.ItemDataRole.UserRole) == username
            for index in range(self.clone_result_list.count())
        ):
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, username)
            self.clone_result_list.addItem(item)
        self._render_clone_account_status(username, progress_info.status.value)
        self._set_clone_progress_metadata(username, progress_info)

    def _update_clone_progress_item(self, progress_info) -> None:
        category = getattr(progress_info, "category", None)
        if category == "standalone" and progress_info.parent_id is not None:
            self._update_clone_child_progress_item(progress_info)
            return
        if category != "account":
            return
        username = getattr(progress_info, "account", None) or progress_info.name
        self._render_clone_account_status(username, progress_info.status.value)
        self._set_clone_progress_metadata(username, progress_info)

    def _find_clone_child_item(self, progress_id: str):
        for index in range(self.clone_result_list.count()):
            item = self.clone_result_list.item(index)
            if item.data(Qt.ItemDataRole.UserRole + 2) == progress_id:
                return item
        return None

    def _add_clone_child_progress_item(self, progress_info) -> None:
        item = self._find_clone_child_item(progress_info.id)
        if item is None:
            parent_index = next(
                (
                    index for index in range(self.clone_result_list.count())
                    if self.clone_result_list.item(index).data(Qt.ItemDataRole.UserRole + 2)
                    == progress_info.parent_id
                ),
                -1,
            )
            if parent_index < 0:
                return
            insert_index = parent_index + 1
            while insert_index < self.clone_result_list.count():
                following = self.clone_result_list.item(insert_index)
                if following.data(Qt.ItemDataRole.UserRole + 3) != progress_info.parent_id:
                    break
                insert_index += 1
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole + 2, progress_info.id)
            item.setData(Qt.ItemDataRole.UserRole + 3, progress_info.parent_id)
            self.clone_result_list.insertItem(insert_index, item)
        self._set_clone_child_progress_metadata(item, progress_info)

    def _update_clone_child_progress_item(self, progress_info) -> None:
        item = self._find_clone_child_item(progress_info.id)
        if item is None:
            self._add_clone_child_progress_item(progress_info)
            return
        self._set_clone_child_progress_metadata(item, progress_info)

    def _set_clone_child_progress_metadata(self, item, progress_info) -> None:
        states = {
            "pending": ("·", "#6e7781"),
            "running": ("→", "#0969da"),
            "paused": ("Ⅱ", "#bf8700"),
            "success": ("✓", "#22863a"),
            "failed": ("✗", "#d1242f"),
            "skipped": ("×", "#8c959f"),
            "stopped": ("■", "#8c959f"),
        }
        glyph, color = states.get(progress_info.status.value, ("·", "#6e7781"))
        # Child icon and label share the same indentation beneath the account row.
        item.setIcon(self._status_icon(glyph, color, indent=20))
        display_text = progress_info.message or progress_info.name
        if progress_info.total > 1:
            display_text = f"{display_text} [{progress_info.current}/{progress_info.total}]"
        item.setText(display_text)
        details = [progress_info.message] if progress_info.message else []
        if progress_info.total > 1 or progress_info.current:
            details.append(f"Tiến độ: {progress_info.current}/{progress_info.total}")
        if progress_info.error:
            details.append(f"Lỗi: {progress_info.error}")
        if progress_info.started_at:
            details.append(f"Bắt đầu: {progress_info.started_at:%H:%M:%S}")
        if progress_info.finished_at:
            details.append(f"Kết thúc: {progress_info.finished_at:%H:%M:%S}")
        duration = self._format_progress_duration(
            progress_info.started_at, progress_info.finished_at
        )
        if duration is not None:
            details.append(f"Thời lượng: {duration}")
        item.setToolTip("\n".join(details))

    def _set_clone_progress_metadata(self, username: str, progress_info) -> None:
        for index in range(self.clone_result_list.count()):
            item = self.clone_result_list.item(index)
            if item.data(Qt.ItemDataRole.UserRole) == username:
                item.setData(Qt.ItemDataRole.UserRole + 2, progress_info.id)
                item.setData(Qt.ItemDataRole.UserRole + 3, progress_info.parent_id)
                item.setText(username)
                details = [progress_info.message] if progress_info.message else []
                if progress_info.total > 1 or progress_info.current:
                    details.append(f"Tiến độ: {progress_info.current}/{progress_info.total}")
                if progress_info.error:
                    details.append(f"Lỗi: {progress_info.error}")
                if progress_info.started_at:
                    details.append(f"Bắt đầu: {progress_info.started_at:%H:%M:%S}")
                if progress_info.finished_at:
                    details.append(f"Kết thúc: {progress_info.finished_at:%H:%M:%S}")
                duration = self._format_progress_duration(
                    progress_info.started_at, progress_info.finished_at
                )
                if duration is not None:
                    details.append(f"Thời lượng: {duration}")
                item.setToolTip("\n".join(details))
                return

    # Legacy renderers retained for callers outside the unified Clone GUI path.
    def _update_clone_account_status(self, username: str, state: str) -> None:
        self._render_clone_account_status(username, state)

    def _update_clone_account_result(self, username: str, success: bool) -> None:
        self._render_clone_account_status(username, "success" if success else "failed")

    def _update_task_progress(self, name: str, state: str, completed: int, total: int) -> None:
        self._render_task_progress(name, state, completed, total)

    def _update_progress(self, completed: int, total: int, status: str) -> None:
        if self._active_clone_mode:
            # The account-status signal sets "Đang xử lý: <account>".
            # Keep detailed task/step progress in the log instead of duplicating it here.
            self.progress_bar.setRange(0, max(1, self._clone_total_accounts))
            self.progress_bar.setFormat("%v/%m (%p%)")
            self.progress_bar.setValue(
                max(0, min(self._clone_total_accounts, completed))
            )
            # Per-account results are shown in the scrollable list.
            return
        self.progress_bar.setRange(0, max(1, total))
        self.progress_bar.setFormat("%v/%m (%p%)")
        self.progress_bar.setValue(max(0, min(max(1, total), completed)))

    @staticmethod
    def _format_duration(seconds: float) -> str:
        seconds = max(0, int(seconds))
        hours, remainder = divmod(seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

    def _update_elapsed_time(self) -> None:
        worker = self._worker
        started = getattr(worker, "_gui_started_at", None)
        if worker is None or started is None:
            return
        now = time.monotonic()
        paused = float(getattr(worker, "_gui_paused_duration", 0.0))
        paused_at = getattr(worker, "_gui_pause_started_at", None)
        if getattr(worker, "_gui_paused", False) and paused_at is not None:
            paused += now - paused_at
        self.elapsed_time_label.setText(
            f"Thời gian đã chạy: {self._format_duration(now - started - paused)}"
        )

    def _show_login_template_error(self, account_name: str, message: str) -> None:
        from PySide6.QtWidgets import QApplication

        QApplication.beep()
        self._toast_alert.show_alert(
            "Không nhận diện được màn hình đăng nhập",
            message + "\nVui lòng kiểm tra giao diện game và cập nhật template.",
            duration_ms=3000,
        )

    def _show_unsupported_resolution(self, resolution: str, supported: str) -> None:
        app_name = "DCTQ Auto"
        QMessageBox.warning(
            self,
            "Độ phân giải chưa được hỗ trợ",
            f"{app_name} chưa hỗ trợ {resolution}. "
            f"{app_name} đang hỗ trợ các resolution: {supported}.\n\n"
            "Vui lòng mở Cài đặt LDPlayer (biểu tượng bánh răng) → Hiển thị "
            "→ Độ phân giải, chọn một độ phân giải được hỗ trợ rồi lưu lại. "
            "Sau đó khởi động lại giả lập và chạy lại chương trình.",
        )

    def _on_worker_finished(self, serial: str) -> None:
        worker = self._workers.get(serial)
        if worker is not None:
            worker._gui_paused = False
            worker._gui_pause_started_at = None
            worker._gui_stopping = False
        self._log(f"[{serial}] Worker đã kết thúc.")
        if serial == self._selected_serial:
            self._worker = worker
            self._refresh_selected_worker_view()
            for name, label in self.task_progress_labels.items():
                if label.text().startswith("→"):
                    self._render_task_progress(name, "stopped", 0, 1)

    def _log(self, message: str) -> None:
        """Write activity messages to the application log file."""
        logger = logging.getLogger("dctq_auto")
        normalized = message.casefold()

        if any(token in normalized for token in ("fatal", "critical", "nghiêm trọng")):
            logger.fatal(message)
        elif any(token in normalized for token in ("lỗi", "exception", "traceback")):
            logger.error(message)
        elif any(
            token in normalized
            for token in ("retry", "retrying", "thử lại", "lần thử", "đang thử")
        ):
            logger.warning(message)
        else:
            # Routine GUI/worker diagnostics belong to TRACE; INFO is reserved
            # for STEP lifecycle records emitted by BotWorker.
            logger.log(5, message)
