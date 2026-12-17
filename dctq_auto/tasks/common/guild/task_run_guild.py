"""Chạy Poller và Runner cho các step thuộc Quân đoàn."""

import logging

from dctq_auto.config.constants import (
    _STEP_QUAN_DOAN_BAO_DANH,
    _STEP_QUAN_DOAN_CAU_VAN,
    _STEP_QUAN_DOAN_DONG_GOP_KNB,
    _STEP_QUAN_DOAN_DONG_GOP_LUONG_THAO,
    _STEP_QUAN_DOAN_TUI_PHUC,
    _STEP_QUAN_DOAN_NHAN_THUONG_BOSS,
)
from dctq_auto.tasks.common.guild.polling import (
    DailyCheckInPoller,
    LuckyBagPoller,
    RationsPoller,
    KnbPoller,
    BlessingPoller,
    BossRewardPoller,
    create_pollers,
)
from dctq_auto.tasks.common.guild.running import (
    DailyCheckInRunner,
    LuckyBagRunner,
    RationsRunner,
    KnbRunner,
    BlessingRunner,
    BossRewardRunner,
)


_RUNNER_BY_STEP = {
    _STEP_QUAN_DOAN_BAO_DANH: (DailyCheckInPoller, DailyCheckInRunner),
    _STEP_QUAN_DOAN_TUI_PHUC: (LuckyBagPoller, LuckyBagRunner),
    _STEP_QUAN_DOAN_DONG_GOP_LUONG_THAO: (RationsPoller, RationsRunner),
    _STEP_QUAN_DOAN_DONG_GOP_KNB: (KnbPoller, KnbRunner),
    _STEP_QUAN_DOAN_CAU_VAN: (BlessingPoller, BlessingRunner),
    _STEP_QUAN_DOAN_NHAN_THUONG_BOSS: (BossRewardPoller, BossRewardRunner),
}


def run(worker, account, steps, device, ocr_client, log, screenshot=None) -> list[str]:
    """Chạy runner cho từng step Quân đoàn được chọn.

    Các step chỉ bị xóa khỏi ``steps`` sau khi runner tương ứng thành công.
    """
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
    process_ids = getattr(worker, "_current_process_ids", None) or {}
    serial = (
        getattr(device, "_serial", None)
        or getattr(worker, "_serial", None)
        or "unknown-device"
    )
    poller_logger = logging.getLogger("dctq_auto.guild")
    pollers = create_pollers(context)

    for step in selected_steps:
        poller_type, runner_type = _RUNNER_BY_STEP[step]
        poller = next(
            (candidate for candidate in pollers if isinstance(candidate, poller_type)),
            None,
        )
        label = poller_type.category_key
        if poller is None:
            poller_logger.log_format(
                logging.ERROR,
                serial,
                account.display_name,
                label,
                "Kết thúc: failed - không tạo được poller",
            )
            log(
                f"[{account.display_name}] Không tạo được poller cho step "
                f"{step}; giữ nguyên step."
            )
            continue

        poller_context = {
            "worker": worker,
            "account": account,
            "device": device,
            "log": log,
            "label": label,
            "process_id": process_ids.get(step),
            "log_poller_lifecycle": True,
        }
        poller.start(poller_context)
        succeeded = False
        try:
            succeeded = runner_type(poller).run(context)
        except Exception as exc:
            poller_logger.log_format(
                logging.ERROR,
                serial,
                account.display_name,
                label,
                f"Kết thúc: failed - {exc}",
            )
            log(f"[{account.display_name}] [Quân đoàn] [Lỗi: {exc}]")
            poller.finish(poller_context, "failed", str(exc))
            continue
        else:
            poller_logger.log_format(
                logging.INFO if succeeded else logging.ERROR,
                serial,
                account.display_name,
                label,
                f"Kết thúc: {'success' if succeeded else 'failed'}",
            )

        if succeeded and step in steps:
            steps.remove(step)

        poller.finish(
            poller_context,
            "success" if succeeded else "failed",
            "" if succeeded else "Tác vụ Quân đoàn không hoàn tất",
        )

    return steps
