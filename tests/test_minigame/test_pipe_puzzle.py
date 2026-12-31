"""Kiểm thử độc lập từng công đoạn của mini game Nối đường ống nước."""

import json
from pathlib import Path

import cv2
import pytest

from dctq_auto.mini_game.algorithms.pipe_puzzle import (
    EAST, NORTH, SOUTH, WEST, solve,
)
from dctq_auto.utils.pipe_puzzle import (
    create_board,
    decode_connection_symbols,
    detect_cell_connections,
    detect_grid,
)

DATA_DIR = Path(__file__).parent / "data"
TEMPLATE_CONFIG_PATH = (
    Path(__file__).parents[2]
    / "dctq_auto"
    / "config"
    / "templates"
    / "1920x1080.json"
)
PIPE_TEMPLATES = json.loads(
    TEMPLATE_CONFIG_PATH.read_text(encoding="utf-8")
)["screens"]["hoat_dong.su_kien.noi_duong_ong_nuoc"]["templates"]
CROP_IMAGE_CASES = sorted(DATA_DIR.glob("*/*.png"))
IMAGE_CASES = sorted(
    (image_path, image_path.with_suffix(".txt"))
    for image_path in DATA_DIR.glob("*/*.png")
)


def _load_case(image_path: Path, expected_path: Path):
    """Đọc ảnh và ma trận ground-truth đi kèm."""
    assert expected_path.is_file(), f"Thiếu ma trận kỳ vọng: {expected_path}"
    image = cv2.imread(str(image_path))
    assert image is not None, f"Không đọc được ảnh test: {image_path}"

    lines = expected_path.read_text(encoding="utf-8").splitlines()
    assert lines, f"File ma trận rỗng: {expected_path}"
    rows, cols = map(int, lines[0].split())
    expected = [list(map(int, line.split())) for line in lines[1:]]
    assert len(expected) == rows, f"Số hàng không khớp: {expected_path}"
    assert all(len(row) == cols for row in expected), (
        f"Số cột không khớp: {expected_path}"
    )
    return image, expected


def _case_id(image_path: Path) -> str:
    return f"{image_path.parent.name}/{image_path.stem}"


def _get_grid(image_path: Path, expected: list[list[int]]):
    image = cv2.imread(str(image_path))
    assert image is not None, f"Không đọc được ảnh test: {image_path}"
    grid = detect_grid(image)
    assert grid is not None, f"Không phát hiện được grid: {image_path}"
    grid_x, grid_y = grid
    rows, cols = len(expected), len(expected[0])
    assert len(grid_x) == cols + 1, (
        f"{image_path}: phát hiện {len(grid_x) - 1} cột, kỳ vọng {cols}"
    )
    assert len(grid_y) == rows + 1, (
        f"{image_path}: phát hiện {len(grid_y) - 1} hàng, kỳ vọng {rows}"
    )
    return image, grid_x, grid_y


def _print_matrix(title: str, matrix: list[list[int]]) -> None:
    print(f"\n{title} ({len(matrix)}x{len(matrix[0]) if matrix else 0}):")
    for row_index, row in enumerate(matrix, 1):
        print(f"  {row_index}: {row}")


def _print_symbol_matrix(title: str, matrix: list[list[int]]) -> None:
    decoded = decode_connection_symbols(matrix)
    print(f"\n{title} ({len(decoded)}x{len(decoded[0]) if decoded else 0}):")
    for row_index, row in enumerate(decoded, 1):
        print(f"  {row_index}: {'  '.join(row)}")

def _rotate(mask: int, turns: int) -> int:
    for _ in range(turns % 4):
        mask = ((mask << 1) & 15) | ((mask & WEST) >> 3)
    return mask


def _assert_solution_is_connected(board: list[list[int]]) -> None:
    rows, cols = len(board), len(board[0])
    start, end = (rows - 1, 0), (0, cols - 1)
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
        for dr, dc, direction, opposite in directions:
            nr, nc = row + dr, col + dc
            if (
                board[row][col] & direction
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
    ids=[_case_id(image) for image, _ in IMAGE_CASES],
)
def test_detect_grid(image_path: Path, expected_path: Path):
    """Chỉ kiểm tra detect_grid trả đúng số đường biên hàng/cột."""
    _, expected = _load_case(image_path, expected_path)
    image = cv2.imread(str(image_path))
    assert image is not None, f"Không đọc được ảnh test: {image_path}"

    grid = detect_grid(image)
    assert grid is not None, f"detect_grid không tìm thấy lưới: {image_path}"
    grid_x, grid_y = grid

    expected_rows, expected_cols = len(expected), len(expected[0])
    _print_matrix(f"{_case_id(image_path)} - ma trận kích thước kỳ vọng", expected)
    print(f"grid_x={grid_x}")
    print(f"grid_y={grid_y}")
    assert len(grid_x) == expected_cols + 1
    assert len(grid_y) == expected_rows + 1


@pytest.mark.parametrize(
    "image_path, expected_path",
    IMAGE_CASES,
    ids=[_case_id(image) for image, _ in IMAGE_CASES],
)
def test_create_board(image_path: Path, expected_path: Path):
    """Kiểm tra create_board tạo đủ ô và đúng tọa độ theo grid."""
    _, expected = _load_case(image_path, expected_path)
    rows, cols = len(expected), len(expected[0])
    # Grid giả lập có khoảng cách đều để test create_board độc lập detect_grid.
    grid_x = [100 + col * 120 for col in range(cols + 1)]
    grid_y = [200 + row * 110 for row in range(rows + 1)]

    cells = create_board(grid_x, grid_y)
    assert len(cells) == rows * cols

    for row in range(rows):
        for col in range(cols):
            cell = cells[row * cols + col]
            left, right = grid_x[col], grid_x[col + 1]
            top, bottom = grid_y[row], grid_y[row + 1]
            assert cell["row"] == row
            assert cell["col"] == col
            assert (cell["top"], cell["left"], cell["right"], cell["bottom"]) == (
                top, left, right, bottom
            )
            assert cell["center"] == (
                round((left + right) / 2),
                round((top + bottom) / 2),
            )
            assert cell["connections"] == 0


