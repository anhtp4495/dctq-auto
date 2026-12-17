"""Điều phối Poller và Runner thuộc màn hình [Quân đoàn]."""

from dctq_auto.config.constants import (
    _STEP_QUAN_DOAN_BAO_DANH,
    _STEP_QUAN_DOAN_CAU_VAN,
    _STEP_QUAN_DOAN_DONG_GOP_KNB,
    _STEP_QUAN_DOAN_DONG_GOP_LUONG_THAO,
    _STEP_QUAN_DOAN_TUI_PHUC,
    _STEP_QUAN_DOAN_NHAN_THUONG_BOSS,
)
from dctq_auto.tasks.common.guild import task_close_guild, task_open_guild
from dctq_auto.tasks.common.guild.polling import (
    DailyCheckInPoller,
    LuckyBagPoller,
    RationsPoller,
    KnbPoller,
    BlessingPoller,
    BossRewardPoller,
)
from dctq_auto.tasks.common.guild.running import (
    DailyCheckInRunner,
    LuckyBagRunner,
    RationsRunner,
    KnbRunner,
    BlessingRunner,
    BossRewardRunner,
)
from dctq_auto.tasks.common.guild.running.runner_utils import _build_poller_context


_GUILD_STEP_IDS = {
    _STEP_QUAN_DOAN_BAO_DANH,
    _STEP_QUAN_DOAN_TUI_PHUC,
    _STEP_QUAN_DOAN_CAU_VAN,
    _STEP_QUAN_DOAN_DONG_GOP_LUONG_THAO,
    _STEP_QUAN_DOAN_DONG_GOP_KNB,
    _STEP_QUAN_DOAN_NHAN_THUONG_BOSS,
}

_RUNNER_BY_STEP = {
    _STEP_QUAN_DOAN_BAO_DANH: (DailyCheckInPoller, DailyCheckInRunner),
    _STEP_QUAN_DOAN_TUI_PHUC: (LuckyBagPoller, LuckyBagRunner),
    _STEP_QUAN_DOAN_DONG_GOP_LUONG_THAO: (RationsPoller, RationsRunner),
    _STEP_QUAN_DOAN_DONG_GOP_KNB: (KnbPoller, KnbRunner),
    _STEP_QUAN_DOAN_CAU_VAN: (BlessingPoller, BlessingRunner),
    _STEP_QUAN_DOAN_NHAN_THUONG_BOSS: (BossRewardPoller, BossRewardRunner),
}


def run(worker, account, steps, device, ocr_client, log, screenshot=None) -> list[str]:
    """Mở Quân đoàn rồi chạy Poller/Runner theo từng step được chọn."""
    selected_steps = [step for step in _RUNNER_BY_STEP if step in steps]
    if not selected_steps:
        return steps

    context = {
        "worker": worker,
        "account": account,
        "steps": steps,
        "device": device,
        "ocr_client": ocr_client,
        "log": log,
        "screenshot": screenshot,
    }

    try:
        if not task_open_guild.run(
            worker, account, device, ocr_client, log, screenshot=screenshot
        ):
            log(
                f"[{account.display_name}] Không mở được màn hình [Quân đoàn]; "
                "giữ nguyên các bước."
            )
            return steps

        for step in selected_steps:
            poller_type, runner_type = _RUNNER_BY_STEP[step]
            poller = poller_type()
            poller_context = _build_poller_context(poller, context)
            poller_context["log_poller_lifecycle"] = True
            poller.start(poller_context)
            succeeded = False
            try:
                succeeded = runner_type(poller).run(context)
            except Exception as exc:
                log(f"[{account.display_name}] [Quân đoàn] [Lỗi: {exc}]")
                poller.finish(poller_context, "failed", str(exc))
                continue

            if succeeded and step in steps:
                steps.remove(step)

            poller.finish(
                poller_context,
                "success" if succeeded else "failed",
                "" if succeeded else "Tác vụ Quân đoàn không hoàn tất",
            )
        return steps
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
