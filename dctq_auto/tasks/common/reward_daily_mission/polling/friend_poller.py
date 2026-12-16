"""Poller for the friend workflow in daily missions."""

from dctq_auto.config.constants import (
    _TEMPLATE_MAIN_TRUONG_THANH,
    _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_XA_GIAO,
    _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_LOI_VAO,
    _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_MIEN_PHI,
    _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_THOAT,
)
from dctq_auto.tasks.common.battle.battle_utils import match, screen_bgr
from dctq_auto.tasks.common.reward_daily_mission.polling.base_poller import (
    BaseDailyMissionPoller,
)
from dctq_auto.vision.template_store import get_templates




class FriendPoller(BaseDailyMissionPoller):
    """Detect social, friend entry, free heart gift and exit states only."""

    category_key = "friend"
    progress_steps = (
        ("xa_giao", "Xã giao"),
        ("loi_vao", "Lối vào Bạn bè"),
        ("mien_phi", "Tặng tim"),
        ("thoat", "Thoát Bạn bè"),
    )

    templates = (
        _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_XA_GIAO,
        _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_LOI_VAO,
        _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_MIEN_PHI,
        _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_THOAT,
        _TEMPLATE_MAIN_TRUONG_THANH,
    )

    def __init__(self):
        super().__init__()
        self.poll_interval = 0.3
        self.xa_giao_clicked = False
        self.entry_clicked = False
        self.waiting_for_exit_button = False
        self.waiting_for_exit_closed = False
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
                f"[{account.display_name}] [Nhiệm vụ hằng ngày] [Bạn bè] "
                f"Không chụp được màn hình: {exc}"
            )
            return None

        if self.waiting_for_exit_button:
            return {
                "screen": screen,
                "friend": {
                    "thoat": self._match(
                        screen, _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_THOAT, context
                    )
                },
            }

        if self.waiting_for_exit_closed:
            thoat = self._match(screen, _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_THOAT, context)
            if thoat is not None:
                return {"screen": screen, "friend": {"thoat": thoat}}
            return {"screen": screen, "exit_closed": True}

        if self.waiting_for_main:
            return {
                "screen": screen,
                "main_screen": self._match(
                    screen, _TEMPLATE_MAIN_TRUONG_THANH, context
                ),
            }

        if self.entry_clicked:
            return {
                "screen": screen,
                "friend": {
                    "mien_phi": self._match(
                        screen, _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_MIEN_PHI, context
                    )
                },
            }

        loi_vao = self._match(screen, _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_LOI_VAO, context)
        if loi_vao is not None:
            return {"screen": screen, "friend": {"loi_vao": loi_vao}}

        xa_giao = self._match(screen, _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_XA_GIAO, context)
        if xa_giao is not None:
            return {"screen": screen, "friend": {"xa_giao": xa_giao}}

        return {"screen": screen, "friend": {}}
