"""Tiện ích nhận diện lưới của mini game Nối đường ống nước."""

import cv2
import numpy as np

from dctq_auto.mini_game.algorithms.pipe_puzzle import EAST, NORTH, SOUTH, WEST


_GRID_LINE_THRESHOLD = 0.35
_GRID_PEAK_GAP_RATIO = 0.012
_GRID_UNIFORM_TOLERANCE = 0.06
_GRID_MIN_CELL_SIZE = 40
_FULL_SCREEN_ASPECT_RATIO = 1.55


def _find_gradient_peaks(
    profile: np.ndarray,
    offset: int,
    min_gap: int,
) -> list[tuple[int, float]]:
    """Gom các cột/hàng có điểm biên cao và trả về (tọa độ đỉnh, điểm)."""
    indices = np.where(profile > _GRID_LINE_THRESHOLD)[0]
    if len(indices) == 0:
        return []

    groups: list[list[int]] = [[int(indices[0])]]
    for idx in indices[1:]:
        if int(idx) - groups[-1][-1] <= min_gap:
            groups[-1].append(int(idx))
        else:
            groups.append([int(idx)])

    return [
        (
            int(group[int(np.argmax(profile[group]))]) + offset,
            float(profile[group].max()),
        )
        for group in groups
    ]


def _pick_uniform_lines(
    peaks: list[tuple[int, float]],
    tol_ratio: float = _GRID_UNIFORM_TOLERANCE,
    min_count: int = 3,
) -> list[int]:
    """Chọn chuỗi đường biên cách đều dài nhất (điểm cao hơn khi bằng độ dài)."""
    if len(peaks) < min_count:
        return []

    coords = [p[0] for p in peaks]
    scores = [p[1] for p in peaks]
    total = len(coords)
    best_seq: list[int] = []
    best_score = -1.0

    for i in range(total):
        for j in range(i + 1, total):
            step = coords[j] - coords[i]
            if step < _GRID_MIN_CELL_SIZE:
                continue

            seq = [i, j]
            current = coords[j]
            while True:
                target = current + step
                best_k = None
                best_dist = step * tol_ratio
                for k in range(seq[-1] + 1, total):
                    dist = abs(coords[k] - target)
                    if dist <= best_dist:
                        best_dist = dist
                        best_k = k
                if best_k is None:
                    break
                seq.append(best_k)
                current = coords[best_k]
                step = (coords[seq[-1]] - coords[seq[0]]) / (len(seq) - 1)

            if len(seq) >= min_count:
                seq_score = sum(scores[k] for k in seq)
                if (
                    len(seq) > len(best_seq)
                    or (len(seq) == len(best_seq) and seq_score > best_score)
                ):
                    best_seq = seq
                    best_score = seq_score

    return [coords[k] for k in best_seq]


def _line_profile(
    gray_sub: np.ndarray,
    red_sub: np.ndarray,
    axis: int,
) -> np.ndarray:
    """Kết hợp gradient xám và mật độ viền nâu-đỏ của từng ô bàn cờ."""
    if axis == 0:
        grad = np.median(np.abs(gray_sub[:, 2:] - gray_sub[:, :-2]), axis=0)
        red_fraction = red_sub[:, 1:-1].mean(axis=0)
    else:
        grad = np.median(np.abs(gray_sub[2:, :] - gray_sub[:-2, :]), axis=1)
        red_fraction = red_sub[1:-1, :].mean(axis=1)
    return grad / 20.0 + red_fraction * 2.0


def detect_grid(screen: np.ndarray) -> tuple[list[int], list[int]] | None:
    """Tự nhận diện biên lưới (rows x cols) từ ảnh crop search_rect hoặc full screen."""
    height, width = screen.shape[:2]
    if height < _GRID_MIN_CELL_SIZE or width < _GRID_MIN_CELL_SIZE:
        return None

    gray = cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY).astype(np.float32)
    b, g, r = (
        screen[:, :, 0].astype(np.float32),
        screen[:, :, 1].astype(np.float32),
        screen[:, :, 2].astype(np.float32),
    )
    red_mask = (((r - g) > 28) & ((r - b) > 50) & (g < 145)).astype(np.float32)

    is_full_screen = (width / max(height, 1)) >= _FULL_SCREEN_ASPECT_RATIO
    x1, x2 = (int(width * 0.18), int(width * 0.82)) if is_full_screen else (0, width)
    y1, y2 = (int(height * 0.068), int(height * 0.932)) if is_full_screen else (0, height)
    min_gap = max(8, round(min(width, height) * _GRID_PEAK_GAP_RATIO))

    v_profile = _line_profile(gray[y1:y2, x1:x2], red_mask[y1:y2, x1:x2], axis=0)
    grid_x = _pick_uniform_lines(_find_gradient_peaks(v_profile, x1 + 1, min_gap))
    if len(grid_x) < 3:
        return None

    h_profile = _line_profile(
        gray[y1:y2, grid_x[0]:grid_x[-1]],
        red_mask[y1:y2, grid_x[0]:grid_x[-1]],
        axis=1,
    )
    grid_y = _pick_uniform_lines(_find_gradient_peaks(h_profile, y1 + 1, min_gap))
    if len(grid_y) < 3:
        return None

    v_profile_refined = _line_profile(
        gray[grid_y[0]:grid_y[-1], x1:x2],
        red_mask[grid_y[0]:grid_y[-1], x1:x2],
        axis=0,
    )
    grid_x = _pick_uniform_lines(
        _find_gradient_peaks(v_profile_refined, x1 + 1, min_gap)
    )
    if len(grid_x) < 3:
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


def decode_connection_symbols(board: list[list[int]]) -> list[list[str]]:
    """Chuyển ma trận bit kết nối N/E/S/W thành ma trận ký hiệu."""
    return [
        [_CONNECTION_SYMBOLS[value] for value in row]
        for row in board
    ]
