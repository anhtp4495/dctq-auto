"""Điều phối các bước thuộc màn hình [Hoạt động]."""

import logging

from dctq_auto.config.constants import (
    _STEP_DIEM_DANH,
    _STEP_HOAT_DONG_PHUC_LOI_GIFFCODE,
    _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG,
    _STEP_NGAY_LE_NOI_DUONG_ONG_NUOC,
    _STEP_QUOC_VAN,
    _STEP_TRUNG_THU_THUE,
)
from dctq_auto.config.step_registry import get_clone_step_registry
from dctq_auto.tasks.common import close_knowned_dialog
from dctq_auto.tasks.common.battle.battle_utils import screen_bgr
from dctq_auto.tasks.common.activity.event.polling import create_poller
from dctq_auto.tasks.common.activity.event.polling.lights_out_poller import (
    LightsOutPoller,
)
from dctq_auto.tasks.common.activity.event.polling.pipe_puzzle_poller import (
    PipePuzzlePoller,
)
from dctq_auto.tasks.common.activity.event.running.lights_out_runner import (
    LightsOutRunner,
)
from dctq_auto.tasks.common.activity.event.running.pipe_puzzle_runner import (
    PipePuzzleRunner,
)
from dctq_auto.tasks.common.activity.perk.polling import create_pollers
from dctq_auto.tasks.common.activity.perk.polling.collect_tribute_poller import (
    CollectTributePoller,
)
from dctq_auto.tasks.common.activity.perk.polling.daily_check_in_poller import (
    DailyCheckInPoller,
)
from dctq_auto.tasks.common.activity.perk.polling.giftcode_poller import (
    GiftcodePoller,
)
from dctq_auto.tasks.common.activity.perk.polling.national_fortune_gift_poller import (
    NationalFortuneGiftPoller,
)
from dctq_auto.tasks.common.activity.perk.running import (
    CollectTributeRunner,
    DailyCheckInRunner,
    GiftcodeRunner,
    NationalFortuneGiftRunner,
)


def _create_event_pollers(step, context):
    poller = create_poller(step, context)
    return [poller] if poller is not None else []


_RUNNER_BY_STEP = {
    _STEP_DIEM_DANH: (DailyCheckInPoller, DailyCheckInRunner, create_pollers),
    _STEP_QUOC_VAN: (NationalFortuneGiftPoller, NationalFortuneGiftRunner, create_pollers),
    _STEP_TRUNG_THU_THUE: (CollectTributePoller, CollectTributeRunner, create_pollers),
    _STEP_HOAT_DONG_PHUC_LOI_GIFFCODE: (GiftcodePoller, GiftcodeRunner, create_pollers),
    _STEP_NGAY_LE_TRANH_DOAT_LUONG_LANG: (LightsOutPoller, LightsOutRunner, _create_event_pollers),
    _STEP_NGAY_LE_NOI_DUONG_ONG_NUOC: (PipePuzzlePoller, PipePuzzleRunner, _create_event_pollers),
}


def run(worker, account, steps, device, ocr_client, log, screenshot=None):
    """Mở Hoạt động, chạy các bước được chọn, rồi đóng màn hình.

    Các bước thành công được loại khỏi danh sách steps tại chỗ. Bước thất bại
    và các bước chưa chạy được giữ lại để luồng Clone có thể thử lại.
    """
    selected_steps = [step for step in _RUNNER_BY_STEP if step in steps]
    if not selected_steps:
        return steps

    try:
        context = {
            "worker": worker,
            "account": account,
            "steps": steps,
            "device": device,
            "ocr_client": ocr_client,
            "log": log,
            "screenshot": screenshot,
            "giftcodes": list(getattr(worker, "_config", {}).get("giftcodes", [])),
        }
        process_ids = getattr(worker, "_current_process_ids", None) or {}
        serial = (
            getattr(device, "_serial", None)
            or getattr(worker, "_serial", None)
            or "unknown-device"
        )
        poller_logger = logging.getLogger("dctq_auto.activity")

        for step in selected_steps:
            label = get_clone_step_registry().get_label(step)
            step_context = {
                **context,
                "label": label,
                "step_id": step,
                "process_id": process_ids.get(step),
            }
            poller_type, runner_type, poller_factory = _RUNNER_BY_STEP[step]
            pollers = poller_factory(step, step_context)
            poller = next(
                (
                    candidate for candidate in pollers
                    if isinstance(candidate, poller_type)
                ),
                None,
            )
            if poller is None:
                log(
                    f"[{account.display_name}] Không tạo được poller cho step {step}; "
                    "giữ nguyên step."
                )
                poller_logger.log_format(
                    logging.ERROR, serial, account.display_name, label,
                    "Kết thúc: failed - không tạo được poller",
                )
                continue

            succeeded = False
            try:
                poller.start(step_context)
                succeeded = runner_type(poller).run(step_context)
            except Exception as exc:
                poller_logger.log_format(
                    logging.ERROR, serial, account.display_name, label,
                    f"Kết thúc: failed - {exc}",
                )
            else:
                poller_logger.log_format(
                    logging.INFO if succeeded else logging.ERROR,
                    serial, account.display_name, label,
                    f"Kết thúc: {'success' if succeeded else 'failed'}",
                )

            if succeeded and step in steps:
                steps.remove(step)
    finally:
        try:
            closed = close_knowned_dialog.close_knowned_dialog(
                worker,
                account,
                device,
                ocr_client,
                log,
                screen_bgr(device),
            )
            if not closed:
                log(f"[{account.display_name}] Cảnh báo: chưa xác nhận đóng được màn hình [Hoạt động].")
        except Exception as exc:
            log(f"[{account.display_name}] Lỗi khi đóng màn hình [Hoạt động]: {exc}")

    return steps
