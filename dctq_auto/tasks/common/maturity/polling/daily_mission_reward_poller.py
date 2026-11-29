"""Poller cho tác vụ nhận thưởng Nhiệm vụ hằng ngày."""

from dctq_auto.tasks.common.battle.battle_utils import match, screen_bgr
from dctq_auto.tasks.common.maturity.polling.base_poller import BaseMaturityPoller
from dctq_auto.vision.template_store import get_templates


_TEMPLATE_MAIN_NHIEM_VU_HANG_NGAY = "main/nhiem_vu_hang_ngay"
_TEMPLATE_NHAN_THUONG_MOC_30 = "nhiem_vu_hang_ngay/nhan_thuong_moc_30"
_TEMPLATE_NHAN_THUONG = "nhiem_vu_hang_ngay/nhan_thuong"
_TEMPLATE_THOAT = "nhiem_vu_hang_ngay/thoat"


class DailyMissionRewardPoller(BaseMaturityPoller):
    """Chỉ nhận diện lối vào, các nút nhận thưởng và trạng thái quay về."""

    category_key = "nhan_thuong_nhiem_vu_hang_ngay"
    progress_steps = ()

    templates = (
        _TEMPLATE_MAIN_NHIEM_VU_HANG_NGAY,
        _TEMPLATE_NHAN_THUONG_MOC_30,
        _TEMPLATE_NHAN_THUONG,
        _TEMPLATE_THOAT,
    )

    def __init__(self):
        super().__init__()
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

        if self.stage == "wait_milestone":
            return {
                "screen": screen,
                "milestone": self._match(
                    screen, _TEMPLATE_NHAN_THUONG_MOC_30, context
                ),
            }

        if self.stage == "collect_rewards":
            reward = self._match(screen, _TEMPLATE_NHAN_THUONG, context)
            if reward is not None:
                return {"screen": screen, "reward": reward}
            milestone = self._match(
                screen, _TEMPLATE_NHAN_THUONG_MOC_30, context
            )
            return {"screen": screen, "milestone": milestone}

        if self.stage == "wait_exit":
            return {
                "screen": screen,
                "exit": self._match(screen, _TEMPLATE_THOAT, context),
            }

        if self.stage == "wait_main":
            return {
                "screen": screen,
                "main_entry": self._match(
                    screen, _TEMPLATE_MAIN_NHIEM_VU_HANG_NGAY, context
                ),
            }

        return {"screen": screen}
