"""Chạy vòng polling cho Tranh Bá Khu Vực - Dự đoán."""

from dctq_auto.config.constants import (
    _STEP_CHIEN_TRANH_TRANH_BA_KHU_VUC_DU_DOAN,
)
from .polling import RegionalRankedBattlePredictionPoller


def run(worker, account, device, log) -> bool:
    """Gọi poller một nhịp; bổ sung xử lý khi đã có template."""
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
    observation = poller.poll(context)
    if observation is None:
        return False

    return False
