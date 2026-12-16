"""Các hàm dùng chung cho thao tác Giao Tranh."""

import cv2
import numpy as np

from dctq_auto.vision.template_matching import TemplateMatch, match_template
from dctq_auto.vision.template_report import report_template_match
from dctq_auto.vision.template_store import LoadedTemplate


def screen_bgr(device) -> np.ndarray:
    """Chụp màn hình, lưu kích thước vào device và chuyển ảnh sang BGR."""
    screen = cv2.cvtColor(np.asarray(device.screenshot()), cv2.COLOR_RGB2BGR)
    height, width = screen.shape[:2]
    device.screen_size = (width, height)
    return screen


def match(screen, template, *, account, log):
    """Tìm template và ghi nhận kết quả matching."""
    if template is None:
        return None
    try:
        result = match_template(
            screen,
            template.image,
            threshold=template.threshold,
            method=template.method,
            search_rect=template.search_rect,
            grayscale=template.grayscale,
        )
    except (ValueError, cv2.error) as exc:
        log(f"[{account.display_name}] Lỗi matching template {template.id}: {exc}")
        return None
    if result is not None:
        report_template_match(
            log, context=f"[{account.display_name}]", template=template, match=result
        )
    return result


def match_all(screen, template, *, account, log, max_matches=8):
    """Tìm nhiều vị trí không chồng lấn của cùng một template."""
    if template is None:
        return []

    try:
        source = screen
        needle = template.image
        if template.grayscale:
            if source.ndim == 3:
                source = cv2.cvtColor(source, cv2.COLOR_BGR2GRAY)
            if needle.ndim == 3:
                needle = cv2.cvtColor(needle, cv2.COLOR_BGR2GRAY)

        image_height, image_width = source.shape[:2]
        template_height, template_width = needle.shape[:2]
        if template.search_rect is None:
            top, left, right, bottom = 0, 0, image_width, image_height
        else:
            top, left, right, bottom = map(int, template.search_rect)

        region = source[top:bottom, left:right]
        if (
            template_width > region.shape[1]
            or template_height > region.shape[0]
        ):
            return []

        response = cv2.matchTemplate(region, needle, template.method)
        matches = []
        for _ in range(max_matches):
            min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(response)
            if template.method in (cv2.TM_SQDIFF, cv2.TM_SQDIFF_NORMED):
                match_x, match_y = min_loc
                score = (
                    max(0.0, min(1.0, 1.0 - float(min_val)))
                    if template.method == cv2.TM_SQDIFF_NORMED
                    else float(min_val)
                )
                accepted = (
                    score >= template.threshold
                    if template.method == cv2.TM_SQDIFF_NORMED
                    else True
                )
            else:
                match_x, match_y = max_loc
                score = float(max_val)
                accepted = score >= template.threshold

            if not accepted:
                break

            match_top = top + int(match_y)
            match_left = left + int(match_x)
            matches.append(
                TemplateMatch(
                    top=match_top,
                    left=match_left,
                    right=match_left + int(template_width),
                    bottom=match_top + int(template_height),
                    score=score,
                )
            )

            # Loại vùng vừa khớp để lần tìm tiếp theo không trả lại cùng một ô.
            x1 = max(0, int(match_x) - template_width // 2)
            y1 = max(0, int(match_y) - template_height // 2)
            x2 = min(response.shape[1], int(match_x) + template_width)
            y2 = min(response.shape[0], int(match_y) + template_height)
            if template.method in (cv2.TM_SQDIFF, cv2.TM_SQDIFF_NORMED):
                response[y1:y2, x1:x2] = 1.0
            else:
                response[y1:y2, x1:x2] = -1.0

        matches.sort(key=lambda item: (item.top, item.left))
        for result in matches:
            report_template_match(
                log, context=f"[{account.display_name}]",
                template=template, match=result
            )
        return matches
    except (ValueError, cv2.error) as exc:
        log(
            f"[{account.display_name}] Lỗi matching nhiều vị trí "
            f"template {template.id}: {exc}"
        )
        return []


def find_first_matching_template(
    device,
    templates,
    template_names,
    *,
    account,
    log,
) -> tuple[LoadedTemplate, TemplateMatch] | None:
    """Trả cặp (template, TemplateMatch) đầu tiên khớp theo thứ tự truyền vào."""
    screen = screen_bgr(device)

    for template_name in template_names:
        template = templates.get(template_name)
        if template is None:
            log(
                f"[{account.display_name}] Không tải được template "
                f"{template_name}; bỏ qua."
            )
            continue

        found = match(screen, template, account=account, log=log)
        if found is not None:
            return template, found

    return None


def click_match(device, match_result) -> tuple[int, int]:
    """Click vào trung điểm vùng template khớp."""
    x = round((match_result.left + match_result.right) / 2)
    y = round((match_result.top + match_result.bottom) / 2)
    device.shell(f"input tap {x} {y}")
    return x, y


def tap(
    device,
    point: tuple[int, int],
    *,
    account,
    log,
) -> None:
    """Click vào tọa độ bằng ADB và ghi log lệnh."""
    x, y = point
    command = f"input tap {x} {y}"
    log(f"[{account.display_name}] ADB: {command}")
    device.shell(command)


def swipe(
    device,
    start: tuple[int, int],
    end: tuple[int, int],
    *,
    account,
    log,
    duration_ms: int = 500,
) -> None:
    """Kéo từ tọa độ bắt đầu đến tọa độ kết thúc bằng ADB và ghi log lệnh."""
    x1, y1 = start
    x2, y2 = end
    command = f"input swipe {x1} {y1} {x2} {y2} {duration_ms}"
    log(f"[{account.display_name}] ADB: {command}")
    device.shell(command)
