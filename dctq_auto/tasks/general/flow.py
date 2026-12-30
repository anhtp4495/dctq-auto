"""Luồng dùng chung cho đăng nhập/đăng xuất và thao tác game theo tài khoản.

Tách khỏi GUI worker để các tab/nhiệm vụ có thể gọi lại cùng một luồng.
"""
import re
import logging
import cv2
import numpy as np
from difflib import SequenceMatcher
import shlex
import time
import unicodedata
from datetime import datetime, time as datetime_time
from pathlib import Path

from PIL import ImageOps

from dctq_auto.adb.client import AdbClient
from dctq_auto.tasks.common.accounts import CURRENT_ACCOUNT, GameAccount, load_accounts
from dctq_auto.config.step_registry import get_clone_step_registry
from dctq_auto.config.constants import (
    _CURRENT_ACCOUNT_DISPLAY_NAME,
    _STEP_CUA_HANG_THAN_BI,
    _STEP_CUA_HANG_THAN_BINH,
    _STEP_CUA_HANG_DANH_VONG_MUA_QUE_LANH,
    _STEP_CHIEN_TRANH_QUAN_DOAN_BO_SUNG_PHONG_THU,
    _STEP_CHIEN_TRANH_QUAN_DOAN_NHAN_THUONG,
    _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_DU_DOAN,
    _STEP_CHIEN_TRANH_QUOC_CHIEN,
    _STEP_DIEM_DANH,
    _STEP_HOAT_DONG_PHUC_LOI_GIFFCODE,
    _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG,
    _STEP_TRUNG_THU_THUE,
    _STEP_NHAN_THUONG_NHIEM_VU_HANG_NGAY,
    _STEP_NHAN_THUONG_TAM_QUOC_LENH,
    _STEP_QUAN_DOAN_BAO_DANH,
    _STEP_QUAN_DOAN_CAU_VAN,
    _STEP_QUAN_DOAN_DONG_GOP_KNB,
    _STEP_QUAN_DOAN_DONG_GOP_LUONG_THAO,
    _STEP_QUAN_DOAN_NHAN_THUONG_BOSS,
    _STEP_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN,
    _STEP_QUAN_DOAN_TUI_PHUC,
    _STEP_QUAN_SU_GIAO_TRANH,
    _STEP_QUAN_SU_TRANH_BA,
    _STEP_QUOC_VAN,
    _STEP_SU_KIEN_NOEL_NHIEM_VU_HANG_NGAY,
    _STEP_SU_KIEN_SA_BAN_DIEN_VO,
    _STEP_TRUONG_THANH,
)
from dctq_auto.progress import ProgressStatus
from dctq_auto.tasks.common.screen_lifecycle import ScreenLifecycleManager


_TRACE = 5


def close_shop():
    """Placeholder: logic thoát SHOP sẽ được bổ sung sau."""
    logging.getLogger("dctq_auto.lifecycle").log(
        _TRACE, "CLOSE_CALLBACK screen='shop' function='close_shop' (placeholder)."
    )


def close_guild():
    """Placeholder: logic thoát GUILD sẽ được bổ sung sau."""
    logging.getLogger("dctq_auto.lifecycle").log(
        _TRACE, "CLOSE_CALLBACK screen='guild' function='close_guild' (placeholder)."
    )


def getProcessIdOfAccount(self, account) -> str | None:
    """Return the progress node ID associated with an account."""
    return self._progress_accounts.get(account.display_name)


def _get_general_config(self) -> dict:
    """Đọc snapshot cấu hình Tổng hợp, bao gồm trạng thái các checkbox trên GUI."""
    # _config được tạo từ GeneralTab.current_config(), nên các giá trị checkbox
    # đã được chuyển thành bool trước khi worker bắt đầu chạy.
    config = dict(self._config)
    from dctq_auto.tasks.common.battle.battle_config import get_battle_config
    config["battle_config"] = get_battle_config(config)

    checkbox_labels = {
        "clone_daily_check_in": "Điểm danh",
        "clone_receive_quoc_van": "Nhận lễ bao Quốc Vận",
        "clone_guild_check_in": "Báo danh quân đoàn",
        "clone_receive_lucky_bag": "Nhận túi phúc",
        "clone_guild_fortune": "Cầu vận quân đoàn",
        "clone_guild_donate_knb": "Đóng góp KNB",
        "clone_guild_donate_rations": "Đóng góp Lương Thảo",
        "clone_buy_fortune_lot": "Cửa hàng Danh Vọng - Mua quẻ lành",
        "clone_quan_su_giao_tranh": "Chiến tranh - Giao tranh",
        "clone_quan_su_tranh_ba": "Chiến tranh - Tranh Bá",
        "clone_quoc_chien": "Quốc chiến",
        "clone_reward_guild": "Nhận Thưởng - Quân Đoàn",
        "clone_war_guild_defense_reinforcement": "Đoàn chiến - Bổ sung phòng thủ",
        "clone_guild_territory_war_tactics": "Lãnh địa chiến - Mưu kế",
    }

    for key, label in checkbox_labels.items():
        enabled = bool(config.get(key, False))
        config[key] = enabled

    return config

