"""Poller nhận diện các template theo state của tác vụ Bạn bè."""

from dctq_auto.config.constants import (
    _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_XA_GIAO,
    _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_LOI_VAO,
    _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_MIEN_PHI,
    _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_THOAT,
)
from dctq_auto.tasks.common.battle.battle_utils import (
    find_first_matching_template,
    match,
    screen_bgr,
)
from dctq_auto.tasks.common.reward_daily_mission.polling.base_poller import (
    BaseDailyMissionPoller,
)
from dctq_auto.vision.template_store import get_templates


class FriendPoller(BaseDailyMissionPoller):
    """Nhận diện trạng thái Xã giao, tặng tim và thoát màn hình Bạn bè."""

    category_key = "friend"
    progress_steps = (
        ("xa_giao", "Xã giao"),
        ("loi_vao", "Lối vào Bạn bè"),
        ("mien_phi", "Tặng tim"),
        ("thoat", "Thoát Bạn bè"),
    )

    templates = (
        _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_LOI_VAO,
        _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_XA_GIAO,
        _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_MIEN_PHI,
        _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_THOAT,
    )

    _ENTRY_TEMPLATE_NAMES = (
        _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_LOI_VAO,
        _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_XA_GIAO,
        _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_MIEN_PHI,
        _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_THOAT,
    )
    _GIFT_TEMPLATE_NAMES = (
        _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_MIEN_PHI,
        _TEMPLATE_NHIEM_VU_HANG_NGAY_FRIEND_THOAT,
    )

    def __init__(self):
        super().__init__()
        self.poll_interval = 0.7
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
        state = context["state"]
        if state == "entry" or state == "mien_phi":
            template_names = (
                self._ENTRY_TEMPLATE_NAMES
                if state == "entry"
                else self._GIFT_TEMPLATE_NAMES
            )
            try:
                found = find_first_matching_template(
                    context["device"],
                    self.loaded_templates,
                    template_names,
                    account=account,
                    log=context["log"],
                )
            except Exception as exc:
                context["log"](
                    f"[{account.display_name}] [Nhiệm vụ hằng ngày] [Bạn bè] "
                    f"Không chụp được màn hình: {exc}"
                )
                return None

            if found is None:
                return {"template_name": None, "match": None}

            template, match_result = found
            template_name = next(
                name
                for name in template_names
                if self.loaded_templates[name] is template
            )
            return {"template_name": template_name, "match": match_result}

        try:
            screen = screen_bgr(context["device"])
        except Exception as exc:
            context["log"](
                f"[{account.display_name}] [Nhiệm vụ hằng ngày] [Bạn bè] "
                f"Không chụp được màn hình: {exc}"
            )
            return None

        if state == "exiting":
            return {"screen": screen}

        raise ValueError(f"State Bạn bè không hợp lệ: {state}")
