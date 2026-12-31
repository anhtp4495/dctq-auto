"""Kiểm thử detect_grid khi ảnh được crop theo search_rect trong template config."""

import json
import re
from pathlib import Path

import cv2
import pytest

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
_CROP_SUFFIX_RE = re.compile(r"_\d+_\d+_\d+_\d+$")
CROP_IMAGE_CASES = sorted(
    image_path
    for image_path in DATA_DIR.glob("*/*.png")
    if not image_path.stem.endswith("_top_left_right_bottom")
    and not _CROP_SUFFIX_RE.search(image_path.stem)
)


def _case_id(image_path: Path) -> str:
    return f"{image_path.parent.name}/{image_path.stem}"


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

    crop_path = image_path.with_name(
        f"{image_path.stem}_{top}_{left}_{right}_{bottom}.png"
    )
    assert cv2.imwrite(str(crop_path), cropped), (
        f"Không lưu được ảnh crop: {crop_path}"
    )
    print(f"Ảnh crop đã lưu: {crop_path}")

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
        f"\n{_case_id(image_path)} - search_rect={search_rect}, "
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

    cells = create_board(grid_x, grid_y)
    value_channel = cv2.cvtColor(cropped, cv2.COLOR_BGR2HSV)[:, :, 2]
    cols = expected_cols
    detected = []
    for cell in cells:
        connections = 0
        for _, direction, _ in detect_cell_connections(value_channel, cell):
            connections |= direction
        detected.append(connections)

    detected_matrix = [
        detected[row * cols:(row + 1) * cols]
        for row in range(expected_rows)
    ]
    decoded = decode_connection_symbols(detected_matrix)

    print(
        f"\\n{_case_id(image_path)} - ma trận nhận diện "
        f"({expected_rows}x{expected_cols}):"
    )
    for row_index, row in enumerate(detected_matrix, 1):
        print(f"  {row_index}: {row}")

    print(
        f"\\n{_case_id(image_path)} - connection_symbols "
        f"({expected_rows}x{expected_cols}):"
    )
    for row_index, row in enumerate(decoded, 1):
        print(f"  {row_index}: {'  '.join(row)}")