@pytest.mark.parametrize(
    "image_path, expected_path",
    IMAGE_CASES,
    ids=[_case_id(image) for image, _ in IMAGE_CASES],
)
def test_detect_cell_connections(image_path: Path, expected_path: Path):
    """So sánh kết quả giải mã từng ô với ma trận ground-truth."""
    image, expected = _load_case(image_path, expected_path)
    _, grid_x, grid_y = _get_grid(image_path, expected)
    cells = create_board(grid_x, grid_y)

    value_channel = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)[:, :, 2]
    cols = len(expected[0])
    detected = []
    for cell in cells:
        connections = 0
        for _, direction, _ in detect_cell_connections(value_channel, cell):
            connections |= direction
        detected.append(connections)

    detected_matrix = [
        detected[row * cols:(row + 1) * cols]
        for row in range(len(expected))
    ]
    _print_matrix(f"{_case_id(image_path)} - ma trận nhận diện", detected_matrix)
    _print_matrix(f"{_case_id(image_path)} - ma trận kỳ vọng", expected)
    _print_symbol_matrix(
        f"{_case_id(image_path)} - ma trận connection_symbols (nhận diện)",
        detected_matrix,
    )
    _print_symbol_matrix(
        f"{_case_id(image_path)} - ma trận connection_symbols (kỳ vọng)",
        expected,
    )
    assert decode_connection_symbols(detected_matrix) == decode_connection_symbols(expected)


@pytest.mark.parametrize(
    "image_path, expected_path",
    IMAGE_CASES,
    ids=[_case_id(image) for image, _ in IMAGE_CASES],
)
def test_solve(image_path: Path, expected_path: Path):
    """Kiểm tra solver độc lập, chỉ sử dụng ma trận ground-truth trong TXT."""
    _, expected = _load_case(image_path, expected_path)
    _print_matrix(f"{_case_id(image_path)} - ma trận đầu vào solver", expected)
    _print_symbol_matrix(
        f"{_case_id(image_path)} - connection_symbols đầu vào",
        expected,
    )

    solution = solve([row[:] for row in expected], max_rotations=30)
    assert solution is not None, f"Không tìm được nghiệm: {expected_path}"
    assert len(solution) == len(expected) * len(expected[0])

    solved = [row[:] for row in expected]
    for row, col, turns in solution:
        solved[row][col] = _rotate(solved[row][col], turns)

    _print_matrix(f"{_case_id(image_path)} - ma trận sau khi giải", solved)
    _print_symbol_matrix(
        f"{_case_id(image_path)} - connection_symbols sau khi giải",
        solved,
    )
    print(f"{_case_id(image_path)}: total_rotations="
          f"{sum(abs(turns) for _, _, turns in solution)}")
    _assert_solution_is_connected(solved)



@pytest.mark.parametrize(
    "image_path",
    CROP_IMAGE_CASES,
    ids=[_case_id(image_path) for image_path in CROP_IMAGE_CASES],
)
def test_detect_grid_with_search_rect(image_path: Path):
    """Crop ảnh theo search_rect trong config rồi kiểm tra nhận diện kích thước lưới."""
    image = cv2.imread(str(image_path))
    assert image is not None, f"Không đọc được ảnh test: {image_path}"

    template_name = f"duong_ong_{image_path.parent.name}"
    search_rect = PIPE_TEMPLATES[template_name]["search_rect"]
    top = search_rect["top"]
    left = search_rect["left"]
    right = search_rect["right"]
    bottom = search_rect["bottom"]

    cropped = image[top:bottom, left:right]
    assert cropped.size > 0, (
        f"Crop rỗng: {template_name}, search_rect={search_rect}"
    )

    grid = detect_grid(cropped)
    assert grid is not None, (
        f"Không nhận diện được grid sau khi crop: {_case_id(image_path)}, "
        f"search_rect={search_rect}, crop_size={cropped.shape[1]}x{cropped.shape[0]}"
    )

    grid_x, grid_y = grid
    expected_rows, expected_cols = map(int, image_path.parent.name.split("x"))
    absolute_grid_x = [x + left for x in grid_x]
    absolute_grid_y = [y + top for y in grid_y]

    print(
        f"\\n{_case_id(image_path)} - search_rect={search_rect}, "
        f"crop_size={cropped.shape[1]}x{cropped.shape[0]}"
    )
    print(f"grid_x (crop)={grid_x}")
    print(f"grid_y (crop)={grid_y}")
    print(f"grid_x (ảnh gốc)={absolute_grid_x}")
    print(f"grid_y (ảnh gốc)={absolute_grid_y}")

    assert len(grid_x) == expected_cols + 1, (
        f"{_case_id(image_path)}: crop phát hiện {len(grid_x) - 1} cột, "
        f"kỳ vọng {expected_cols}"
    )
    assert len(grid_y) == expected_rows + 1, (
        f"{_case_id(image_path)}: crop phát hiện {len(grid_y) - 1} hàng, "
        f"kỳ vọng {expected_rows}"
    )
