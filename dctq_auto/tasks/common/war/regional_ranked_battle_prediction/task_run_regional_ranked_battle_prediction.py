"""Chạy vòng polling để thoát Tranh Bá Khu Vực - Dự đoán."""

from dctq_auto.tasks.common.battle.battle_utils import click_match
from dctq_auto.config.constants import (
    _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_DU_DOAN,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_HOI_THANH,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT,
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT_TRO_UY,
)
from .polling import RegionalRankedBattlePredictionPoller


_EXIT_TEMPLATE_LABELS = {
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT_TRO_UY: "Thoát Trợ Uy",
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_THOAT: "Thoát",
    _TEMPLATE_TRANH_BA_THE_GIOI_DU_DOAN_HOI_THANH: "Hồi thành",
}


def run(worker, account, device, log) -> bool:
    """Click lần lượt các nút thoát cho đến khi xác nhận về màn hình Trưởng Thành."""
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

    while True:
        observation = poller.poll(context)
        if observation is None:
            return False

        exit_matches = observation["exit_matches"]
        if exit_matches:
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
