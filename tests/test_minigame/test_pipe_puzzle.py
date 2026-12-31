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
IMAGE_CASES = sorted(
    (image_path, image_path.with_suffix(".txt"))
    for image_path in DATA_DIR.glob("*/*.png")
)


def _print_matrix(title: str, matrix: list[list[int]]) -> None:
    print(f"\\n{title} ({len(matrix)}x{len(matrix[0]) if matrix else 0}):")
    for row_index, row in enumerate(matrix, 1):
        print(f"  {row_index}: {row}")


def _load_case(image_path: Path, expected_path: Path):
    assert expected_path.is_file(), f"Thiếu ma trận kỳ vọng: {expected_path}"

    image = cv2.imread(str(image_path))
    assert image is not None, f"Không đọc được ảnh test: {image_path}"

    lines = expected_path.read_text(encoding="utf-8").splitlines()
    assert lines, f"File ma trận rỗng: {expected_path}"
    rows, cols = map(int, lines[0].split())
    expected = [list(map(int, line.split())) for line in lines[1:]]

    assert len(expected) == rows, f"Số hàng không khớp trong {expected_path}"
    assert all(len(row) == cols for row in expected), (
        f"Số cột không khớp trong {expected_path}"
    )
    return image, expected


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
    ]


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


@pytest.mark.parametrize(
    "image_path, expected_path",
    IMAGE_CASES,
    ids=[f"{image.parent.name}/{image.stem}" for image, _ in IMAGE_CASES],
)
def test_detect_and_solve(image_path: Path, expected_path: Path):
    image, expected = _load_case(image_path, expected_path)
    detected = _extract_board(image)

    _print_matrix(f"{image_path.relative_to(DATA_DIR)} - ma trận nhận diện", detected)
    _print_matrix(f"{expected_path.relative_to(DATA_DIR)} - ma trận kỳ vọng", expected)

    assert detected == expected, (
        f"Ma trận nhận diện không khớp với {expected_path.relative_to(DATA_DIR)}"
    )

    solution = solve(detected, max_rotations=30)
    assert solution is not None, (
        f"Không tìm được nghiệm cho {image_path.relative_to(DATA_DIR)}"
    )
    assert len(solution) == len(expected) * len(expected[0])

    solved = [row[:] for row in detected]
    for row, col, turns in solution:
        solved[row][col] = _rotate(solved[row][col], turns)

    _print_matrix(
        f"{image_path.relative_to(DATA_DIR)} - ma trận sau khi giải",
        solved,
    )
    print(
        f"{image_path.relative_to(DATA_DIR)}: total_rotations="
        f"{sum(abs(turns) for _, _, turns in solution)}"
    )
    _assert_solution_is_connected(solved)


def test_create_board_returns_empty_for_invalid_grid():
    cells = create_board([10], [20, 30])
    print("\\nGrid không hợp lệ: []")
    assert cells == []


def test_all_image_cases_have_matching_expected_files():
    assert IMAGE_CASES, f"Không tìm thấy ảnh test trong {DATA_DIR}"
    assert len(IMAGE_CASES) == 9, (
        f"Mong đợi 9 cặp PNG/TXT, tìm thấy {len(IMAGE_CASES)} cặp"
    )
