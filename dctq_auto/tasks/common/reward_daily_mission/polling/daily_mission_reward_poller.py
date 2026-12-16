"""Poller cho tác vụ nhận thưởng Nhiệm vụ hằng ngày."""

from dctq_auto.config.constants import (
    _TEMPLATE_MAIN_NHIEM_VU_HANG_NGAY,
    _TEMPLATE_NHIEM_VU_HANG_NGAY_NHAN_THUONG_LOI_VAO,
    _TEMPLATE_NHIEM_VU_HANG_NGAY_NHAN_THUONG_NHAN_THUONG,
    _TEMPLATE_NHIEM_VU_HANG_NGAY_NHAN_THUONG_THOAT,
    _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_THOAT,
    _TEMPLATE_NHIEM_VU_HANG_NGAY_NHAN_THUONG_MOC_120,
    _TEMPLATE_NHIEM_VU_HANG_NGAY_NHAN_THUONG_MOC_90,
    _TEMPLATE_NHIEM_VU_HANG_NGAY_NHAN_THUONG_MOC_70,
    _TEMPLATE_NHIEM_VU_HANG_NGAY_NHAN_THUONG_MOC_50,
    _TEMPLATE_NHIEM_VU_HANG_NGAY_NHAN_THUONG_MOC_30,
)
from dctq_auto.tasks.common.battle.battle_utils import match, screen_bgr
from dctq_auto.tasks.common.reward_daily_mission.polling.base_poller import (
    BaseDailyMissionPoller,
)
from dctq_auto.vision.template_matching import TemplateMatch
from dctq_auto.vision.template_store import get_templates


_TEMPLATE_MOC_REWARDS = (
    _TEMPLATE_NHIEM_VU_HANG_NGAY_NHAN_THUONG_MOC_120,
    _TEMPLATE_NHIEM_VU_HANG_NGAY_NHAN_THUONG_MOC_90,
    _TEMPLATE_NHIEM_VU_HANG_NGAY_NHAN_THUONG_MOC_70,
    _TEMPLATE_NHIEM_VU_HANG_NGAY_NHAN_THUONG_MOC_50,
    _TEMPLATE_NHIEM_VU_HANG_NGAY_NHAN_THUONG_MOC_30,
)


class DailyMissionRewardPoller(BaseDailyMissionPoller):
    """Chỉ nhận diện lối vào, nút nhận thưởng và trạng thái quay về."""

    category_key = "nhan_thuong_nhiem_vu_hang_ngay"
    progress_steps = ()

    templates = (
        _TEMPLATE_MAIN_NHIEM_VU_HANG_NGAY,
        _TEMPLATE_NHIEM_VU_HANG_NGAY_NHAN_THUONG_LOI_VAO,
        _TEMPLATE_NHIEM_VU_HANG_NGAY_NHAN_THUONG_NHAN_THUONG,
        _TEMPLATE_NHIEM_VU_HANG_NGAY_NHAN_THUONG_THOAT,
        _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_THOAT,
        *_TEMPLATE_MOC_REWARDS,
    )

    def __init__(self):
        super().__init__()
        self.poll_interval = 0.3
        self.stage = "entry"
        self.loaded_templates = get_templates(self.templates)
        missing = [
            name for name in self.templates
            if self.loaded_templates.get(name) is None
        ]
        if missing:
            raise ValueError(f"Thiếu template: {', '.join(missing)}")

    def _match(self, screen, template_name, context):
        return match(
            screen,
            self.loaded_templates[template_name],
            account=context["account"],
            log=context["log"],
        )

    def check(self, context) -> dict | None:
        account = context["account"]
        context["log"](f"[{account.display_name}] [Nhiệm vụ hằng ngày] stage={self.stage} Check ")
        try:
            screen = screen_bgr(context["device"])
        except Exception as exc:
            context["log"](
                f"[{account.display_name}] [Nhiệm vụ hằng ngày] "
                f"Không chụp được màn hình: {exc}"
            )
            return None

        if self.stage == "entry":
            return {
                "screen": screen,
                "main_entry": self._match(
                    screen, _TEMPLATE_MAIN_NHIEM_VU_HANG_NGAY, context
                ),
            }

        if self.stage == "wait_entry":
            return {
                "screen": screen,
                "entry": self._match(screen, _TEMPLATE_NHIEM_VU_HANG_NGAY_NHAN_THUONG_LOI_VAO, context),
                "main_entry": self._match(
                    screen, _TEMPLATE_MAIN_NHIEM_VU_HANG_NGAY, context
                ),
            }

        if self.stage in ("collect_rewards", "recheck_rewards"):
            reward = self._match(screen, _TEMPLATE_NHIEM_VU_HANG_NGAY_NHAN_THUONG_NHAN_THUONG, context)
            if reward is not None:
                return {"screen": screen, "reward": reward}
            if self.stage == "collect_rewards":
                template = self.loaded_templates[_TEMPLATE_NHIEM_VU_HANG_NGAY_NHAN_THUONG_NHAN_THUONG]
                top, left, right, bottom = template.search_rect
                return {
                    "screen": screen,
                    "swipe": (
                        (round((left + right) / 2), bottom - 1),
                        (round((left + right) / 2), top),
                    ),
                }

            milestones = []
            for template_name in _TEMPLATE_MOC_REWARDS:
                template = self.loaded_templates[template_name]
                top, left, right, bottom = template.rect
                milestones.append(
                    (
                        template_name.rsplit("/", 1)[-1],
                        TemplateMatch(top, left, right, bottom, 1.0),
                    )
                )
            return {"screen": screen, "milestones": milestones}

        if self.stage == "wait_exit":
            return {
                "screen": screen,
                "exit": self._match(screen, _TEMPLATE_NHIEM_VU_HANG_NGAY_NHAN_THUONG_THOAT, context),
            }

        if self.stage == "wait_main":
            return {
                "screen": screen,
                "main_entry": self._match(screen, _TEMPLATE_MAIN_NHIEM_VU_HANG_NGAY, context),
                "exit_other": self._match(screen, _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_THOAT, context),
            }

        return {"screen": screen}
