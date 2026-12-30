"""Điều phối mở màn hình, chạy tác vụ và đóng màn hình [Quân đoàn]."""

from dctq_auto.config.constants import (
    _STEP_QUAN_DOAN_BAO_DANH,
    _STEP_QUAN_DOAN_CAU_VAN,
    _STEP_QUAN_DOAN_DONG_GOP_KNB,
    _STEP_QUAN_DOAN_DONG_GOP_LUONG_THAO,
    _STEP_QUAN_DOAN_TUI_PHUC,
    _STEP_QUAN_DOAN_NHAN_THUONG_BOSS,
    _STEP_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN,
)
from dctq_auto.tasks.common.guild import task_close_guild, task_open_guild
from dctq_auto.tasks.common.guild.task_run_guild import run as run_guild


_GUILD_STEPS = (
    _STEP_QUAN_DOAN_BAO_DANH,
    _STEP_QUAN_DOAN_TUI_PHUC,
    _STEP_QUAN_DOAN_DONG_GOP_LUONG_THAO,
    _STEP_QUAN_DOAN_DONG_GOP_KNB,
    _STEP_QUAN_DOAN_CAU_VAN,
    _STEP_QUAN_DOAN_NHAN_THUONG_BOSS,
    _STEP_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN,
)


def run(
    worker, account, steps, device, ocr_client, log, screenshot=None,
    screen_lifecycle=None, screen_lifecycle_screen=None,
) -> list[str]:
    """Mở Quân đoàn, chạy các step được chọn rồi thoát màn hình."""
    if not any(step in steps for step in _GUILD_STEPS):
        return steps

    if not task_open_guild.run(
        worker, account, device, ocr_client, log, screenshot=screenshot
    ):
        log(
            f"[{account.display_name}] Không mở được màn hình [Quân đoàn]; "
            "giữ nguyên các bước."
        )
        return steps

    try:
        return run_guild(
            worker, account, steps, device, ocr_client, log, screenshot=screenshot,
            screen_lifecycle=screen_lifecycle,
            screen_lifecycle_screen=screen_lifecycle_screen,
        )
    finally:
        try:
            closed = task_close_guild.run(worker, account, device, ocr_client, log)
            if not closed:
                log(
                    f"[{account.display_name}] Cảnh báo: chưa xác nhận thoát được "
                    "màn hình [Quân đoàn]."
                )
        except Exception as exc:
            log(
                f"[{account.display_name}] Lỗi khi thoát màn hình [Quân đoàn]: {exc}"
            )
