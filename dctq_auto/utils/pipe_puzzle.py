"""Tiện ích nhận diện lưới của mini game Nối đường ống nước."""

import cv2
import numpy as np

from dctq_auto.mini_game.algorithms.pipe_puzzle import EAST, NORTH, SOUTH, WEST


_GRID_GRADIENT_THRESHOLD = 6.0
_GRID_PEAK_GAP_RATIO = 0.013


def _find_gradient_peaks(profile: np.ndarray, offset: int, min_gap: int) -> list[int]:
    """Gom các cột/hàng có gradient cao và lấy vị trí đỉnh của từng biên ô."""
    indices = np.where(profile > _GRID_GRADIENT_THRESHOLD)[0]
    if len(indices) == 0:
        return []

    groups: list[list[int]] = [[int(indices[0])]]
    for idx in indices[1:]:
        if int(idx) - groups[-1][-1] <= min_gap:
            groups[-1].append(int(idx))
        else:
            groups.append([int(idx)])

    return [
        int(round(group[int(np.argmax(profile[group]))])) + offset
        for group in groups
    ]


def _is_uniform_grid(lines: list[int]) -> bool:
    """Xác nhận các đường biên cách đều nhau trong sai số ±20%."""
    if len(lines) < 3:
        return False
    diffs = np.diff(lines)
    median_diff = float(np.median(diffs))
    if median_diff <= 0:
        return False
    return bool(np.all(np.abs(diffs - median_diff) <= median_diff * 0.2))


def detect_grid(screen: np.ndarray) -> tuple[list[int], list[int]] | None:
    """Tự nhận diện biên lưới (rows x cols) trực tiếp từ ảnh bàn cờ."""
    height, width = screen.shape[:2]
    gray = cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY).astype(np.float32)
    min_gap = max(12, round(min(width, height) * _GRID_PEAK_GAP_RATIO))

    x1, x2 = int(width * 0.18), int(width * 0.82)
    y1_v, y2_v = int(height * 0.16), int(height * 0.84)
    sub_v = gray[y1_v:y2_v, x1:x2]
    v_profile = np.median(np.abs(sub_v[:, 2:] - sub_v[:, :-2]), axis=0)
    grid_x = _find_gradient_peaks(v_profile, x1 + 1, min_gap)
    if len(grid_x) < 3:
        return None

    y1_h, y2_h = int(height * 0.08), int(height * 0.92)
    sub_h = gray[y1_h:y2_h, grid_x[0]:grid_x[-1]]
    h_profile = np.median(np.abs(sub_h[2:, :] - sub_h[:-2, :]), axis=1)
    grid_y = _find_gradient_peaks(h_profile, y1_h + 1, min_gap)
    if len(grid_y) < 3:
        return None

    sub_v_refined = gray[grid_y[0]:grid_y[-1], x1:x2]
    v_profile_refined = np.median(
        np.abs(sub_v_refined[:, 2:] - sub_v_refined[:, :-2]), axis=0
    )
    grid_x = _find_gradient_peaks(v_profile_refined, x1 + 1, min_gap)

    if not _is_uniform_grid(grid_x) or not _is_uniform_grid(grid_y):
        return None
    return grid_x, grid_y
