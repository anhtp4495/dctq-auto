"""Tiện ích tính vùng và các ngày cần điểm danh."""

from dataclasses import replace

from dctq_auto.config.constants import _TEMPLATE_DA_DIEM_DANH, _TEMPLATE_DIEM_DANH_BU
from dctq_auto.tasks.common.battle.battle_utils import match_all
from dctq_auto.vision.template_store import get_templates


_ROW_BOUNDS = (
    (405, 537),
    (554, 689),
    (704, 841),
    (853, 992),
)
_ROW_LENGTHS = (9, 9, 9, 3)


def build_day_regions(screen_width: int, screen_height: int):
    """Tạo vùng tìm kiếm 30 ô theo lưới 9 + 9 + 9 + 3."""
    scale_x = screen_width / 1920
    scale_y = screen_height / 1080
    day_regions = []
    day = 1
    for row_index, (top, bottom) in enumerate(_ROW_BOUNDS):
        for column in range(_ROW_LENGTHS[row_index]):
            left = round((480 + column * 150) * scale_x)
            right = round((620 + column * 150) * scale_x)
            region = (
                round(top * scale_y),
                left,
                right,
                round(bottom * scale_y),
            )
            day_regions.append((day, region))
            day += 1
    return day_regions


def build_target_days(screen, day_regions, account, log):
    """Quét ngày đã điểm danh và tạo danh sách các ngày cần xử lý."""
    templates = get_templates((
        _TEMPLATE_DA_DIEM_DANH,
        _TEMPLATE_DIEM_DANH_BU,
    ))
    already_template = templates.get(_TEMPLATE_DA_DIEM_DANH)
    catchup_template = templates.get(_TEMPLATE_DIEM_DANH_BU)
    if already_template is None or catchup_template is None:
        raise ValueError("Thiếu template trạng thái Điểm danh")

    top = min(region[0] for _day, region in day_regions)
    left = min(region[1] for _day, region in day_regions)
    right = max(region[2] for _day, region in day_regions)
    bottom = max(region[3] for _day, region in day_regions)
    grid_rect = (top, left, right, bottom)
    already_matches = match_all(
        screen,
        replace(already_template, search_rect=grid_rect),
        account=account,
        log=log,
        max_matches=len(day_regions),
    )
    catchup_matches = match_all(
        screen,
        replace(catchup_template, search_rect=grid_rect),
        account=account,
        log=log,
        max_matches=len(day_regions),
    )

    def matched_days(matches):
        found_days = set()
        for found in matches:
            center_x = (found.left + found.right) // 2
            center_y = (found.top + found.bottom) // 2
            for day, (cell_top, cell_left, cell_right, cell_bottom) in day_regions:
                if cell_left <= center_x <= cell_right and cell_top <= center_y <= cell_bottom:
                    found_days.add(day)
                    break
        return found_days

    already_days = matched_days(already_matches)
    matched_days(catchup_matches)
    target_day = max(already_days, default=0) + 1
    available_catchup_days = [
        day for day, _region in day_regions
        if day < target_day and day not in already_days
    ][:3]
    selected_days = (
        [*available_catchup_days, target_day]
        if available_catchup_days
        else list(range(target_day, target_day + 4))
    )
    region_by_day = dict(day_regions)
    pending_days = [
        day for day in selected_days
        if day in region_by_day and day not in already_days
    ]
    target_days = [
        {"day": day, "search_rect": region_by_day[day], "attempts": 0}
        for day in pending_days
    ]
    log(f"[{account.display_name}] Các ngày cần xử lý: {pending_days}.")
    return target_days
