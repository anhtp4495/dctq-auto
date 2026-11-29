"""Điều phối quy trình nhận thưởng nhiệm vụ hằng ngày."""

from dctq_auto.config.constants import _STEP_NHAN_THUONG_NHIEM_VU_HANG_NGAY
from dctq_auto.tasks.common.reward_daily_mission.task_run_friend import (
    run as run_friend,
)
from dctq_auto.tasks.common.reward_daily_mission.task_run_reward_daily_mission import (
    run as run_reward_daily_mission,
)


def pre_reward_daily_mission(steps, log) -> bool:
    """Chỉ tiếp tục khi danh sách steps có yêu cầu nhận thưởng nhiệm vụ hằng ngày."""
    if _STEP_NHAN_THUONG_NHIEM_VU_HANG_NGAY not in steps:
        log("Nhiệm vụ hằng ngày: không có step nhận thưởng trong danh sách; bỏ qua.")
        return False

    log("Nhiệm vụ hằng ngày: tìm thấy step nhận thưởng; bắt đầu thực hiện.")
    return True


def post_reward_daily_mission(steps) -> list[str]:
    """Loại step sau khi quy trình nhận thưởng hoàn tất."""
    if _STEP_NHAN_THUONG_NHIEM_VU_HANG_NGAY in steps:
        steps.remove(_STEP_NHAN_THUONG_NHIEM_VU_HANG_NGAY)
    return steps


def run(worker, account, steps, device, ocr_client, log) -> list[str]:
    """Điều phối poller nhận thưởng và cập nhật steps."""
    try:
        if not pre_reward_daily_mission(steps, log):
            return steps

        log(f"[{account.display_name}] Bắt đầu quy trình nhận thưởng nhiệm vụ hằng ngày.")
        process_id = getattr(worker, "_current_process_ids", {}).get(
            _STEP_NHAN_THUONG_NHIEM_VU_HANG_NGAY
        )
        completed = run_friend(worker, account, device, log, process_id=process_id)
        if not completed:
            log(
                f"[{account.display_name}] Tặng tim bạn bè chưa hoàn tất; "
                "giữ nguyên step."
            )
        completed = run_reward_daily_mission(worker, account, device, log, process_id=process_id)
        if not completed:
            log(
                f"[{account.display_name}] Nhận thưởng nhiệm vụ hằng ngày chưa hoàn tất; "
                "giữ nguyên step."
            )
            return steps

        return post_reward_daily_mission(steps)
    except Exception as exc:
        log(
            f"[{account.display_name}] Quy trình nhận thưởng nhiệm vụ hằng ngày "
            f"phát sinh lỗi: {exc}"
        )
        return steps
