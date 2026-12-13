"""Chạy nhận diện các ô dự đoán và điều phối state machine thoát."""

import time

from dctq_auto.config.constants import (
    _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_DU_DOAN,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_HOI_THANH,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT_TRO_UY,
)
from dctq_auto.tasks.common.battle.battle_utils import click_match
from .polling import RegionalRankedBattlePredictionPoller


_ENTRY_MISSING_LIMIT = 3
_PREDICTION_TIMEOUT = 120

_EXIT_TEMPLATE_LABELS = {
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT_TRO_UY: "Thoát Trợ Uy",
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT: "Thoát",
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_HOI_THANH: "Hồi thành",
}


def _prediction_positions(matches):
    return tuple(
        (
            round((item.left + item.right) / 2),
            round((item.top + item.bottom) / 2),
        )
        for item in matches
    )


def _log_prediction_positions(account, log, positions):
    log(
        f"[{account.display_name}] Nhận diện {len(positions)} ô dự đoán:"
    )
    for index, (x, y) in enumerate(positions, start=1):
        log(f"[{account.display_name}] Dự đoán {index} ({x}; {y})")


def run(worker, account, device, log) -> bool:
    """Điều phối ba nhãn entry, prediction_seen và exiting."""
    poller = RegionalRankedBattlePredictionPoller()
    context = {
        "worker": worker,
        "account": account,
        "device": device,
        "log": log,
        "process_id": getattr(worker, "_current_process_ids", {}).get(
            _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_DU_DOAN
        ),
        "state": "entry",
    }

    state = "entry"
    missing_entry_scans = 0
    prediction_started_at = None
    last_prediction_positions = None

    while True:
        if state != context["state"]:
            context["state"] = state
        observation = poller.poll(context)
        if observation is None:
            return False

        if state == "entry":
            # Ưu tiên phát hiện đã vào màn dự đoán trước khi xử lý lối vào.
            if (
                observation["prediction_matches"]
                or observation["exit_trigger_match"] is not None
            ):
                state = "prediction_seen"
                prediction_started_at = time.monotonic()
                log(
                    f"[{account.display_name}] Chuyển nhãn entry -> "
                    "prediction_seen."
                )
                continue

            entry_match = observation["entry_match"]
            if entry_match is not None:
                missing_entry_scans = 0
                x, y = click_match(device, entry_match)
                log(
                    f"[{account.display_name}] Đã click Lối vào dự đoán "
                    f"tại ({x}, {y})."
                )
                continue

            missing_entry_scans += 1
            log(
                f"[{account.display_name}] Không thấy loi_vao "
                f"({missing_entry_scans}/{_ENTRY_MISSING_LIMIT})."
            )
            if missing_entry_scans >= _ENTRY_MISSING_LIMIT:
                state = "exiting"
                log(
                    f"[{account.display_name}] Entry không thấy loi_vao "
                    f"{_ENTRY_MISSING_LIMIT} lần; chuyển sang exiting."
                )
            continue

        if state == "prediction_seen":
            if time.monotonic() - prediction_started_at >= _PREDICTION_TIMEOUT:
                state = "exiting"
                log(
                    f"[{account.display_name}] prediction_seen quá timeout "
                    f"{_PREDICTION_TIMEOUT}s; chuyển sang exiting."
                )
                continue

            positions = _prediction_positions(
                observation["prediction_matches"]
            )
            if positions and positions != last_prediction_positions:
                _log_prediction_positions(account, log, positions)
                last_prediction_positions = positions
            continue

        # Nhãn exiting chỉ nhận diện _EXIT_TEMPLATE_LABELS.
        exit_matches = observation["exit_matches"]
        if not exit_matches:
            log(
                f"[{account.display_name}] Không còn template thoát; "
                "kết thúc Tranh Bá Khu Vực - Dự đoán."
            )
            poller.finish(context, "success", "Đã xử lý xong trạng thái thoát")
            return True

        for template_name in (
            _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT_TRO_UY,
            _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT,
            _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_HOI_THANH,
        ):
            matched = exit_matches.get(template_name)
            if matched is None:
                continue
            x, y = click_match(device, matched)
            log(
                f"[{account.display_name}] Đã click "
                f"{_EXIT_TEMPLATE_LABELS[template_name]} tại ({x}, {y})."
            )
            break