def sort_tasks_by_priority(common_tasks, step_registry):
    sorted_tasks = []

    for task_label, task_runner, group_step_ids in common_tasks:
        sorted_step_ids = sorted(
            group_step_ids,
            key=lambda step_id: (
                step_registry.get_priority(step_id) is None,
                step_registry.get_priority(step_id)
                if step_registry.get_priority(step_id) is not None
                else float("inf"),
            ),
        )

        group_priority = next(
            (
                step_registry.get_priority(step_id)
                for step_id in sorted_step_ids
                if step_registry.get_priority(step_id) is not None
            ),
            float("inf"),
        )

        sorted_tasks.append((
            group_priority,
            (
                task_label,
                task_runner,
                sorted_step_ids,
            ),
        ))

    sorted_tasks.sort(key=lambda item: item[0])

    return [task for _, task in sorted_tasks]


_COLLECT_TRIBUTE_WINDOWS = (
    (datetime_time(12, 0), datetime_time(14, 0)),
    (datetime_time(18, 0), datetime_time(20, 0)),
    (datetime_time(21, 0), datetime_time(23, 0)),
)


def create_scheduled_steps(steps):
    """Áp dụng các điều kiện thời gian và trả về danh sách step cần chạy."""
    selected_steps = list(steps)

    # Trung thu thuế
    current_time = datetime.now().time()
    is_collect_tribute_time = any(
        start <= current_time < end
        for start, end in _COLLECT_TRIBUTE_WINDOWS
    )

    if not is_collect_tribute_time:
        return [step for step in selected_steps if step != _STEP_TRUNG_THU_THUE]

    if (
        any(step in selected_steps for step in (_STEP_QUOC_VAN, _STEP_DIEM_DANH))
        and _STEP_TRUNG_THU_THUE not in selected_steps
    ):
        selected_steps.append(_STEP_TRUNG_THU_THUE)

    return selected_steps


def create_common_tasks(steps):
    """Trả về các nhóm common task có step được chọn."""
    selected_steps = set(steps)
    common_tasks = (
        ("Chiến tranh - Nhận thưởng Đoàn Chiến", "guild_war_reward", {
            _STEP_CHIEN_TRANH_QUAN_DOAN_NHAN_THUONG,
            _STEP_CHIEN_TRANH_QUAN_DOAN_BO_SUNG_PHONG_THU,
            _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_DU_DOAN,
        }),
        ("Hoạt động", "activity", {
            _STEP_QUOC_VAN,
            _STEP_DIEM_DANH,
            _STEP_TRUNG_THU_THUE,
            _STEP_HOAT_DONG_PHUC_LOI_GIFFCODE,
        }),
        ("Hoạt động - Ngày lễ", "activity", {
            _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG,
        }),
        ("Quân đoàn", "guild", {
            _STEP_QUAN_DOAN_BAO_DANH,
            _STEP_QUAN_DOAN_TUI_PHUC,
            _STEP_QUAN_DOAN_CAU_VAN,
            _STEP_QUAN_DOAN_DONG_GOP_KNB,
            _STEP_QUAN_DOAN_DONG_GOP_LUONG_THAO,
            _STEP_QUAN_DOAN_NHAN_THUONG_BOSS,
            _STEP_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN,
        }),
        ("Cửa hàng", "shop", {
            _STEP_CUA_HANG_THAN_BI,
            _STEP_CUA_HANG_THAN_BINH,
            _STEP_CUA_HANG_DANH_VONG_MUA_QUE_LANH,
        }),
        ("Chiến tranh - Giao tranh", "raid_battle", {_STEP_QUAN_SU_GIAO_TRANH}),
        ("Chiến tranh - Tranh bá", "ranked_battle", {_STEP_QUAN_SU_TRANH_BA}),
        ("Quốc chiến", "state_war", {_STEP_CHIEN_TRANH_QUOC_CHIEN}),
        ("Tam Quốc Lệnh", "three_kingdom", {_STEP_NHAN_THUONG_TAM_QUOC_LENH}),
        ("Trưởng Thành", "maturity", {_STEP_TRUONG_THANH}),
        ("Sự kiện", "event", {
            _STEP_SU_KIEN_SA_BAN_DIEN_VO,
            _STEP_SU_KIEN_NOEL_NHIEM_VU_HANG_NGAY,
        }),
        ("Nhận Thưởng - Nhiệm vụ hằng ngày", "reward_daily_mission", {_STEP_NHAN_THUONG_NHIEM_VU_HANG_NGAY}),
    )
    return [task for task in common_tasks if task[2].intersection(selected_steps)]

