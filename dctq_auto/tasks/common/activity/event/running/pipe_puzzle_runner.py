"""Runner điều phối mini game Nối đường ống nước."""

import time

import cv2
import numpy as np

from dctq_auto.config.constants import (
    _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_THANG,
)
from dctq_auto.mini_game.algorithms.pipe_puzzle import EAST, NORTH, SOUTH, WEST, solve
from dctq_auto.tasks.common.battle.battle_utils import click_match, tap
from dctq_auto.vision.template_store import get_templates


_POLL_TIMEOUT_SECONDS = 180
_BACKGROUND_DARK_DELTA = 40.0
_EDGE_INSET_RATIO = 0.065
_EDGE_BAND_RATIO = 0.022
_EDGE_CORNER_PAD_RATIO = 0.25
_MIN_PIPE_WIDTH_RATIO = 0.08


class PipePuzzleRunner:
    """State machine entry -> classifying -> solving -> playing -> reward -> exiting."""

    def __init__(self, poller):
        self.poller = poller
        self.templates = get_templates(
            (_TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_THANG,)
        )

    @staticmethod
    def _detect_cell_connections(value_channel: np.ndarray, cell: dict) -> list[tuple[str, int, int]]:
        """Nhận diện các cổng nối N/E/S/W bằng dải hẹp sát mép bên trong từng ô."""
        top = cell["top"]
        left = cell["left"]
        right = cell["right"]
        bottom = cell["bottom"]
        cell_h = bottom - top
        cell_w = right - left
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
            (
                "NORTH",
                NORTH,
                int(dark_mask[inset_y:inset_y + band_y, pad_x:cell_w - pad_x].any(axis=0).sum()),
                min_pipe_x,
            ),
            (
                "EAST",
                EAST,
                int(dark_mask[pad_y:cell_h - pad_y, cell_w - inset_x - band_x:cell_w - inset_x].any(axis=1).sum()),
                min_pipe_y,
            ),
            (
                "SOUTH",
                SOUTH,
                int(dark_mask[cell_h - inset_y - band_y:cell_h - inset_y, pad_x:cell_w - pad_x].any(axis=0).sum()),
                min_pipe_x,
            ),
            (
                "WEST",
                WEST,
                int(dark_mask[pad_y:cell_h - pad_y, inset_x:inset_x + band_x].any(axis=1).sum()),
                min_pipe_y,
            ),
        )
        return [
            (direction_name, direction, span)
            for direction_name, direction, span, min_span in strips
            if span >= min_span
        ]

    def _create_board(self, context, n):
        """Runner tự chia search_rect thành lưới n×n."""
        template = self.templates.get(_TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_THANG)
        if template is None or template.search_rect is None:
            context["log"](
                f"[{context['account'].display_name}] [Nối đường ống nước] "
                "Không tải được template đường ống thẳng hoặc search_rect."
            )
            return []

        top, left, right, bottom = map(int, template.search_rect)
        if right <= left or bottom <= top:
            context["log"](
                f"[{context['account'].display_name}] [Nối đường ống nước] "
                f"search_rect không hợp lệ: {template.search_rect}."
            )
            return []

        cell_width = (right - left) / n
        cell_height = (bottom - top) / n
        cells = []
        for row in range(n):
            for col in range(n):
                cell_left = round(left + col * cell_width)
                cell_right = round(left + (col + 1) * cell_width)
                cell_top = round(top + row * cell_height)
                cell_bottom = round(top + (row + 1) * cell_height)
                cell = {
                    "row": row,
                    "col": col,
                    "top": cell_top,
                    "left": cell_left,
                    "right": cell_right,
                    "bottom": cell_bottom,
                    "center": (
                        round((cell_left + cell_right) / 2),
                        round((cell_top + cell_bottom) / 2),
                    ),
                    "connections": 0,
                }
                cells.append(cell)
                context["log"](
                    f"[{context['account'].display_name}] [Nối đường ống nước] "
                    f"Ô ({row + 1};{col + 1}): "
                    f"top={cell['top']}, left={cell['left']}, "
                    f"right={cell['right']}, bottom={cell['bottom']}, "
                    f"center={cell['center']}."
                )
        context["log"](
            f"[{context['account'].display_name}] [Nối đường ống nước] "
            f"Đã khởi tạo {len(cells)} ô ({n}x{n})."
        )
        return cells

    def run(self, context) -> bool:
        account = context["account"]
        device = context["device"]
        log = context["log"]
        context["state"] = "entry"
        deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS
        clicks = []
        cells = []
        click_index = 0

        log(f"[{account.display_name}] [Nối đường ống nước] Bắt đầu.")

        while True:
            if context["state"] != "exiting" and time.monotonic() >= deadline:
                self.poller.finish(context, "failed", "Quá thời gian polling")
                log(
                    f"[{account.display_name}] [Nối đường ống nước] "
                    "Quá thời gian polling tối đa 3 phút."
                )
                return False

            if context["state"] == "playing" and click_index >= len(clicks):
                context["state"] = "reward"
                continue

            observation = self.poller.poll(context)
            if observation is None:
                return False

            state = context["state"]

            if state == "entry":
                if observation.get("da_hoan_thanh") is not None:
                    self.poller.finish(context, "success", "Hoàn thành")
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        "Đã hoàn thành từ trước."
                    )
                    return True

                if observation.get("duong_ong_thang") is not None:
                    context["state"] = "classifying"
                    continue

                for key in (
                    "loi_vao_hoat_dong",
                    "chua_chon_ngay_le",
                    "loi_vao",
                    "bat_dau",
                ):
                    found = observation.get(key)
                    if found is None:
                        continue
                    x, y = click_match(device, found)
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        f"Click {key} tại ({x}, {y})."
                    )
                    break
                continue

            if state == "classifying":
                screen = observation.get("screen")
                if screen is None:
                    continue

                # Bàn cờ Pipe Puzzle có kích thước cố định 4x4.
                n = 4
                context["board_size"] = n
                log(
                    f"[{account.display_name}] [Nối đường ống nước] "
                    f"Kích thước bàn cờ: {n}x{n}."
                )
                context["state"] = "solving"
                continue

            if state == "solving":
                screen = observation.get("screen")
                if screen is None:
                    continue

                n = context["board_size"]
                cells = self._create_board(context, n)
                if len(cells) != n * n:
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        f"Không thể khởi tạo lưới {n}x{n}."
                    )
                    return False

                value_channel = cv2.cvtColor(screen, cv2.COLOR_BGR2HSV)[:, :, 2]

                for cell in cells:
                    detected = self._detect_cell_connections(value_channel, cell)
                    for direction_name, direction, span in detected:
                        cell["connections"] |= direction
                        log(
                            f"[{account.display_name}] [Nối đường ống nước] "
                            f"Ô ({cell['row'] + 1};{cell['col'] + 1}) "
                            f"nhận diện hướng {direction_name}, "
                            f"span={span}px, "
                            f"connections={cell['connections']}."
                        )

                board = [
                    [cells[row * n + col]["connections"] for col in range(n)]
                    for row in range(n)
                ]
                matrix_log = "\n".join(
                    f"  {row + 1}: {board[row]}" for row in range(n)
                )
                log(
                    f"[{account.display_name}] [Nối đường ống nước] Ma trận bàn cờ "
                    f"({n}x{n}):\n{matrix_log}"
                )

                connection_symbols = {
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
                decoded_log = "\n".join(
                    f"  {row + 1}: "
                    + "  ".join(connection_symbols[value] for value in board[row])
                    for row in range(n)
                )
                log(
                    f"[{account.display_name}] [Nối đường ống nước] "
                    f"Giải mã kết nối (Bắc/Đông/Nam/Tây):\n{decoded_log}"
                )

                try:
                    clicks = solve(board, max_rotations=30) or []
                except (TypeError, ValueError) as exc:
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        f"Dữ liệu bàn cờ không hợp lệ: {exc}"
                    )
                    return False

                if not clicks:
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        "Không tìm được đường đi phù hợp."
                    )
                    return False

                click_index = 0
                log(
                    f"[{account.display_name}] [Nối đường ống nước] "
                    f"Thuật toán trả về {len(clicks)} lượt click; chuyển sang playing."
                )
                context["state"] = "playing"
                return False
                #continue; wait for logic complete 

            if state == "playing":
                if observation.get("ai_ke_tiep") is not None:
                    x, y = click_match(device, observation["ai_ke_tiep"])
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        f"Click ải kế tiếp tại ({x}, {y})."
                    )
                    context["state"] = "classifying"
                    continue

                if observation.get("tro_ve") is not None:
                    x, y = click_match(device, observation["tro_ve"])
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        f"Click trở về tại ({x}, {y}); chuyển sang reward."
                    )
                    context["state"] = "reward"
                    continue

                row, col, turns = clicks[click_index]
                point = cells[row * context["board_size"] + col]["center"]
                log(
                    f"[{account.display_name}] [Nối đường ống nước] "
                    f"Click ô ({row + 1};{col + 1}) tại {point}."
                )
                tap(device, point, account=account, log=log)

                if turns:
                    rotation_key = (
                        "xoay_cung_chieu_kim_dong_ho"
                        if turns > 0
                        else "xoay_nguoc_chieu_kim_dong_ho"
                    )
                    rotation = observation.get(rotation_key)
                    if rotation is None:
                        log(
                            f"[{account.display_name}] [Nối đường ống nước] "
                            f"Không nhận diện được nút {rotation_key}."
                        )
                        return False
                    for _ in range(abs(turns)):
                        x, y = click_match(device, rotation)
                        log(
                            f"[{account.display_name}] [Nối đường ống nước] "
                            f"Xoay ô ({row + 1};{col + 1}) "
                            f"{'thuận' if turns > 0 else 'ngược'} chiều "
                            f"tại ({x}, {y})."
                        )
                click_index += 1
                continue

            if state == "reward":
                if observation.get("ai_ke_tiep") is not None:
                    x, y = click_match(device, observation["ai_ke_tiep"])
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        f"Click ải kế tiếp tại ({x}, {y}); phân loại bàn cờ mới."
                    )
                    context["state"] = "classifying"
                    continue

                for key in ("nhan_thuong1", "nhan_thuong2", "nhan_thuong3"):
                    found = observation.get(key)
                    if found is None:
                        continue
                    x, y = click_match(device, found)
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        f"Click {key} tại ({x}, {y})."
                    )
                    break
                else:
                    found = observation.get("tro_ve")
                    if found is None:
                        found = observation.get("an_cho_trong_de_thoat")
                    if found is not None:
                        x, y = click_match(device, found)
                        log(
                            f"[{account.display_name}] [Nối đường ống nước] "
                            f"Click nút thoát tại ({x}, {y})."
                        )
                    else:
                        context["state"] = "exiting"
                continue

            if state == "exiting":
                if observation.get("da_hoan_thanh") is not None:
                    self.poller.finish(context, "success", "Hoàn thành")
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        "Đã nhận diện hoàn thành."
                    )
                    return True

                found = observation.get("an_cho_trong_de_thoat")
                if found is not None:
                    x, y = click_match(device, found)
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        f"Click vùng trống để thoát tại ({x}, {y})."
                    )
                    continue
