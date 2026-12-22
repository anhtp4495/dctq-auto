"""Poller cho sáu tác vụ con thuộc Quân đoàn."""

from dctq_auto.config.constants import (
    _STEP_QUAN_DOAN_BAO_DANH,
    _STEP_QUAN_DOAN_TUI_PHUC,
    _STEP_QUAN_DOAN_DONG_GOP_LUONG_THAO,
    _STEP_QUAN_DOAN_DONG_GOP_KNB,
    _STEP_QUAN_DOAN_CAU_VAN,
    _STEP_QUAN_DOAN_NHAN_THUONG_BOSS,
    _STEP_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN,
)
from .blessing_poller import BlessingPoller
from .boss_reward_poller import BossRewardPoller
from .daily_check_in_poller import DailyCheckInPoller
from .knb_poller import KnbPoller
from .lucky_bag_poller import LuckyBagPoller
from .territory_war_tactics_poller import TerritoryWarTacticsPoller
from .rations_poller import RationsPoller
from .hero_legend_poller import HeroLegendPoller

__all__ = [
    "BlessingPoller",
    "BossRewardPoller",
    "DailyCheckInPoller",
    "KnbPoller",
    "LuckyBagPoller",
    "HeroLegendPoller",
    "RationsPoller",
    "TerritoryWarTacticsPoller",
    "create_pollers",
]


_POLLERS_BY_STEP = {
    _STEP_QUAN_DOAN_BAO_DANH: DailyCheckInPoller,
    _STEP_QUAN_DOAN_TUI_PHUC: LuckyBagPoller,
    _STEP_QUAN_DOAN_DONG_GOP_LUONG_THAO: RationsPoller,
    _STEP_QUAN_DOAN_DONG_GOP_KNB: KnbPoller,
    _STEP_QUAN_DOAN_CAU_VAN: BlessingPoller,
    _STEP_QUAN_DOAN_NHAN_THUONG_BOSS: BossRewardPoller,
    _STEP_QUAN_DOAN_ANH_HUNG_LIET_TRUYEN: HeroLegendPoller,
}


def create_pollers(context):
    """Tạo poller cho các step Quân đoàn được chọn."""
    return [
        poller_type()
        for step_id, poller_type in _POLLERS_BY_STEP.items()
        if step_id in context["steps"]
    ]