def run_general_flow(self, device) -> None:
    """Điều phối toàn bộ luồng Tổng hợp: đọc config một lần rồi xử lý từng account."""
    config = _get_general_config(self)
    giftcode_file = str(config.get("general_giftcode_file", "") or "").strip()
    giftcodes = []
    if giftcode_file:
        try:
            giftcodes = [
                line.strip()
                for line in Path(giftcode_file).expanduser().read_text(
                    encoding="utf-8-sig"
                ).splitlines()
                if line.strip()
            ]
        except (OSError, UnicodeError) as exc:
            self.log_message.emit(
                f"Không đọc được file Giftcode '{giftcode_file}': {exc}"
            )
    config["giftcodes"] = giftcodes
    # Keep the GUI snapshot (including BattleConfig) available to task runners.
    self._config.update(config)
    account_file = str(config.get("general_account_file", "") or "").strip()
    if not account_file:
        self._emit_overall_progress(0, 0, "Chưa chọn file tài khoản Clone")
        return

    use_current_account = account_file == CURRENT_ACCOUNT
    if use_current_account:
        accounts = [GameAccount("", "", True, _CURRENT_ACCOUNT_DISPLAY_NAME)]
    else:
        try:
            accounts = load_accounts(account_file)
        except (OSError, UnicodeError, ValueError) as exc:
            self._emit_overall_progress(0, 0, "Không đọc được file tài khoản Clone")
            return

    enabled_accounts = [account for account in accounts if account.enabled]
    disabled_accounts = [account for account in accounts if not account.enabled]
    total = len(enabled_accounts)

    for account in disabled_accounts:
        self._emit_clone_account_status(account.display_name, "disabled")

    if not enabled_accounts:
        self._emit_overall_progress(0, 0, "Không có tài khoản được bật")
        return

    step_registry = get_clone_step_registry()
    selected_steps = create_scheduled_steps(
        step_registry.get_enabled_steps(config)
    )
    common_tasks = sort_tasks_by_priority(
        create_common_tasks(selected_steps), step_registry
    )

    if not selected_steps:
        self._emit_overall_progress(0, total, "Không có tác vụ nào được chọn")
        return

    common_task_logger = logging.getLogger("dctq_auto.clone")
    for task_label, _, group_step_ids in common_tasks:
        task_details = [f"[{task_label}]"]
        task_details.extend(
            f"  {step_id}: priority={step_registry.get_priority(step_id)}, "
            f"enabled={step_id in selected_steps}"
            for step_id in group_step_ids
        )
        common_task_logger.log_format(
            logging.INFO,
            self._serial or "unknown-device",
            "Tổng hợp",
            "Tasks",
            "\n".join(task_details),
        )

    success_count = 0
    failed_count = 0
    login_template_stopped = False
    from dctq_auto.tasks.common.login import login_account
    from dctq_auto.tasks.common.logout import logout_account

    for index, account in enumerate(enabled_accounts, start=1):
        if not self._wait_if_paused():
            self.log_message.emit("Đã dừng theo yêu cầu.")
            return

        self._emit_overall_progress(
            index - 1, total, f"Tài khoản {index}/{total}: {account.display_name}"
        )
        self._emit_clone_account_status(account.display_name, "running")
        ocr_client = AdbClient(serial=self._serial)
        if not use_current_account:
            self.log_message.emit(f"[{account.display_name}] Bắt đầu đăng nhập.")
            try:
                login_result, login_error = login_account(self, account, device, ocr_client)
            except Exception as exc:
                login_result, login_error = False, str(exc)

            if login_result is None:
                self.log_message.emit(f"[{account.display_name}] Đăng nhập bị dừng; bỏ qua tài khoản.")
                continue
            if login_result is not True:
                self.log_message.emit(
                    f"[{account.display_name}] Đăng nhập thất bại: {login_error or 'không rõ nguyên nhân'}."
                )
                self._emit_clone_account_status(account.display_name, "failed")
                self._emit_clone_account_result(account.display_name, False)
                failed_count += 1
                if login_error == "Không xác định được trạng thái trước đăng nhập":
                    alert_message = (
                        f"Tài khoản {account.display_name}: không nhận diện được "
                        "màn hình đăng nhập bằng template. Đã dừng luồng nhiều tài khoản."
                    )
                    self.log_message.emit(alert_message)
                    self.login_template_error.emit(account.display_name, alert_message)
                    login_template_stopped = True
                    break
                continue
        else:
            self.log_message.emit(f"[{account.display_name}] Bắt đầu tác vụ bằng phiên đăng nhập hiện tại.")

        # Mỗi account cần danh sách step riêng vì các task sẽ loại step đã hoàn tất.
        self._current_process_ids.clear()
        result = run_general_flow_account(
            self,
            account,
            list(selected_steps),
            device,
            index,
            total,
            common_tasks=common_tasks,
        )
        self._current_process_ids.clear()
        if result is not None:
            logout_result, logout_error = True, None
            if not use_current_account:
                try:
                    if not self._wait_if_paused():
                        self.log_message.emit(
                            f"[{account.display_name}] Đã dừng trước khi đăng xuất."
                        )
                        return
                    logout_result, logout_error = logout_account(
                        self, account, device, ocr_client
                    )
                except Exception as exc:
                    self.log_message.emit(f"[{account.display_name}] Lỗi đăng xuất: {exc}")
                    logout_result, logout_error = False, str(exc)

            if logout_result is not True:
                self.log_message.emit(
                    f"[{account.display_name}] Đăng xuất thất bại"
                    + (f": {logout_error}" if logout_error else ";")
                    + " đánh dấu tài khoản thất bại."
                )
                result = False

            self._emit_clone_account_status(
                account.display_name, "done" if result else "failed"
            )
            self._emit_clone_account_result(account.display_name, bool(result))
            if result:
                success_count += 1
            else:
                failed_count += 1

    self._emit_overall_progress(
        success_count + failed_count,
        total,
        (
            f"Đã dừng do lỗi nhận diện template | "
            f"{success_count} thành công | {failed_count} thất bại"
            if login_template_stopped
            else f"{success_count} thành công | {failed_count} thất bại"
        ),
    )


