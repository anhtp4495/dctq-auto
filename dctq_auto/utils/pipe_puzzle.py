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


_BACKGROUND_DARK_DELTA = 40.0
_EDGE_INSET_RATIO = 0.065
_EDGE_BAND_RATIO = 0.022
_EDGE_CORNER_PAD_RATIO = 0.25
_MIN_PIPE_WIDTH_RATIO = 0.08


def create_board(grid_x: list[int], grid_y: list[int]) -> list[dict]:
    """Tạo danh sách ô theo thứ tự hàng/cột từ các đường biên lưới."""
    rows = len(grid_y) - 1
    cols = len(grid_x) - 1
    if rows <= 0 or cols <= 0:
        return []

    cells = []
    for row in range(rows):
        for col in range(cols):
            left, right = grid_x[col], grid_x[col + 1]
            top, bottom = grid_y[row], grid_y[row + 1]
            cells.append({
                "row": row,
                "col": col,
                "top": top,
                "left": left,
                "right": right,
                "bottom": bottom,
                "center": (
                    round((left + right) / 2),
                    round((top + bottom) / 2),
                ),
                "connections": 0,
            })
    return cells


def detect_cell_connections(value_channel: np.ndarray, cell: dict) -> list[tuple[str, int, int]]:
    """Nhận diện các cổng nối N/E/S/W bằng dải hẹp sát mép trong từng ô."""
    top, left = cell["top"], cell["left"]
    right, bottom = cell["right"], cell["bottom"]
    cell_h, cell_w = bottom - top, right - left
    if cell_h <= 0 or cell_w <= 0:
        return []

    bg_value = float(np.median(value_channel[top:bottom, left:right]))
    dark_mask = value_channel[top:bottom, left:right] < (
        bg_value - _BACKGROUND_DARK_DELTA
    )

    inset_x = max(4, round(cell_w * _EDGE_INSET_RATIO))
    inset_y = max(4, round(cell_h * _EDGE_INSET_RATIO))
    band_x = max(2, round(cell_w * _EDGE_BAND_RATIO))
    band_y = max(2, round(cell_h * _EDGE_BAND_RATIO))
    pad_x = int(cell_w * _EDGE_CORNER_PAD_RATIO)
    pad_y = int(cell_h * _EDGE_CORNER_PAD_RATIO)
    min_pipe_x = max(8, round(cell_w * _MIN_PIPE_WIDTH_RATIO))
    min_pipe_y = max(8, round(cell_h * _MIN_PIPE_WIDTH_RATIO))

    strips = (
        ("NORTH", NORTH, int(dark_mask[inset_y:inset_y + band_y, pad_x:cell_w - pad_x].any(axis=0).sum()), min_pipe_x),
        ("EAST", EAST, int(dark_mask[pad_y:cell_h - pad_y, cell_w - inset_x - band_x:cell_w - inset_x].any(axis=1).sum()), min_pipe_y),
        ("SOUTH", SOUTH, int(dark_mask[cell_h - inset_y - band_y:cell_h - inset_y, pad_x:cell_w - pad_x].any(axis=0).sum()), min_pipe_x),
        ("WEST", WEST, int(dark_mask[pad_y:cell_h - pad_y, inset_x:inset_x + band_x].any(axis=1).sum()), min_pipe_y),
    )
    return [
        (name, direction, span)
        for name, direction, span, minimum in strips
        if span >= minimum
    ]


_CONNECTION_SYMBOLS = {
    0: " ",
    1: "↑",
    2: "→",
    3: "└",
    4: "↓",
    5: "│",
    6: "┌",
    7: "├",
    8: "←",
    9: "┘",
    10: "─",
    11: "┴",
    12: "┐",
    13: "┤",
    14: "┬",
    15: "┼",
}


def decode_connection_symbols(board: list[list[int]]) -> str:
    """Chuyển ma trận bit kết nối N/E/S/W thành ma trận ký hiệu dễ quan sát."""
    return "\n".join(
        f"  {row_index + 1}: "
        + "  ".join(_CONNECTION_SYMBOLS[value] for value in row)
        for row_index, row in enumerate(board)
    )
