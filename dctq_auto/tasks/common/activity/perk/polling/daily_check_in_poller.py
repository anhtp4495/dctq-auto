"""Poller nhận diện lối vào và trạng thái 30 ô Điểm danh."""

from dataclasses import replace

import cv2

from dctq_auto.config.constants import (
    _STEP_DIEM_DANH,
    _TEMPLATE_DA_DIEM_DANH,
    _TEMPLATE_CHUA_CHON_DIEM_DANH,
    _TEMPLATE_CHUA_CHON_PHUC_LOI,
    _TEMPLATE_DANG_CHON_DIEM_DANH,
    _TEMPLATE_DANG_CHON_PHUC_LOI,
    _TEMPLATE_DIEM_DANH_BU,
    _TEMPLATE_MAIN_HOAT_DONG,
    _TEMPLATE_XAC_NHAN_DIEM_DANH_BU,
)
from dctq_auto.config.step_registry import get_clone_step_registry
from dctq_auto.tasks.common.battle.battle_utils import (
    match,
    screen_bgr,
)
from dctq_auto.tasks.common.poller import BasePoller
from dctq_auto.vision.template_store import get_templates


class DailyCheckInPoller(BasePoller):
    """Nhận diện lối vào Điểm danh và trạng thái các ô điểm danh."""

    name = get_clone_step_registry().get_label(_STEP_DIEM_DANH)
    ENTRY_TEMPLATE_NAMES = (
        _TEMPLATE_DANG_CHON_DIEM_DANH,
        _TEMPLATE_CHUA_CHON_DIEM_DANH,
        _TEMPLATE_DANG_CHON_PHUC_LOI,
        _TEMPLATE_CHUA_CHON_PHUC_LOI,
        _TEMPLATE_MAIN_HOAT_DONG,
    )
    def __init__(self):
        super().__init__()
        self._state_templates = get_templates((
            *self.ENTRY_TEMPLATE_NAMES,
            _TEMPLATE_DA_DIEM_DANH,
            _TEMPLATE_DIEM_DANH_BU,
            _TEMPLATE_XAC_NHAN_DIEM_DANH_BU,
        ))

    def check(self, context) -> dict | None:
        """Trả observation theo state do runner chọn; không thao tác thiết bị."""
        account = context["account"]
        log = context["log"]
        state = context["state"]
        if state == "exiting":
            return None
        try:
            screen = screen_bgr(context["device"])
        except Exception as exc:
            log(f"[{account.display_name}] Không chụp được màn hình Điểm danh: {exc}")
            return None

        if state == "entry":
            entry_matches = {}
            for template_name in self.ENTRY_TEMPLATE_NAMES:
                template = self._state_templates.get(template_name)
                if template is None:
                    continue
                found = match(screen, template, account=account, log=log)
                if found is not None:
                    entry_matches[template_name] = found
            return {"entry_matches": entry_matches}

        if state == "build_target_days":
            daily_check_in_template = self._state_templates.get(
                _TEMPLATE_DANG_CHON_DIEM_DANH
            )
            return {
                "screen": screen,
                "daily_check_in_match": match(
                    screen,
                    daily_check_in_template,
                    account=account,
                    log=log,
                ),
            }

        if state == "check_in":
            already_template = self._state_templates.get(_TEMPLATE_DA_DIEM_DANH)
            catchup_template = self._state_templates.get(_TEMPLATE_DIEM_DANH_BU)
            confirmation_template = self._state_templates.get(
                _TEMPLATE_XAC_NHAN_DIEM_DANH_BU
            )
            if (
                already_template is None
                or catchup_template is None
                or confirmation_template is None
            ):
                log(f"[{account.display_name}] Thiếu template điểm danh.")
                return None

            confirmation_match = match(
                screen, confirmation_template, account=account, log=log
            )
            if confirmation_match is not None:
                return {"confirmation_match": confirmation_match}

            target_days = context.get("target_days")
            if target_days is None:
                raise ValueError("Runner chưa tạo target_days cho state check_in")
            if not target_days:
                return {"completed": True}

            target = target_days[0]
            try:
                already_match = self._match_day(
                    screen,
                    already_template,
                    target["search_rect"],
                    account,
                    log,
                )
            except (ValueError, cv2.error) as exc:
                log(
                    f"[{account.display_name}] Lỗi kiểm tra ngày "
                    f"{target['day']} đã điểm danh: {exc}"
                )
                return None
            return {
                "day": target["day"],
                "search_rect": target["search_rect"],
                "already_match": already_match,
            }

        raise ValueError(f"State Điểm danh không hợp lệ: {state}")

    @staticmethod
    def _match_day(screen_bgr, template, search_rect, account, log):
        region_template = replace(template, search_rect=search_rect)
        return match(
            screen_bgr, region_template, account=account, log=log
        )