def run_general_flow_account(
    self, account, steps: list[str], device, index: int, total: int,
    common_tasks: list,
    _ocr_client=None, _tat_ca_thanh_cong: bool = True,
    _so_thu_tu: int = 1, _tong_steps: int | None = None,
    _common_tasks_done: bool = False,
    _account_started_at: float | None = None,
) -> bool | None:
    """Chạy đệ quy từng bước Tổng hợp; bước đã xử lý sẽ bị xóa khỏi steps."""
    if _account_started_at is None:
        _account_started_at = time.monotonic()

    def finish_account(result):
        elapsed_seconds = int(time.monotonic() - _account_started_at)
        hours, remainder = divmod(elapsed_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        logging.getLogger("dctq_auto.clone").log_format(
            logging.INFO,
            self._serial or "unknown-device",
            account.display_name,
            "Tổng hợp",
            f"Thời gian chạy: {hours:02d}:{minutes:02d}:{seconds:02d}",
        )
        return result

    step_registry = get_clone_step_registry()
    if _tong_steps is None:
        _tong_steps = len(steps)
        # Clone Optimize chỉ hiển thị các step được chọn; ẩn node tiến trình nội bộ.
        self._clone_progress_steps_only = True
        for step_id in steps:
            self._current_process_ids[step_id] = self.UpdateOrCreateProcessProgress(
                name=step_registry.get_label(step_id),
                status="pending",
                current=0,
                total=(
                    30 if step_id == "chien_tranh_quan_doan_bo_sung_phong_thu"
                    else 2 if step_id == _STEP_QUAN_DOAN_DONG_GOP_KNB
                    else 3 if step_id == _STEP_QUAN_DOAN_TUI_PHUC
                    else 1
                ),
                parent_id=getProcessIdOfAccount(self, account),
            )
        self._config["_clone_guild_screen_closed"] = False
        lifecycle = ScreenLifecycleManager()
        screen_definitions = (
            ("shop", {
                _STEP_CUA_HANG_THAN_BI,
                _STEP_CUA_HANG_THAN_BINH,
            }, close_shop),
            ("guild", {
                _STEP_QUAN_DOAN_BAO_DANH,
                _STEP_QUAN_DOAN_TUI_PHUC,
                _STEP_QUAN_DOAN_CAU_VAN,
                _STEP_QUAN_DOAN_DONG_GOP_KNB,
                _STEP_QUAN_DOAN_DONG_GOP_LUONG_THAO,
                _STEP_QUAN_DOAN_NHAN_THUONG_BOSS,
                _STEP_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN,
            }, close_guild),
        )
        for screen_name, screen_steps, close_callback in screen_definitions:
            selected_screen_steps = screen_steps.intersection(steps)
            if selected_screen_steps:
                lifecycle.register(
                    screen_name, selected_screen_steps, close_callback
                )
        self._screen_lifecycle_manager = lifecycle
        _ocr_client = AdbClient(serial=self._serial)

    if not steps:
        self.log_message.emit(
            f"[{account.display_name}] Kết thúc các bước Clone Optimize: "
            f"{'thành công' if _tat_ca_thanh_cong else 'có ít nhất một bước thất bại'}."
        )
        return finish_account(_tat_ca_thanh_cong)

    if not self._wait_if_paused():
        self.log_message.emit(f"[{account.display_name}] Đã dừng khi đang chạy tác vụ.")
        return finish_account(None)

    # Chạy tuần tự các nhóm task dùng chung trước khi xử lý các nhóm khác.
    if not _common_tasks_done:
        from dctq_auto.tasks.common.activity.task_activity import run as run_activity
        from dctq_auto.tasks.common.three_kingdom.task_three_kingdom import run as run_three_kingdom
        from dctq_auto.tasks.common.maturity.task_maturity import run as run_maturity
        from dctq_auto.tasks.common.events.task_event import run as run_event
        from dctq_auto.tasks.common.reward_daily_mission.task_reward_daily_mission import (
            run as run_reward_daily_mission,
        )
        from dctq_auto.tasks.common.guild.task_guild import run as run_guild
        from dctq_auto.tasks.common.shop.task_shop import run as run_shop
        from dctq_auto.tasks.common.war.guild.task_war_guild import run as run_war_guild

        def run_guild_war_reward(self, account, steps, device, ocr_client, log):
            """Nhận thưởng Đoàn Chiến bằng Template Matching."""
            remaining_steps = run_war_guild(self, account, steps, device, log)
            from dctq_auto.tasks.common.war.regional_ranked_battle_prediction.task_regional_ranked_battle_prediction import (
                run as run_regional_prediction,
            )

            return run_regional_prediction(self, account, remaining_steps, device, log)

        def run_raid_battle(self, account, steps, device, ocr_client, log):
            """Chạy Giao Tranh bằng cấu hình BattleConfig của Clone Optimize."""
            from dctq_auto.tasks.common.battle.task_battle import (
                build_clone_battle_config,
                run as run_battle,
            )

            original_config = self._config
            self._config = {
                **original_config,
                "battle_config": build_clone_battle_config(original_config),
            }
            try:
                # task_battle.run() tự cập nhật steps và trả về danh sách còn lại;
                # không còn trả về failed_tasks.
                remaining_steps = run_battle(
                    self, account, steps, device, ocr_client, log
                )
            finally:
                self._config = original_config

            return remaining_steps

        def run_ranked_battle(self, account, steps, device, ocr_client, log):
            """Chạy Tranh Bá bằng cấu hình riêng của Clone Optimize."""
            from dctq_auto.tasks.common.ranked_battle.task_ranked_battle import (
                run as run_ranked_battle_task,
            )
            from dctq_auto.tasks.common.ranked_battle.task_ranked_battle import (
                build_ranked_battle_config,
            )

            original_config = self._config
            self._config = {
                **original_config,
                "battle_config": build_ranked_battle_config(
                    original_config.get("ranked_battle_config")
                ),
            }
            try:
                remaining_steps = run_ranked_battle_task(
                    self, account, steps, device, ocr_client, log
                )
                if not getattr(self, "_ranked_battle_success", False):
                    return steps
                return remaining_steps
            finally:
                self._config = original_config

        def run_state_war(self, account, steps, device, ocr_client, log):
            """Chạy Quốc chiến bằng polling riêng trong common/war/state_war."""
            from dctq_auto.tasks.common.war.state_war.task_state_war import (
                run as run_state_war_task,
            )

            return run_state_war_task(self, account, steps, device, log)

        task_runners = {
            "guild_war_reward": run_guild_war_reward,
            "activity": run_activity,
            "guild": run_guild,
            "shop": run_shop,
            "raid_battle": run_raid_battle,
            "ranked_battle": run_ranked_battle,
            "state_war": run_state_war,
            "three_kingdom": run_three_kingdom,
            "maturity": run_maturity,
            "event": run_event,
            "reward_daily_mission": run_reward_daily_mission,
        }
        for task_label, task_runner_key, group_step_ids in common_tasks:
            task_runner = task_runners[task_runner_key]
            if not self._wait_if_paused():
                self.log_message.emit(f"[{account.display_name}] Đã dừng trước task {task_label}.")
                return finish_account(None)
            self.log_message.emit(
                f"[{account.display_name}] - bắt đầu task {task_label}."
            )
            selected_group_steps = [
                step_id for step_id in steps if step_id in group_step_ids
            ]
            steps_before = list(steps)
            lifecycle = getattr(self, "_screen_lifecycle_manager", None)
            lifecycle_screens = set()
            if lifecycle:
                for step_id in selected_group_steps:
                    lifecycle_screen = lifecycle.get_screen(step_id)
                    if lifecycle_screen:
                        lifecycle.acquire(step_id)
                        lifecycle_screens.add(lifecycle_screen)
            for step_id in selected_group_steps:
                if step_id in {
                    _STEP_DIEM_DANH,
                    _STEP_QUOC_VAN,
                    _STEP_TRUNG_THU_THUE,
                }:
                    continue
                self.UpdateProcessStatus(
                    process_id=self._current_process_ids[step_id],
                    status=ProgressStatus.RUNNING,
                )

            try:
                task_kwargs = (
                    {"screen_lifecycle": lifecycle}
                    if lifecycle_screens else {}
                )
                remaining_steps = task_runner(
                    self, account, steps, device, _ocr_client,
                    self.log_message.emit, **task_kwargs,
                )
                if remaining_steps is not None:
                    steps[:] = remaining_steps
                task_changed = steps != steps_before
                for step_id in selected_group_steps:
                    completed = step_id not in steps
                    process_id = self._current_process_ids[step_id]

                    self.UpdateProcessStatus(
                        process_id=process_id,
                        status=(
                            ProgressStatus.SUCCESS
                            if completed
                            else ProgressStatus.FAILED
                        ),
                    )
                self.log_message.emit(
                    f"[{account.display_name}] Task {task_label} "
                    f"{'đã xử lý step' if task_changed else 'không có step hoàn tất'}."
                )
            except Exception as exc:
                _tat_ca_thanh_cong = False
                for step_id in selected_group_steps:
                    self.UpdateProcessStatus(
                        process_id=self._current_process_ids[step_id],
                        status=ProgressStatus.FAILED,
                    )
                self.log_message.emit(
                    f"[{account.display_name}] Task {task_label} gặp lỗi: {exc}; tiếp tục task kế tiếp."
                )
            finally:
                if lifecycle:
                    for lifecycle_screen in lifecycle_screens:
                        lifecycle.request_close(lifecycle_screen)

        return run_general_flow_account(
            self,
            account,
            steps,
            device,
            index,
            total,
            _ocr_client=_ocr_client,
            _tat_ca_thanh_cong=_tat_ca_thanh_cong,
            _so_thu_tu=_so_thu_tu,
            _tong_steps=_tong_steps,
            _common_tasks_done=True,
            _account_started_at=_account_started_at,
            common_tasks=common_tasks,
        )

    # Các step còn lại hiện chưa có task runner riêng (ví dụ: Chiến tranh).
    # Không dùng Template Matching tổng quát ở Clone Optimize nữa.
    remaining_labels = [
        step_registry.get_label(step_id) for step_id in steps
    ]
    self.log_message.emit(
        f"[{account.display_name}] WARNING — các step chưa được triển khai task runner: "
        + ", ".join(remaining_labels)
    )
    for step_id in steps:
        self.UpdateProcessStatus(
            process_id=self._current_process_ids[step_id],
            status=ProgressStatus.FAILED,
        )
    return finish_account(False)

