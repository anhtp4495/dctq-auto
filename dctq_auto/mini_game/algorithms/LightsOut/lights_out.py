"""Solver cho mini game Tranh đoạt lương lăng (Lights Out).

Mỗi lần click một ô sẽ đảo trạng thái ô đó và tối đa bốn ô kề cạnh
(trên, dưới, trái, phải). Solver chọn lời giải có số lần click ít nhất.
"""

from __future__ import annotations

from typing import Sequence


def solve(board: Sequence[Sequence[int]]) -> list[tuple[int, int]] | None:
    """Tìm tập ô click ít nhất để đưa toàn bộ bàn cờ về trạng thái 1."""
    if not board or not board[0]:
        raise ValueError("Bàn cờ không được để trống.")

    rows = len(board)
    cols = len(board[0])
    if any(len(row) != cols for row in board):
        raise ValueError("Bàn cờ phải là ma trận chữ nhật.")
    if any(value not in (0, 1) for row in board for value in row):
        raise ValueError("Trạng thái mỗi ô chỉ được là 0 hoặc 1.")

    cell_count = rows * cols
    equations = []
    for row in range(rows):
        for col in range(cols):
            equation = 0
            for click_row, click_col in (
                (row, col),
                (row - 1, col),
                (row + 1, col),
                (row, col - 1),
                (row, col + 1),
            ):
                if 0 <= click_row < rows and 0 <= click_col < cols:
                    equation |= 1 << (click_row * cols + click_col)
            equation |= (1 ^ board[row][col]) << cell_count
            equations.append(equation)

    pivot_columns = []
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

        equations[pivot_row], equations[pivot] = equations[pivot], equations[pivot_row]
        for row_index in range(cell_count):
            if row_index != pivot_row and ((equations[row_index] >> column) & 1):
                equations[row_index] ^= equations[pivot_row]

        pivot_columns.append(column)
        pivot_row += 1
        if pivot_row == cell_count:
            break

    coefficient_mask = (1 << cell_count) - 1
    for equation in equations:
        if (equation & coefficient_mask) == 0 and ((equation >> cell_count) & 1):
            return None

    free_columns = [
        column for column in range(cell_count) if column not in pivot_columns
    ]
    best_solution = None
    best_count = cell_count + 1

    # Bàn 3x3/4x4 có ít biến tự do; duyệt hết để chọn nghiệm ít click nhất.
    for free_values in range(1 << len(free_columns)):
        clicks_mask = 0
        for index, column in enumerate(free_columns):
            if (free_values >> index) & 1:
                clicks_mask |= 1 << column

        for row_index, column in enumerate(pivot_columns):
            equation = equations[row_index]
            rhs = (equation >> cell_count) & 1
            free_coefficients = equation & coefficient_mask
            parity = (free_coefficients & clicks_mask).bit_count() & 1
            if rhs ^ parity:
                clicks_mask |= 1 << column

        click_count = clicks_mask.bit_count()
        candidate = tuple(
            index for index in range(cell_count) if (clicks_mask >> index) & 1
        )
        best = (
            tuple(index for index in range(cell_count) if (best_solution >> index) & 1)
            if best_solution is not None else None
        )
        if click_count < best_count or (
            click_count == best_count and (best is None or candidate < best)
        ):
            best_solution = clicks_mask
            best_count = click_count
            if best_count == 0:
                break

    if best_solution is None:
        return None

    return [
        (index // cols, index % cols)
        for index in range(cell_count)
        if (best_solution >> index) & 1
    ]


__all__ = ["solve"]
