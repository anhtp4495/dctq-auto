"""Solver cho mini game Pipe Puzzle.

Mỗi ô là một đoạn ống được biểu diễn bằng bitmask các hướng kết nối:
NORTH=1, EAST=2, SOUTH=4, WEST=8. Thuật toán tìm đường nối từ
ô start đến ô end và chọn số lần xoay 90 độ ít nhất trên đường đó.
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
    turns %= 4
    for _ in range(turns):
        mask = ((mask << 1) & _VALID_MASK) | ((mask & WEST) >> 3)
    return mask


def _best_rotation(mask: int, required: int) -> tuple[int, int] | None:
    """Trả về (số lần xoay, mask sau xoay) nhỏ nhất thỏa các hướng."""
    for turns in range(4):
        rotated = _rotate(mask, turns)
        if rotated & required == required:
            return turns, rotated
    return None


def solve(
    board: Sequence[Sequence[int]],
    start: tuple[int, int],
    end: tuple[int, int],
) -> list[tuple[int, int, int]] | None:
    """Tìm đường ống có tổng số lần xoay ít nhất.

    Args:
        board: Ma trận chữ nhật; mỗi ô là bitmask NORTH/EAST/SOUTH/WEST.
            Ví dụ 3 là ống nối Bắc-Đông, 5 là ống thẳng Bắc-Nam.
        start: Tọa độ (row, col) của ô bắt đầu.
        end: Tọa độ (row, col) của ô kết thúc.

    Returns:
        Danh sách (row, col, clockwise_turns) theo thứ tự đường đi.
        clockwise_turns nằm trong [0, 3]. Trả về None nếu không nối được.
        Ô start/end cũng được xoay nếu cần. Hàm không thay đổi board.

    Notes:
        Mỗi ô trên đường đi phải cho phép kết nối với ô trước và ô sau.
        Các ô ngoài đường đi không bị thay đổi. Ô đầu và cuối chỉ cần
        một đầu nối hướng vào/ra đường đi.
    """
    if not board or not board[0]:
        raise ValueError("Bàn cờ không được để trống.")

    rows = len(board)
    cols = len(board[0])
    if any(len(row) != cols for row in board):
        raise ValueError("Bàn cờ phải là ma trận chữ nhật.")
    if any(
        not isinstance(mask, int) or isinstance(mask, bool) or not 0 <= mask <= _VALID_MASK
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

    # State là (row, col, hướng đi vào ô hiện tại).
    # Hướng đi vào dùng bit tương ứng trên chính ô hiện tại.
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
        rotation = _best_rotation(board[start_row][start_col], outgoing)
        if rotation is None:
            continue
        next_rotation = _best_rotation(board[nr][nc], neighbor_incoming)
        if next_rotation is None:
            continue

        state = (nr, nc, neighbor_incoming)
        cost = rotation[0] + next_rotation[0]
        if cost < distances.get(state, float("inf")):
            distances[state] = cost
            previous[state] = (None, rotation[0])
            heappush(queue, (cost, next(sequence), state))

    best_end_state = None
    best_end_rotation = 0
    best_cost = float("inf")

    while queue:
        cost, _, state = heappop(queue)
        if cost != distances.get(state):
            continue

        row, col, incoming = state
        if (row, col) == end:
            if cost < best_cost:
                best_cost = cost
                best_end_state = state
                best_end_rotation = previous[state][1]
            break

        for dr, dc, outgoing, neighbor_incoming in _DIRECTIONS:
            if outgoing == incoming:
                continue
            nr, nc = row + dr, col + dc
            if not (0 <= nr < rows and 0 <= nc < cols):
                continue

            current_rotation = _best_rotation(
                board[row][col], incoming | outgoing
            )
            if current_rotation is None:
                continue
            next_rotation = _best_rotation(board[nr][nc], neighbor_incoming)
            if next_rotation is None:
                continue

            next_state = (nr, nc, neighbor_incoming)
            next_cost = cost + next_rotation[0]
            if next_cost < distances.get(next_state, float("inf")):
                distances[next_state] = next_cost
                previous[next_state] = (state, current_rotation[0])
                heappush(queue, (next_cost, next(sequence), next_state))

    if best_end_state is None:
        return None

    path = []
    state = best_end_state
    while state is not None:
        parent, turns = previous[state]
        path.append((state[0], state[1], turns))
        state = parent

    path.reverse()
    # Phần tử đầu tiên trong path là ô kề start; bổ sung start ở đầu.
    first_row, first_col, _ = path[0]
    dr = first_row - start_row
    dc = first_col - start_col
    start_outgoing = next(
        outgoing
        for move_row, move_col, outgoing, _ in _DIRECTIONS
        if (move_row, move_col) == (dr, dc)
    )
    start_rotation = _best_rotation(board[start_row][start_col], start_outgoing)
    assert start_rotation is not None
    path.insert(0, (start_row, start_col, start_rotation[0]))

    # Xác định xoay ô end theo hướng kết nối từ ô trước.
    end_row, end_col = end
    previous_row, previous_col, _ = path[-1]
    dr = end_row - previous_row
    dc = end_col - previous_col
    end_incoming = next(
        neighbor_incoming
        for move_row, move_col, _, neighbor_incoming in _DIRECTIONS
        if (move_row, move_col) == (dr, dc)
    )
    end_rotation = _best_rotation(board[end_row][end_col], end_incoming)
    assert end_rotation is not None
    path.append((end_row, end_col, end_rotation[0]))

    return path


__all__ = ["NORTH", "EAST", "SOUTH", "WEST", "solve"]
