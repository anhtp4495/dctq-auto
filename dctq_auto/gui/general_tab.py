"""Giao diện cấu hình tab Tổng hợp (chạy lần lượt các tài khoản)."""

from pathlib import Path

from PySide6.QtCore import QDate, Qt, QTimer
from PySide6.QtWidgets import (
    QFileDialog,
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QComboBox,
    QGroupBox,
    QButtonGroup,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from dctq_auto.config.constants import (
    _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG,
    _STEP_NGAY_LE_NOI_DUONG_ONG_NUOC,
    _STEP_TRUONG_THANH,
    _STEP_SU_KIEN_DONG_NGO_MAT_KHO,
    _STEP_SU_KIEN_NOEL_NHIEM_VU_HANG_NGAY,
    _STEP_SU_KIEN_SA_BAN_DIEN_VO,
    _STEP_CHIEN_TRANH_QUOC_CHIEN,
    _STEP_NHAN_THUONG_TAM_QUOC_LENH,
    _STEP_NHAN_THUONG_NHIEM_VU_HANG_NGAY,
    _STEP_QUOC_VAN,
    _STEP_DIEM_DANH,
    _STEP_HOAT_DONG_PHUC_LOI_GIFFCODE,
    _STEP_QUAN_SU_GIAO_TRANH,
    _STEP_QUAN_SU_TRANH_BA,
    _STEP_QUAN_DOAN_BAO_DANH,
    _STEP_QUAN_DOAN_TUI_PHUC,
    _STEP_QUAN_DOAN_CAU_VAN,
    _STEP_QUAN_DOAN_DONG_GOP_KNB,
    _STEP_QUAN_DOAN_DONG_GOP_LUONG_THAO,
    _STEP_QUAN_DOAN_NHAN_THUONG_BOSS,
    _STEP_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN,
    _STEP_CUA_HANG_DANH_VONG_MUA_QUE_LANH,
    _STEP_CHIEN_TRANH_QUAN_DOAN_NHAN_THUONG,
    _STEP_CHIEN_TRANH_QUAN_DOAN_BO_SUNG_PHONG_THU,
    _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_DU_DOAN,
    _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_NHAN_THUONG,
    _STEP_QUAN_DOAN_LANH_DIA_CHIEN_MUU_KE,
    _CURRENT_ACCOUNT_DISPLAY_NAME,
)
from dctq_auto.tasks.common.accounts import CURRENT_ACCOUNT, load_accounts
from dctq_auto.config.step_registry import get_clone_step_registry
from dctq_auto.tasks.common.battle.battle_config import BattleConfig


class GeneralTab(QWidget):
    """Chọn file tài khoản và các nhiệm vụ cần thực hiện cho mỗi tài khoản."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.step_registry = get_clone_step_registry()
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        scroll_area = QScrollArea(self)
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setFrameShape(QScrollArea.Shape.NoFrame)

        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        intro = QLabel(
            "Chạy lần lượt các tài khoản trong file INI. Tài khoản ở [DisabledAccounts] "
            "được giữ trong danh sách nhưng sẽ không chạy."
        )
        intro.setWordWrap(True)
        layout.addWidget(intro)

        file_row = QHBoxLayout()
        self.account_file_combo = QComboBox()
        self.account_file_combo.addItem(_CURRENT_ACCOUNT_DISPLAY_NAME, CURRENT_ACCOUNT)
        self.account_file_combo.setMinimumContentsLength(12)
        self.account_file_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.account_file_combo.setToolTip("Chọn file tài khoản đã dùng trước đây")
        self.account_file_combo.currentIndexChanged.connect(self._update_account_status)
        self.account_file_combo.currentIndexChanged.connect(self._show_selected_file_path)
        self.account_file_combo.activated.connect(self._show_selected_file_path)
        file_row.addWidget(self.account_file_combo, 1)
        self.browse_button = QPushButton("Chọn file…")
        self.browse_button.clicked.connect(self._browse_file)
        file_row.addWidget(self.browse_button)
        layout.addLayout(file_row)

        self.account_status = QLabel("Chưa chọn file tài khoản.")
        self.account_status.setWordWrap(True)
        layout.addWidget(self.account_status)

        tasks_label = QLabel("Nhiệm vụ cho mỗi tài khoản")
        tasks_label.setStyleSheet("font-weight: 600;")
        layout.addWidget(tasks_label)

        phuc_loi_group = QGroupBox("Hoạt động - Phúc lợi")
        phuc_loi_layout = QVBoxLayout(phuc_loi_group)
        self.clone_daily_check_in = self._create_step_checkbox(_STEP_DIEM_DANH)
        self.clone_daily_check_in.setChecked(True)
        self.clone_receive_quoc_van = self._create_step_checkbox(_STEP_QUOC_VAN)
        self.clone_receive_quoc_van.setChecked(False)
        phuc_loi_layout.addWidget(self.clone_receive_quoc_van)
        phuc_loi_layout.addWidget(self.clone_daily_check_in)
        self.clone_giftcode = self._create_step_checkbox(
            _STEP_HOAT_DONG_PHUC_LOI_GIFFCODE
        )
        phuc_loi_layout.addWidget(self.clone_giftcode)

        giftcode_file_row = QHBoxLayout()
        self.giftcode_file_combo = QComboBox()
        self.giftcode_file_combo.addItem("Chưa chọn file Giftcode", "")
        self.giftcode_file_combo.setMinimumContentsLength(12)
        self.giftcode_file_combo.setSizeAdjustPolicy(
            QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
        )
        self.giftcode_file_combo.setToolTip(
            "Chọn file danh sách Giftcode đã dùng trước đây (mỗi dòng là một Giftcode)"
        )
        self.giftcode_file_combo.currentIndexChanged.connect(self._update_giftcode_status)
        giftcode_file_row.addWidget(self.giftcode_file_combo, 1)
        self.giftcode_file_button = QPushButton("Chọn file…")
        self.giftcode_file_button.clicked.connect(self._browse_giftcode_file)
        giftcode_file_row.addWidget(self.giftcode_file_button)
        phuc_loi_layout.addLayout(giftcode_file_row)

        self.giftcode_status = QLabel("Chưa chọn file Giftcode.")
        self.giftcode_status.setWordWrap(True)
        phuc_loi_layout.addWidget(self.giftcode_status)
        layout.addWidget(phuc_loi_group)

        ngay_le_group = QGroupBox("Hoạt động - Ngày lễ")
        ngay_le_layout = QVBoxLayout(ngay_le_group)
        self.clone_ngay_le_tranh_doat_luong_lang = self._create_step_checkbox(
            _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG
        )
        ngay_le_layout.addWidget(self.clone_ngay_le_tranh_doat_luong_lang)
        self.clone_ngay_le_noi_duong_ong_nuoc = self._create_step_checkbox(
            _STEP_NGAY_LE_NOI_DUONG_ONG_NUOC
        )
        ngay_le_layout.addWidget(self.clone_ngay_le_noi_duong_ong_nuoc)
        layout.addWidget(ngay_le_group)

        maturity_group = QGroupBox("Trưởng thành")
        maturity_layout = QVBoxLayout(maturity_group)
        self.clone_maturity = self._create_step_checkbox(_STEP_TRUONG_THANH)
        maturity_layout.addWidget(self.clone_maturity)
        layout.addWidget(maturity_group)

        guild_group = QGroupBox("Quân đoàn")
        guild_layout = QVBoxLayout(guild_group)
        self.clone_guild_check_in = self._create_step_checkbox(_STEP_QUAN_DOAN_BAO_DANH)
        self.clone_guild_check_in.setChecked(True)
        self.clone_receive_lucky_bag = self._create_step_checkbox(_STEP_QUAN_DOAN_TUI_PHUC)
        self.clone_receive_lucky_bag.setChecked(True)
        self.clone_guild_fortune = self._create_step_checkbox(_STEP_QUAN_DOAN_CAU_VAN)
        self.clone_guild_donate_knb = self._create_step_checkbox(_STEP_QUAN_DOAN_DONG_GOP_KNB)
        self.clone_guild_donate_rations = self._create_step_checkbox(_STEP_QUAN_DOAN_DONG_GOP_LUONG_THAO)
        self.clone_guild_boss_reward = self._create_step_checkbox(_STEP_QUAN_DOAN_NHAN_THUONG_BOSS)
        self.clone_guild_hero_legend = self._create_step_checkbox(_STEP_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN)
        for checkbox in (
            self.clone_guild_check_in,
            self.clone_receive_lucky_bag,
            self.clone_guild_fortune,
            self.clone_guild_donate_knb,
            self.clone_guild_donate_rations,
            self.clone_guild_boss_reward,
            self.clone_guild_hero_legend,
        ):
            guild_layout.addWidget(checkbox)
        layout.addWidget(guild_group)

        shop_group = QGroupBox("Cửa hàng")
        shop_layout = QVBoxLayout(shop_group)
        self.clone_buy_fortune_lot = self._create_step_checkbox(_STEP_CUA_HANG_DANH_VONG_MUA_QUE_LANH)
        shop_layout.addWidget(self.clone_buy_fortune_lot)
        layout.addWidget(shop_group)
        war_group = QGroupBox("Chiến tranh")
        war_layout = QVBoxLayout(war_group)
        self.clone_quan_su_giao_tranh = self._create_step_checkbox(_STEP_QUAN_SU_GIAO_TRANH)
        war_layout.addWidget(self.clone_quan_su_giao_tranh)

        battle_count_row = QHBoxLayout()
        battle_count_row.addWidget(QLabel("Số trận:"))
        self.clone_battle_count = QSpinBox()
        self.clone_battle_count.setRange(1, 60)
        self.clone_battle_count.setValue(6)
        self.clone_battle_count.setKeyboardTracking(False)
        battle_count_row.addWidget(self.clone_battle_count)
        battle_count_row.addStretch(1)
        war_layout.addLayout(battle_count_row)

        self.clone_battle_mode_group = QButtonGroup(self)
        self.clone_battle_mode_group.setExclusive(True)
        self.clone_battle_mode_time_limit = QCheckBox("Thời gian tối đa")
        self.clone_battle_mode_fast = QCheckBox("Nhanh 1 cờ")
        self.clone_battle_mode_normal = QCheckBox("Bình thường")
        self.clone_battle_mode_group.addButton(self.clone_battle_mode_fast, 1)
        self.clone_battle_mode_group.addButton(self.clone_battle_mode_normal, 2)
        self.clone_battle_mode_group.addButton(self.clone_battle_mode_time_limit, 3)
        self.clone_battle_mode_time_limit.setChecked(True)

        battle_mode_row = QHBoxLayout()
        battle_mode_row.addWidget(QLabel("Chế độ:"))
        battle_mode_row.addWidget(self.clone_battle_mode_time_limit)
        self.clone_battle_time_limit = QSpinBox()
        self.clone_battle_time_limit.setRange(1, 180)
        self.clone_battle_time_limit.setValue(45)
        self.clone_battle_time_limit.setSuffix(" giây")
        self.clone_battle_time_limit.setKeyboardTracking(False)
        battle_mode_row.addWidget(self.clone_battle_time_limit)
        battle_mode_row.addStretch(1)
        war_layout.addLayout(battle_mode_row)

        battle_mode_fast_row = QHBoxLayout()
        battle_mode_fast_row.addSpacing(47)
        battle_mode_fast_row.addWidget(self.clone_battle_mode_fast)
        battle_mode_fast_row.addStretch(1)
        war_layout.addLayout(battle_mode_fast_row)

        battle_mode_normal_row = QHBoxLayout()
        battle_mode_normal_row.addSpacing(47)
        battle_mode_normal_row.addWidget(self.clone_battle_mode_normal)
        battle_mode_normal_row.addStretch(1)
        war_layout.addLayout(battle_mode_normal_row)

        self.clone_battle_mode_time_limit.toggled.connect(
            self.clone_battle_time_limit.setEnabled
        )
        self.clone_battle_time_limit.setEnabled(True)

        self.clone_battle_mode_hint = QLabel()
        self.clone_battle_mode_hint.setWordWrap(True)
        self.clone_battle_mode_hint.setStyleSheet("color: #777;")
        war_layout.addWidget(self.clone_battle_mode_hint)

        battle_mode_hints = {
            1: "Chỉ cần thắng trận là kết thúc.",
            2: "Giao tranh đến khi tiêu diệt hết mục tiêu.",
            3: "Giới hạn thời gian trận giao tranh.",
        }
        for mode_id, hint in battle_mode_hints.items():
            self.clone_battle_mode_group.button(mode_id).toggled.connect(
                lambda checked, text=hint: (
                    self.clone_battle_mode_hint.setText(text) if checked else None
                )
            )
        self.clone_battle_mode_hint.setText(
            battle_mode_hints[self.clone_battle_mode_group.checkedId()]
        )

        self.clone_quan_su_tranh_ba = self._create_step_checkbox(_STEP_QUAN_SU_TRANH_BA)
        war_layout.addWidget(self.clone_quan_su_tranh_ba)

        ranked_battle_count_row = QHBoxLayout()
        ranked_battle_count_label = QLabel("Số trận:")
        ranked_battle_count_row.addWidget(ranked_battle_count_label)
        self.clone_ranked_battle_count = QSpinBox()
        self.clone_ranked_battle_count.setRange(1, 15)
        self.clone_ranked_battle_count.setValue(6)
        self.clone_ranked_battle_count.setKeyboardTracking(False)
        ranked_battle_count_row.addWidget(self.clone_ranked_battle_count)
        ranked_battle_count_row.addStretch(1)
        war_layout.addLayout(ranked_battle_count_row)

        self.clone_ranked_battle_refill = QCheckBox(
            "Mua lượt Tranh Bá (KNB)"
        )
        self.clone_ranked_battle_refill.setChecked(False)

        ranked_battle_refill_row = QHBoxLayout()
        ranked_battle_refill_row.addSpacing(47)
        ranked_battle_refill_row.addWidget(self.clone_ranked_battle_refill)
        ranked_battle_refill_row.addStretch(1)
        war_layout.addLayout(ranked_battle_refill_row)

        self.clone_ranked_battle_mode_group = QButtonGroup(self)
        self.clone_ranked_battle_mode_group.setExclusive(True)
        self.clone_ranked_battle_mode_time_limit = QCheckBox("Thời gian tối đa")
        self.clone_ranked_battle_mode_fast = QCheckBox("Nhanh 1 cờ")
        self.clone_ranked_battle_mode_normal = QCheckBox("Bình thường")
        self.clone_ranked_battle_mode_group.addButton(self.clone_ranked_battle_mode_fast, 1)
        self.clone_ranked_battle_mode_group.addButton(self.clone_ranked_battle_mode_normal, 2)
        self.clone_ranked_battle_mode_group.addButton(self.clone_ranked_battle_mode_time_limit, 3)
        self.clone_ranked_battle_mode_time_limit.setChecked(True)

        ranked_battle_time_row = QHBoxLayout()
        ranked_battle_mode_label = QLabel("Chế độ:")
        ranked_battle_time_row.addWidget(ranked_battle_mode_label)
        ranked_battle_time_row.addWidget(self.clone_ranked_battle_mode_time_limit)
        self.clone_ranked_battle_time_limit = QSpinBox()
        self.clone_ranked_battle_time_limit.setRange(1, 180)
        self.clone_ranked_battle_time_limit.setValue(45)
        self.clone_ranked_battle_time_limit.setSuffix(" giây")
        self.clone_ranked_battle_time_limit.setKeyboardTracking(False)
        ranked_battle_time_row.addWidget(self.clone_ranked_battle_time_limit)
        ranked_battle_time_row.addStretch(1)
        war_layout.addLayout(ranked_battle_time_row)

        ranked_battle_fast_row = QHBoxLayout()
        ranked_battle_fast_row.addSpacing(47)
        ranked_battle_fast_row.addWidget(self.clone_ranked_battle_mode_fast)
        ranked_battle_fast_row.addStretch(1)
        war_layout.addLayout(ranked_battle_fast_row)

        ranked_battle_normal_row = QHBoxLayout()
        ranked_battle_normal_row.addSpacing(47)
        ranked_battle_normal_row.addWidget(self.clone_ranked_battle_mode_normal)
        ranked_battle_normal_row.addStretch(1)
        war_layout.addLayout(ranked_battle_normal_row)

        self.clone_ranked_battle_mode_time_limit.toggled.connect(
            self.clone_ranked_battle_time_limit.setEnabled
        )
        self.clone_ranked_battle_time_limit.setEnabled(True)

        self.clone_ranked_battle_mode_hint = QLabel()
        self.clone_ranked_battle_mode_hint.setWordWrap(True)
        self.clone_ranked_battle_mode_hint.setStyleSheet("color: #777;")
        war_layout.addWidget(self.clone_ranked_battle_mode_hint)

        ranked_battle_mode_hints = {
            1: "Chỉ cần thắng trận là kết thúc.",
            2: "Tranh Bá đến khi tiêu diệt hết mục tiêu.",
            3: "Giới hạn thời gian trận Tranh Bá.",
        }
        for mode_id, hint in ranked_battle_mode_hints.items():
            self.clone_ranked_battle_mode_group.button(mode_id).toggled.connect(
                lambda checked, text=hint: (
                    self.clone_ranked_battle_mode_hint.setText(text)
                    if checked else None
                )
            )
        self.clone_ranked_battle_mode_hint.setText(
            ranked_battle_mode_hints[self.clone_ranked_battle_mode_group.checkedId()]
        )

        layout.addWidget(war_group)

        event_group = QGroupBox("Sự kiện")
        event_layout = QVBoxLayout(event_group)
        self.clone_su_kien_dong_ngo_mat_kho = self._create_step_checkbox(_STEP_SU_KIEN_DONG_NGO_MAT_KHO)
        self.clone_su_kien_sa_ban_dien_vo = self._create_step_checkbox(_STEP_SU_KIEN_SA_BAN_DIEN_VO)
        self.noel_daily_mission = self._create_step_checkbox(_STEP_SU_KIEN_NOEL_NHIEM_VU_HANG_NGAY)
        event_layout.addWidget(self.clone_su_kien_dong_ngo_mat_kho)
        event_layout.addWidget(self.clone_su_kien_sa_ban_dien_vo)
        event_layout.addWidget(self.noel_daily_mission)
        layout.addWidget(event_group)

        self.clone_quoc_chien = self._create_step_checkbox(_STEP_CHIEN_TRANH_QUOC_CHIEN)
        layout.addWidget(self.clone_quoc_chien)
        reward_group = QGroupBox("Nhận thưởng")
        reward_layout = QVBoxLayout(reward_group)
        self.clone_reward_tam_quoc_lenh = self._create_step_checkbox(_STEP_NHAN_THUONG_TAM_QUOC_LENH)
        self.clone_reward_daily_missions = self._create_step_checkbox(_STEP_NHAN_THUONG_NHIEM_VU_HANG_NGAY)
        reward_layout.addWidget(self.clone_reward_tam_quoc_lenh)
        reward_layout.addWidget(self.clone_reward_daily_missions)
        self.clone_reward_guild = self._create_step_checkbox(_STEP_CHIEN_TRANH_QUAN_DOAN_NHAN_THUONG)
        reward_layout.addWidget(self.clone_reward_guild)
        self.clone_regional_ranked_battle_prediction = self._create_step_checkbox(
            _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_DU_DOAN
        )
        regional_prediction_row = QHBoxLayout()
        regional_prediction_row.addWidget(self.clone_regional_ranked_battle_prediction)
        regional_prediction_row.addWidget(QLabel("Bảng đấu:"))
        self.clone_regional_ranked_battle_table = QComboBox()
        for table_name in ("Thanh Long", "Bạch Hổ", "Chu Tước", "Huyền Vũ"):
            self.clone_regional_ranked_battle_table.addItem(table_name, table_name)
        regional_prediction_row.addWidget(self.clone_regional_ranked_battle_table)
        regional_prediction_row.addWidget(QLabel("Người chơi:"))
        self.clone_regional_ranked_battle_rank = QComboBox()
        for rank in range(1, 17):
            self.clone_regional_ranked_battle_rank.addItem(f"Top {rank}", rank)
        regional_prediction_row.addWidget(self.clone_regional_ranked_battle_rank)
        regional_prediction_row.addStretch(1)
        reward_layout.addLayout(regional_prediction_row)
        self.clone_reward_regional_ranked_battle_prediction = self._create_step_checkbox(
            _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_NHAN_THUONG
        )
        reward_layout.addWidget(self.clone_reward_regional_ranked_battle_prediction)
        layout.addWidget(reward_group)

        self._regional_prediction_mode = None
        self._update_regional_prediction_options()
        self._regional_prediction_timer = QTimer(self)
        self._regional_prediction_timer.setInterval(60_000)
        self._regional_prediction_timer.timeout.connect(
            self._update_regional_prediction_options
        )
        self._regional_prediction_timer.start()

        donation_group = QGroupBox("Quyên góp")
        donation_layout = QVBoxLayout(donation_group)
        self.clone_war_guild_defense_reinforcement = self._create_step_checkbox(_STEP_CHIEN_TRANH_QUAN_DOAN_BO_SUNG_PHONG_THU)
        self.clone_guild_territory_war_tactics = self._create_step_checkbox(_STEP_QUAN_DOAN_LANH_DIA_CHIEN_MUU_KE)
        donation_layout.addWidget(self.clone_war_guild_defense_reinforcement)
        donation_layout.addWidget(self.clone_guild_territory_war_tactics)
        layout.addWidget(donation_group)

        layout.addStretch(1)
        # Giữ đủ chiều rộng tối thiểu cho các điều khiển; nếu cửa sổ hẹp,
        # người dùng có thể cuộn ngang để thấy các checkbox bị khuất.
        page.setMinimumWidth(layout.minimumSize().width())
        scroll_area.setWidget(page)
        outer_layout.addWidget(scroll_area)

    def _update_regional_prediction_options(self) -> None:
        """Update prediction choices based on the current month and day."""
        today = QDate.currentDate()
        month = today.month()
        day = today.day()

        if month % 2 == 0:
            if 11 <= day <= 18:
                mode = ("tables", 16)
            elif 19 <= day <= 21:
                mode = ("regional_champion", 4)
            else:
                mode = ("disabled", 0)
        else:
            if 4 <= day <= 11:
                mode = ("tables", 16)
            elif 12 <= day <= 15:
                mode = ("world_champion", 4)
            else:
                mode = ("disabled", 0)

        if mode == self._regional_prediction_mode:
            return
        self._regional_prediction_mode = mode

        table_combo = self.clone_regional_ranked_battle_table
        rank_combo = self.clone_regional_ranked_battle_rank
        table_combo.blockSignals(True)
        rank_combo.blockSignals(True)
        table_combo.clear()
        rank_combo.clear()

        mode_name, rank_count = mode
        if mode_name == "tables":
            for table_name in ("Thanh Long", "Bạch Hổ", "Chu Tước", "Huyền Vũ"):
                table_combo.addItem(table_name, table_name)
            table_combo.setEnabled(True)
            table_combo.setToolTip("Chọn một trong bốn bảng đấu.")
        elif mode_name == "regional_champion":
            table_combo.addItem("Quán quân khu vực", "regional_champion")
            table_combo.setEnabled(False)
            table_combo.setToolTip("Tự động chọn Quán quân khu vực trong tháng chẵn.")
        elif mode_name == "world_champion":
            table_combo.addItem("Quán quân thế giới", "world_champion")
            table_combo.setEnabled(False)
            table_combo.setToolTip("Tự động chọn Quán quân thế giới trong tháng lẻ.")
        else:
            table_combo.addItem("Không trong thời gian dự đoán", "")
            table_combo.setEnabled(False)
            table_combo.setToolTip("Chỉ mở lựa chọn trong thời gian diễn ra dự đoán.")

        for rank in range(1, rank_count + 1):
            rank_combo.addItem(f"Top {rank}", rank)
        rank_combo.setEnabled(rank_count > 0)
        rank_combo.setToolTip(
            f"Chọn thứ hạng cần dự đoán (Top 1–{rank_count})."
            if rank_count else "Ngoài thời gian dự đoán."
        )
        table_combo.blockSignals(False)
        rank_combo.blockSignals(False)

    def _create_step_checkbox(self, step_id: str) -> QCheckBox:
        """Create a Clone task checkbox using metadata from steps.json."""
        checkbox = QCheckBox(self.step_registry.get_label(step_id))
        checkbox.setProperty("step_id", step_id)
        return checkbox

    def _browse_giftcode_file(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Chọn file danh sách Giftcode",
            str(Path.home()),
            "Text files (*.txt);;All files (*)",
        )
        if filename:
            self.add_giftcode_file(filename)

    def add_giftcode_file(self, filename: str) -> None:
        """Add a selected giftcode file to the dropdown, keeping paths unique."""
        filename = str(Path(filename).expanduser().resolve())
        index = self.giftcode_file_combo.findData(filename)
        if index < 0:
            self.giftcode_file_combo.addItem(Path(filename).name, filename)
            index = self.giftcode_file_combo.count() - 1
        self.giftcode_file_combo.setCurrentIndex(index)

    def set_giftcode_files(self, filenames: list[str], selected: str = "") -> None:
        """Restore previously used giftcode file paths from application settings."""
        self.giftcode_file_combo.blockSignals(True)
        self.giftcode_file_combo.clear()
        self.giftcode_file_combo.addItem("Chưa chọn file Giftcode", "")
        seen = set()
        for filename in filenames:
            if not filename:
                continue
            path = str(Path(filename).expanduser())
            if path not in seen:
                self.giftcode_file_combo.addItem(Path(path).name, path)
                seen.add(path)
        if selected:
            path = str(Path(selected).expanduser())
            index = self.giftcode_file_combo.findData(path)
            if index < 0:
                self.giftcode_file_combo.addItem(Path(path).name, path)
                index = self.giftcode_file_combo.count() - 1
            self.giftcode_file_combo.setCurrentIndex(index)
        else:
            self.giftcode_file_combo.setCurrentIndex(0)
        self.giftcode_file_combo.blockSignals(False)
        self._update_giftcode_status()

    def set_giftcode_file(self, filename: str) -> None:
        """Đặt đường dẫn file chứa danh sách Giftcode."""
        if not filename:
            self.giftcode_file_combo.setCurrentIndex(0)
            return
        self.add_giftcode_file(filename)

    def giftcode_file(self) -> str:
        return str(self.giftcode_file_combo.currentData() or "").strip()

    def giftcode_files(self) -> list[str]:
        return [
            str(self.giftcode_file_combo.itemData(index))
            for index in range(self.giftcode_file_combo.count())
            if self.giftcode_file_combo.itemData(index)
        ]

    def _update_giftcode_status(self, *_args) -> None:
        filename = self.giftcode_file()
        if not filename:
            self.giftcode_status.setText("Chưa chọn file Giftcode.")
            return
        try:
            codes = [
                line.strip()
                for line in Path(filename).expanduser().read_text(
                    encoding="utf-8-sig"
                ).splitlines()
                if line.strip()
            ]
        except FileNotFoundError:
            self.giftcode_status.setText("Chưa tìm thấy file. Hãy kiểm tra đường dẫn.")
        except (OSError, UnicodeError) as exc:
            self.giftcode_status.setText(str(exc))
        else:
            if codes:
                self.giftcode_status.setText(f"Đã tải {len(codes)} Giftcode hợp lệ.")
            else:
                self.giftcode_status.setText("File chưa có Giftcode hợp lệ.")

    def _browse_file(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Chọn danh sách tài khoản",
            str(Path.home()),
            "INI files (*.ini);;All files (*)",
        )
        if filename:
            self.add_account_file(filename)

    def add_account_file(self, filename: str) -> None:
        """Add a selected account file to the dropdown, keeping paths unique."""
        filename = str(Path(filename).expanduser().resolve())
        index = self.account_file_combo.findData(filename)
        if index < 0:
            self.account_file_combo.addItem(Path(filename).name, filename)
            index = self.account_file_combo.count() - 1
        self.account_file_combo.setCurrentIndex(index)

    def set_account_files(self, filenames: list[str], selected: str = "") -> None:
        """Restore previously used file paths from application settings."""
        self.account_file_combo.blockSignals(True)
        self.account_file_combo.clear()
        self.account_file_combo.addItem(_CURRENT_ACCOUNT_DISPLAY_NAME, CURRENT_ACCOUNT)
        seen = set()
        for filename in filenames:
            if not filename:
                continue
            path = str(Path(filename).expanduser())
            if path not in seen:
                self.account_file_combo.addItem(Path(path).name, path)
                seen.add(path)
        if selected:
            path = str(Path(selected).expanduser())
            index = self.account_file_combo.findData(path)
            if index < 0:
                self.account_file_combo.addItem(path, path)
                index = self.account_file_combo.count() - 1
            self.account_file_combo.setCurrentIndex(index)
        else:
            self.account_file_combo.setCurrentIndex(0)
        self.account_file_combo.blockSignals(False)
        self._update_account_status()

    def _show_selected_file_path(self, *_args) -> None:
        filename = self.account_file()

    def account_file(self) -> str:
        value = self.account_file_combo.currentData()
        return str(value or self.account_file_combo.currentText()).strip()

    def account_files(self) -> list[str]:
        return [
            str(self.account_file_combo.itemData(index) or self.account_file_combo.itemText(index))
            for index in range(self.account_file_combo.count())
            if self.account_file_combo.itemData(index) != CURRENT_ACCOUNT
        ]

    def _update_account_status(self, *_args) -> None:
        filename = self.account_file()
        if filename == CURRENT_ACCOUNT:
            self.account_status.setText(
                "Sử dụng tài khoản đang đăng nhập trên thiết bị; bỏ qua đăng nhập và đăng xuất."
            )
            return
        if not filename:
            self.account_status.setText("Chưa chọn file tài khoản.")
            return
        try:
            accounts = load_accounts(filename)
        except FileNotFoundError:
            self.account_status.setText("Chưa tìm thấy file. Hãy kiểm tra đường dẫn.")
        except (OSError, UnicodeError, ValueError) as exc:
            self.account_status.setText(str(exc))
        else:
            enabled = sum(account.enabled for account in accounts)
            disabled = len(accounts) - enabled
            self.account_status.setText(
                f"Đã đọc {len(accounts)} tài khoản: {enabled} bật, {disabled} vô hiệu hóa."
            )

    def current_config(self) -> dict:
        """Lấy cấu hình clone; không đưa mật khẩu vào cấu hình hoặc nhật ký."""
        return {
            "clone_mode": True,
            "general_account_file": self.account_file(),
            "general_giftcode_file": self.giftcode_file(),
            "clone_login": True,
            _STEP_DIEM_DANH: self.clone_daily_check_in.isChecked(),
            _STEP_QUOC_VAN: self.clone_receive_quoc_van.isChecked(),
            _STEP_HOAT_DONG_PHUC_LOI_GIFFCODE: self.clone_giftcode.isChecked(),
            _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG: (
                self.clone_ngay_le_tranh_doat_luong_lang.isChecked()
            ),
            _STEP_NGAY_LE_NOI_DUONG_ONG_NUOC: (
                self.clone_ngay_le_noi_duong_ong_nuoc.isChecked()
            ),
            _STEP_TRUONG_THANH: self.clone_maturity.isChecked(),
            _STEP_NHAN_THUONG_NHIEM_VU_HANG_NGAY: self.clone_reward_daily_missions.isChecked(),
            _STEP_QUAN_DOAN_BAO_DANH: self.clone_guild_check_in.isChecked(),
            _STEP_QUAN_DOAN_TUI_PHUC: self.clone_receive_lucky_bag.isChecked(),
            _STEP_QUAN_DOAN_CAU_VAN: self.clone_guild_fortune.isChecked(),
            _STEP_QUAN_DOAN_DONG_GOP_KNB: self.clone_guild_donate_knb.isChecked(),
            _STEP_QUAN_DOAN_DONG_GOP_LUONG_THAO: self.clone_guild_donate_rations.isChecked(),
            _STEP_QUAN_DOAN_NHAN_THUONG_BOSS: self.clone_guild_boss_reward.isChecked(),
            _STEP_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN: self.clone_guild_hero_legend.isChecked(),
            _STEP_CUA_HANG_DANH_VONG_MUA_QUE_LANH: self.clone_buy_fortune_lot.isChecked(),
            _STEP_QUAN_SU_GIAO_TRANH: self.clone_quan_su_giao_tranh.isChecked(),
            "battle_config": BattleConfig(
                battle_count=self.clone_battle_count.value(),
                mode={
                    1: "fast",
                    2: "normal",
                    3: "time_limit",
                }[self.clone_battle_mode_group.checkedId()],
                time_limit_seconds=self.clone_battle_time_limit.value(),
                refill=True,
            ),
            _STEP_QUAN_SU_TRANH_BA: self.clone_quan_su_tranh_ba.isChecked(),
            _STEP_SU_KIEN_DONG_NGO_MAT_KHO: self.clone_su_kien_dong_ngo_mat_kho.isChecked(),
            _STEP_SU_KIEN_SA_BAN_DIEN_VO: self.clone_su_kien_sa_ban_dien_vo.isChecked(),
            _STEP_SU_KIEN_NOEL_NHIEM_VU_HANG_NGAY: self.noel_daily_mission.isChecked(),
            "ranked_battle_config": BattleConfig(
                battle_count=self.clone_ranked_battle_count.value(),
                mode={
                    1: "fast",
                    2: "normal",
                    3: "time_limit",
                }[self.clone_ranked_battle_mode_group.checkedId()],
                time_limit_seconds=self.clone_ranked_battle_time_limit.value(),
                refill=self.clone_ranked_battle_refill.isChecked(),
            ),
            _STEP_CHIEN_TRANH_QUOC_CHIEN: self.clone_quoc_chien.isChecked(),
            _STEP_CHIEN_TRANH_QUAN_DOAN_NHAN_THUONG: self.clone_reward_guild.isChecked(),
            _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_DU_DOAN: self.clone_regional_ranked_battle_prediction.isChecked(),
            _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_NHAN_THUONG: self.clone_reward_regional_ranked_battle_prediction.isChecked(),
            "regional_ranked_battle_prediction_target": (
                "top64" if self._regional_prediction_mode[0] == "tables"
                else "top4" if self._regional_prediction_mode[0] in {
                    "regional_champion", "world_champion"
                }
                else None
            ),
            "regional_ranked_battle_prediction_table": (
                self.clone_regional_ranked_battle_table.currentData()
                if self._regional_prediction_mode[0] != "disabled"
                else None
            ),
            "regional_ranked_battle_prediction_rank": (
                self.clone_regional_ranked_battle_rank.currentData()
                if self._regional_prediction_mode[0] != "disabled"
                else None
            ),
            "regional_ranked_battle_prediction_global_rank": (
                (
                    {"Thanh Long": 0, "Bạch Hổ": 16, "Chu Tước": 32, "Huyền Vũ": 48}.get(
                        self.clone_regional_ranked_battle_table.currentData(), 0
                    )
                    + self.clone_regional_ranked_battle_rank.currentData()
                )
                if self._regional_prediction_mode[0] == "tables"
                else None
            ),
            _STEP_CHIEN_TRANH_QUAN_DOAN_BO_SUNG_PHONG_THU: self.clone_war_guild_defense_reinforcement.isChecked(),
            _STEP_QUAN_DOAN_LANH_DIA_CHIEN_MUU_KE: self.clone_guild_territory_war_tactics.isChecked(),
            _STEP_NHAN_THUONG_TAM_QUOC_LENH: self.clone_reward_tam_quoc_lenh.isChecked(),
            "clone_logout": True,
        }
