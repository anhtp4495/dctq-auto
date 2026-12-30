"""Solver cho mini game Pipe Puzzle.

Mỗi ô là một đoạn ống được biểu diễn bằng bitmask các hướng kết nối:
NORTH=1, EAST=2, SOUTH=4, WEST=8. Thuật toán tìm đường nối từ
ô start đến ô end và tối thiểu hóa tổng số lần xoay 90 độ.
"""

from __future__ import annotations

from heapq import heappop, heappush
from itertools import count
from typing import Sequence

NORTH = 1
EAST = 2
SOUTH = 4
WEST = 8

_DIRECTIONS = (
    (-1, 0, NORTH, SOUTH),
    (0, 1, EAST, WEST),
    (1, 0, SOUTH, NORTH),
    (0, -1, WEST, EAST),
)
_VALID_MASK = NORTH | EAST | SOUTH | WEST


def _rotate(mask: int, turns: int) -> int:
    """Xoay bitmask theo chiều kim đồng hồ, mỗi lần 90 độ."""
    for _ in range(turns % 4):
        mask = ((mask << 1) & _VALID_MASK) | ((mask & WEST) >> 3)
    return mask


def _best_rotation(
    mask: int,
    required: int,
    forbidden: int = 0,
) -> int | None:
    """Tìm hướng xoay ít bước nhất thỏa hướng bắt buộc và hướng cấm."""
    for turns in (0, 1, -1, 2):
        rotated = _rotate(mask, turns)
        if rotated & required == required and not rotated & forbidden:
            return turns
    return None


def solve(
    board: Sequence[Sequence[int]],
    max_rotations: int = 30,
) -> list[tuple[int, int, int]] | None:
    """Tìm cách xoay để toàn bộ các ô tạo thành một mạng ống liên thông.

    Mọi đầu nối đều phải khớp với ô lân cận; không cho phép đầu nối hở
    ở biên, ngoại trừ WEST của ô bắt đầu và EAST của ô kết thúc.
    Tất cả ô trên bàn cờ phải thuộc cùng một thành phần liên thông.

    Returns:
        Danh sách (row, col, turns) theo thứ tự hàng, cột, bao gồm tất cả ô.
        turns dương là xoay thuận chiều kim đồng hồ; âm là ngược chiều.
        Trả về None nếu không tồn tại nghiệm trong giới hạn xoay.
    """
    if (
        not isinstance(max_rotations, int)
        or isinstance(max_rotations, bool)
        or max_rotations < 0
    ):
        raise ValueError("max_rotations phải là số nguyên không âm.")
    if not board or not board[0]:
        raise ValueError("Bàn cờ không được để trống.")

    rows, cols = len(board), len(board[0])
    if any(len(row) != cols for row in board):
        raise ValueError("Bàn cờ phải là ma trận chữ nhật hợp lệ.")
    if any(
        not isinstance(mask, int)
        or isinstance(mask, bool)
        or not 0 <= mask <= _VALID_MASK
        for row in board
        for mask in row
    ):
        raise ValueError("Mỗi ô phải là bitmask nguyên từ 0 đến 15.")

    start = (rows - 1, 0)
    end = (0, cols - 1)

    # Mỗi mask chỉ giữ một hướng xoay có chi phí thấp nhất.
    rotation_options: dict[int, list[tuple[int, int]]] = {}
    for mask in {value for row in board for value in row}:
        options = {}
        for turns in (0, 1, -1, 2):
            rotated = _rotate(mask, turns)
            options.setdefault(rotated, turns)
        rotation_options[mask] = sorted(
            ((rotated, turns) for rotated, turns in options.items()),
            key=lambda item: (abs(item[1]), item[1]),
        )

    def candidates(row: int, col: int, assigned: dict) -> list[tuple[int, int]]:
        """Các hướng xoay còn hợp lệ với biên và những ô đã gán."""
        cell = (row, col)
        result = []
        for rotated, turns in rotation_options[board[row][col]]:
            valid = True
            for dr, dc, direction, opposite in _DIRECTIONS:
                nr, nc = row + dr, col + dc
                connected = bool(rotated & direction)
                if not (0 <= nr < rows and 0 <= nc < cols):
                    expected = (
                        (cell == start and direction == WEST)
                        or (cell == end and direction == EAST)
                    )
                    if connected != expected:
                        valid = False
                        break
                elif (nr, nc) in assigned:
                    neighbor_mask = assigned[(nr, nc)][0]
                    if connected != bool(neighbor_mask & opposite):
                        valid = False
                        break
            if valid:
                result.append((rotated, turns))
        return result

    def is_fully_connected(assigned: dict) -> bool:
        """Kiểm tra mọi ô đều thuộc cùng một mạng ống."""
        visited = {start}
        pending = [start]
        while pending:
            row, col = pending.pop()
            mask = assigned[(row, col)][0]
            for dr, dc, direction, opposite in _DIRECTIONS:
                if not mask & direction:
                    continue
                neighbor = (row + dr, col + dc)
                if neighbor in assigned and neighbor not in visited:
                    if assigned[neighbor][0] & opposite:
                        visited.add(neighbor)
                        pending.append(neighbor)
        return len(visited) == rows * cols

    best_cost = max_rotations + 1
    best_assignment = None
    assigned: dict[tuple[int, int], tuple[int, int]] = {}

    def search(cost: int) -> None:
        nonlocal best_cost, best_assignment
        if cost >= best_cost:
            return
        if len(assigned) == rows * cols:
            if is_fully_connected(assigned):
                best_cost = cost
                best_assignment = assigned.copy()
            return

        # Chọn ô có ít phương án nhất (MRV), giảm nhánh tìm kiếm.
        selected = None
        selected_options = None
        lower_bound = cost
        for row in range(rows):
            for col in range(cols):
                cell = (row, col)
                if cell in assigned:
                    continue
                options = candidates(row, col, assigned)
                if not options:
                    return
                lower_bound += min(abs(turns) for _, turns in options)
                if selected_options is None or len(options) < len(selected_options):
                    selected = cell
                    selected_options = options

        if lower_bound >= best_cost:
            return

        row, col = selected
        for rotated, turns in selected_options:
            next_cost = cost + abs(turns)
            if next_cost >= best_cost:
                continue
            assigned[(row, col)] = (rotated, turns)
            search(next_cost)
            del assigned[(row, col)]

    search(0)
    if best_assignment is None:
        return None

    return [
        (row, col, best_assignment[(row, col)][1])
        for row in range(rows)
        for col in range(cols)
    ]


__all__ = ["NORTH", "EAST", "SOUTH", "WEST", "solve"]
