"""Solver cho mini game Khai Quật Lăng Mộ (Lights Out).

Mỗi lần click một ô sẽ đảo trạng thái ô đó và tối đa bốn ô kề cạnh
(trên, dưới, trái, phải). Hàm solve trả về thứ tự tọa độ cần click
để đưa toàn bộ bàn cờ về trạng thái 1.
"""

from __future__ import annotations

from typing import Sequence


def solve(board: Sequence[Sequence[int]]) -> list[tuple[int, int]] | None:
    """Tìm danh sách ô cần click để tất cả ô có trạng thái 1.

    Args:
        board: Ma trận chữ nhật chỉ gồm 0 và 1. Tọa độ trả về dùng chỉ số
            bắt đầu từ 0, theo dạng (row, column).

    Returns:
        Danh sách tọa độ cần click. Click mỗi ô tối đa một lần.
        Trả về None nếu trạng thái đầu vào không thể giải được.

    Raises:
        ValueError: Nếu bàn cờ rỗng, không phải ma trận chữ nhật hoặc
            chứa giá trị khác 0/1.
    """
    if not board or not board[0]:
        raise ValueError("Bàn cờ không được để trống.")

    rows = len(board)
    cols = len(board[0])

    if any(len(row) != cols for row in board):
        raise ValueError("Bàn cờ phải là ma trận chữ nhật.")

    if any(value not in (0, 1) for row in board for value in row):
        raise ValueError("Trạng thái mỗi ô chỉ được là 0 hoặc 1.")

    cell_count = rows * cols

    # Khai Quật Lăng Mộ: mô hình hóa luật lật ô thành hệ phương trình
    # tuyến tính trên GF(2). Mỗi biến tương ứng một ô được click.
    #
    # Với mỗi ô, phương trình yêu cầu:
    # trạng_thái_ban_đầu XOR tổng_các_lần_bị_lật = 1.
    # Vì vậy vế phải là 1 XOR trạng_thái_ban_đầu.
    equations: list[int] = []

    for row in range(rows):
        for col in range(cols):
            equation = 0

            # Những thao tác click có thể làm thay đổi ô (row, col).
            for click_row, click_col in (
                (row, col),
                (row - 1, col),
                (row + 1, col),
                (row, col - 1),
                (row, col + 1),
            ):
                if 0 <= click_row < rows and 0 <= click_col < cols:
                    variable = click_row * cols + click_col
                    equation |= 1 << variable

            target = 1 ^ board[row][col]
            equation |= target << cell_count
            equations.append(equation)

    # Khử Gauss-Jordan trên GF(2), lưu cả hệ số và vế phải trong
    # cùng một integer bitset. Các biến tự do được chọn bằng 0.
    pivot_columns: list[int] = []
    pivot_row = 0

    for column in range(cell_count):
        pivot = next(
            (
                candidate
                for candidate in range(pivot_row, cell_count)
                if (equations[candidate] >> column) & 1
            ),
            None,
        )
        if pivot is None:
            continue

        equations[pivot_row], equations[pivot] = (
            equations[pivot],
            equations[pivot_row],
        )

        for row_index in range(cell_count):
            if row_index != pivot_row and (
                (equations[row_index] >> column) & 1
            ):
                equations[row_index] ^= equations[pivot_row]

        pivot_columns.append(column)
        pivot_row += 1

        if pivot_row == cell_count:
            break

    # Phương trình 0 = 1 đồng nghĩa bàn cờ không có lời giải.
    coefficient_mask = (1 << cell_count) - 1
    for equation in equations:
        coefficients = equation & coefficient_mask
        result = (equation >> cell_count) & 1
        if coefficients == 0 and result:
            return None

    # Các biến không có pivot giữ giá trị 0. Với dạng đã khử,
    # giá trị biến pivot chính là vế phải của hàng tương ứng.
    clicks = [0] * cell_count
    for row_index, column in enumerate(pivot_columns):
        clicks[column] = (equations[row_index] >> cell_count) & 1

    return [
        (index // cols, index % cols)
        for index, should_click in enumerate(clicks)
        if should_click
    ]


__all__ = ["solve"]
