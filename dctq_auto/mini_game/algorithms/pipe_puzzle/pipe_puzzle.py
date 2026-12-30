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
    start: tuple[int, int],
    end: tuple[int, int],
    max_rotations: int = 30,
    start_direction: int = WEST,
    end_direction: int = EAST,
    forbidden_start_direction: int = SOUTH,
    forbidden_end_direction: int = NORTH,
) -> list[tuple[int, int, int]] | None:
    """Tìm đường nối start tới end với tổng số lần xoay ít nhất.

    Args:
        board: Ma trận chữ nhật chứa bitmask hướng nối của từng ô.
            NORTH=1, EAST=2, SOUTH=4, WEST=8.
            Ví dụ 3 là ống góc Bắc-Đông, 5 là ống thẳng Bắc-Nam.
        start: Tọa độ (row, col) của ô bắt đầu.
        end: Tọa độ (row, col) của ô kết thúc.
        max_rotations: Tổng số lần xoay 90 độ tối đa cho toàn bộ đường đi
            (mặc định 30). Nếu nghiệm cần nhiều hơn giới hạn này, trả về None.
        start_direction: Hướng cổng vào bắt buộc tại ô start (mặc định WEST).
        end_direction: Hướng cổng ra bắt buộc tại ô end (mặc định EAST).
        forbidden_start_direction: Hướng không được có tại ô start
            (mặc định SOUTH).
        forbidden_end_direction: Hướng không được có tại ô end
            (mặc định NORTH).

    Returns:
        Danh sách (row, col, turns) theo thứ tự đường đi.
        turns dương là xoay thuận chiều kim đồng hồ; âm là ngược chiều.
        abs(turns) là số lần xoay 90 độ. Trả về None nếu không có đường nối.
        Không thay đổi board; các ô ngoài đường đi không bị tác động.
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
        raise ValueError("Bàn cờ phải là ma trận chữ nhật.")
    if any(
        not isinstance(mask, int)
        or isinstance(mask, bool)
        or not 0 <= mask <= _VALID_MASK
        for row in board
        for mask in row
    ):
        raise ValueError("Mỗi ô phải là bitmask nguyên từ 0 đến 15.")

    for name, point in (("start", start), ("end", end)):
        if (
            not isinstance(point, tuple)
            or len(point) != 2
            or not all(isinstance(value, int) and not isinstance(value, bool) for value in point)
            or not (0 <= point[0] < rows and 0 <= point[1] < cols)
        ):
            raise ValueError(f"{name} phải là tọa độ hợp lệ trong bàn cờ.")

    if start == end:
        return [(start[0], start[1], 0)]

    # State: (row, col, hướng nối vào ô hiện tại).
    # Cost chỉ tính các ô đã hoàn tất; hướng xoay của ô hiện tại
    # được xác định khi chọn hướng đi tiếp theo.
    distances: dict[tuple[int, int, int], int] = {}
    previous: dict[
        tuple[int, int, int],
        tuple[tuple[int, int, int] | None, int],
    ] = {}
    queue = []
    sequence = count()
    start_row, start_col = start

    for dr, dc, outgoing, neighbor_incoming in _DIRECTIONS:
        nr, nc = start_row + dr, start_col + dc
        if not (0 <= nr < rows and 0 <= nc < cols):
            continue

        start_turns = _best_rotation(
            board[start_row][start_col],
            start_direction | outgoing,
            forbidden_start_direction,
        )
        if start_turns is None or abs(start_turns) > max_rotations:
            continue

        state = (nr, nc, neighbor_incoming)
        if start_turns < distances.get(state, float("inf")):
            distances[state] = start_turns
            previous[state] = (None, start_turns)
            heappush(queue, (start_turns, next(sequence), state))

    best_end_state = None
    best_end_turns = 0
    best_cost = float("inf")

    while queue:
        cost, _, state = heappop(queue)
        if cost != distances.get(state):
            continue

        row, col, incoming = state
        if (row, col) == end:
            end_turns = _best_rotation(
                board[row][col],
                incoming | end_direction,
                forbidden_end_direction,
            )
            if (
                end_turns is not None
                and cost + abs(end_turns) <= max_rotations
                and cost + abs(end_turns) < best_cost
            ):
                best_cost = cost + abs(end_turns)
                best_end_state = state
                best_end_turns = end_turns
            continue

        for dr, dc, outgoing, neighbor_incoming in _DIRECTIONS:
            # Không quay ngược lại ô vừa đi qua.
            if outgoing == incoming:
                continue

            nr, nc = row + dr, col + dc
            if not (0 <= nr < rows and 0 <= nc < cols):
                continue

            current_turns = _best_rotation(
                board[row][col], incoming | outgoing
            )
            if current_turns is None:
                continue

            next_state = (nr, nc, neighbor_incoming)
            next_cost = cost + abs(current_turns)
            if (
                next_cost <= max_rotations
                and next_cost < distances.get(next_state, float("inf"))
            ):
                distances[next_state] = next_cost
                # Lưu hướng xoay của ô hiện tại, là ô cha của next_state.
                previous[next_state] = (state, current_turns)
                heappush(queue, (next_cost, next(sequence), next_state))

    if best_end_state is None:
        return None

    # Mỗi cạnh lưu hướng xoay có dấu của ô đứng trước cạnh đó.
    path = []
    state = best_end_state
    while True:
        parent, parent_turns = previous[state]
        if parent is None:
            path.append((start_row, start_col, parent_turns))
            break
        path.append((parent[0], parent[1], parent_turns))
        state = parent

    path.reverse()
    path.append((end[0], end[1], best_end_turns))
    return path


__all__ = ["NORTH", "EAST", "SOUTH", "WEST", "solve"]
