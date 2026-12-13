"""Chạy nhận diện các ô dự đoán và điều phối luồng thoát."""

from dctq_auto.config.constants import (
    _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_DU_DOAN,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_HOI_THANH,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_LOI_VAO,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT_TRO_UY,
)
from dctq_auto.tasks.common.battle.battle_utils import click_match
from .polling import RegionalRankedBattlePredictionPoller


_EXIT_TEMPLATE_LABELS = {
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT_TRO_UY: "Thoát Trợ Uy",
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT: "Thoát",
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_HOI_THANH: "Hồi thành",
}


def run(worker, account, device, log) -> bool:
    """Ghi nhận tọa độ dự đoán, click nút thoát và xác nhận về Trưởng Thành."""
    poller = RegionalRankedBattlePredictionPoller()
    context = {
        "worker": worker,
        "account": account,
        "device": device,
        "log": log,
        "process_id": getattr(worker, "_current_process_ids", {}).get(
            _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_DU_DOAN
        ),
    }
    last_prediction_positions = None
    prediction_seen = False

    while True:
        observation = poller.poll(context)
        if observation is None:
            return False

        entry_match = observation["entry_match"]
        if entry_match is not None:
            x, y = click_match(device, entry_match)
            log(
                f"[{account.display_name}] Đã click Lối vào dự đoán tại ({x}, {y})."
            )
            continue

        if observation["started"]:
            positions = tuple(
                (
                    round((item.left + item.right) / 2),
                    round((item.top + item.bottom) / 2),
                )
                for item in observation["prediction_matches"]
            )
            if positions:
                prediction_seen = True

            if positions and positions != last_prediction_positions:
                log(
                    f"[{account.display_name}] Nhận diện "
                    f"{len(positions)} ô dự đoán:"
                )
                for index, (x, y) in enumerate(positions, start=1):
                    log(
                        f"[{account.display_name}] "
                        f"Dự đoán {index} ({x}; {y})"
                    )
                last_prediction_positions = positions

        exit_matches = observation["exit_matches"]
        if prediction_seen and exit_matches:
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
            continue

        if observation["main_detected"]:
            log(
                f"[{account.display_name}] Đã về màn hình Trưởng Thành; "
                "không còn Thoát Trợ Uy, Thoát hoặc Hồi thành. "
                "Kết thúc Tranh Bá Khu Vực - Dự đoán."
            )
            poller.finish(context, "success", "Đã thoát về Trưởng Thành")
            return True
