"""Kiểm thử nhận diện và giải mini game Nối đường ống nước."""

from pathlib import Path

import cv2
import pytest

from dctq_auto.mini_game.algorithms.pipe_puzzle import EAST, NORTH, SOUTH, WEST, solve
from dctq_auto.utils.pipe_puzzle import (
    create_board,
    detect_cell_connections,
    detect_grid,
)

DATA_DIR = Path(__file__).parent / "data"
IMAGE_CASES = (
    ("minigame_4x4.png", 4, 4),
    ("minigame_4x5.png", 4, 5),
    ("minigame_5x5.png", 5, 5),
)


def _print_matrix(title: str, matrix: list[list[int]]) -> None:
    print(f"\n{title} ({len(matrix)}x{len(matrix[0]) if matrix else 0}):")
    for row_index, row in enumerate(matrix, 1):
        print(f"  {row_index}: {row}")


def _load_image(filename: str):
    image_path = DATA_DIR / filename
    assert image_path.is_file(), f"Thiếu ảnh test: {image_path}"
    image = cv2.imread(str(image_path))
    assert image is not None, f"Không đọc được ảnh test: {image_path}"
    return image


def _extract_board(image):
    detected = detect_grid(image)
    assert detected is not None, "detect_grid không tìm thấy lưới"
    grid_x, grid_y = detected
    cells = create_board(grid_x, grid_y)
    rows, cols = len(grid_y) - 1, len(grid_x) - 1
    assert len(cells) == rows * cols

    value_channel = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)[:, :, 2]
    for cell in cells:
        for _, direction, _ in detect_cell_connections(value_channel, cell):
            cell["connections"] |= direction

    return [
        [cells[row * cols + col]["connections"] for col in range(cols)]
        for row in range(rows)
    ], grid_x, grid_y, cells


def _rotate(mask: int, turns: int) -> int:
    for _ in range(turns % 4):
        mask = ((mask << 1) & 15) | ((mask & WEST) >> 3)
    return mask


def _assert_solution_is_connected(board: list[list[int]]) -> None:
    rows, cols = len(board), len(board[0])
    start = (rows - 1, 0)
    end = (0, cols - 1)
    directions = (
        (-1, 0, NORTH, SOUTH),
        (0, 1, EAST, WEST),
        (1, 0, SOUTH, NORTH),
        (0, -1, WEST, EAST),
    )

    for row in range(rows):
        for col in range(cols):
            mask = board[row][col]
            for dr, dc, direction, opposite in directions:
                connected = bool(mask & direction)
                nr, nc = row + dr, col + dc
                if not (0 <= nr < rows and 0 <= nc < cols):
                    allowed = (
                        (row, col) == start and direction == WEST
                    ) or (
                        (row, col) == end and direction == EAST
                    )
                    assert connected == allowed, (
                        f"Đầu ống biên sai tại ô ({row + 1};{col + 1}), "
                        f"direction={direction}, mask={mask}"
                    )
                else:
                    assert connected == bool(board[nr][nc] & opposite), (
                        f"Kết nối không khớp giữa ({row + 1};{col + 1}) "
                        f"và ({nr + 1};{nc + 1})"
                    )

    visited = {start}
    pending = [start]
    while pending:
        row, col = pending.pop()
        mask = board[row][col]
        for dr, dc, direction, opposite in directions:
            nr, nc = row + dr, col + dc
            if (
                mask & direction
                and 0 <= nr < rows
                and 0 <= nc < cols
                and board[nr][nc] & opposite
                and (nr, nc) not in visited
            ):
                visited.add((nr, nc))
                pending.append((nr, nc))

    assert len(visited) == rows * cols, (
        f"Mạng ống chỉ liên thông {len(visited)}/{rows * cols} ô"
    )


@pytest.mark.parametrize("filename, expected_rows, expected_cols", IMAGE_CASES)
def test_detect_grid(filename, expected_rows, expected_cols):
    image = _load_image(filename)
    detected = detect_grid(image)

    if detected is None:
        _print_matrix(f"{filename} - ma trận detect_grid", [])
    else:
        grid_x, grid_y = detected
        empty_board = [[0] * (len(grid_x) - 1) for _ in range(len(grid_y) - 1)]
        _print_matrix(f"{filename} - ma trận detect_grid", empty_board)
        print(f"{filename}: grid_x={grid_x}")
        print(f"{filename}: grid_y={grid_y}")

    assert detected is not None, f"Không nhận diện được grid trong {filename}"
    grid_x, grid_y = detected
    assert len(grid_y) - 1 == expected_rows
    assert len(grid_x) - 1 == expected_cols


@pytest.mark.parametrize("filename, expected_rows, expected_cols", IMAGE_CASES)
def test_create_board(filename, expected_rows, expected_cols):
    image = _load_image(filename)
    detected = detect_grid(image)
    assert detected is not None, f"Không nhận diện được grid trong {filename}"
    grid_x, grid_y = detected

    cells = create_board(grid_x, grid_y)
    rows, cols = len(grid_y) - 1, len(grid_x) - 1
    matrix = [
        [cells[row * cols + col]["connections"] for col in range(cols)]
        for row in range(rows)
    ]
    _print_matrix(f"{filename} - ma trận create_board", matrix)

    assert rows == expected_rows
    assert cols == expected_cols
    assert len(cells) == expected_rows * expected_cols

    for cell in cells:
        row, col = cell["row"], cell["col"]
        assert cell["top"] == grid_y[row]
        assert cell["bottom"] == grid_y[row + 1]
        assert cell["left"] == grid_x[col]
        assert cell["right"] == grid_x[col + 1]
        assert cell["center"] == (
            round((cell["left"] + cell["right"]) / 2),
            round((cell["top"] + cell["bottom"]) / 2),
        )


@pytest.mark.parametrize("filename, expected_rows, expected_cols", IMAGE_CASES)
def test_solve(filename, expected_rows, expected_cols):
    image = _load_image(filename)
    board, grid_x, grid_y, cells = _extract_board(image)
    _print_matrix(f"{filename} - ma trận kết nối đầu vào solve", board)

    assert len(board) == expected_rows
    assert all(len(row) == expected_cols for row in board)

    solution = solve(board, max_rotations=30)
    assert solution is not None, f"Không tìm được nghiệm cho {filename}"
    assert len(solution) == expected_rows * expected_cols

    solved = [row[:] for row in board]
    for row, col, turns in solution:
        solved[row][col] = _rotate(solved[row][col], turns)

    _print_matrix(f"{filename} - ma trận sau khi áp dụng nghiệm solve", solved)
    print(
        f"{filename}: total_rotations="
        f"{sum(abs(turns) for _, _, turns in solution)}"
    )
    _assert_solution_is_connected(solved)


def test_create_board_returns_empty_for_invalid_grid():
    cells = create_board([10], [20, 30])
    print("\nGrid không hợp lệ: []")
    assert cells == []
