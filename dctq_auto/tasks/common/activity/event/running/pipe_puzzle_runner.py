"""Runner điều phối mini game Nối đường ống nước."""

import time

import cv2
import numpy as np

from dctq_auto.mini_game.algorithms.pipe_puzzle import EAST, NORTH, SOUTH, WEST, solve
from dctq_auto.tasks.common.battle.battle_utils import click_match, tap


_POLL_TIMEOUT_SECONDS = 180
_ACTION_DELAY_SECONDS = 0.8
_BACKGROUND_DARK_DELTA = 40.0
_EDGE_INSET_RATIO = 0.065
_EDGE_BAND_RATIO = 0.022
_EDGE_CORNER_PAD_RATIO = 0.25
_MIN_PIPE_WIDTH_RATIO = 0.08
_GRID_GRADIENT_THRESHOLD = 6.0
_GRID_PEAK_GAP_RATIO = 0.013


class PipePuzzleRunner:
    """State machine entry -> pre_classifying -> classifying -> solving -> playing -> reward -> exiting."""

    def __init__(self, poller):
        self.poller = poller

    @staticmethod
    def _find_gradient_peaks(profile: np.ndarray, offset: int, min_gap: int) -> list[int]:
        """Gom các cột/hàng có gradient cao và lấy vị trí đỉnh của từng biên ô."""
        indices = np.where(profile > _GRID_GRADIENT_THRESHOLD)[0]
        if len(indices) == 0:
            return []

        groups: list[list[int]] = [[int(indices[0])]]
        for idx in indices[1:]:
            if int(idx) - groups[-1][-1] <= min_gap:
                groups[-1].append(int(idx))
            else:
                groups.append([int(idx)])

        return [
            int(round(group[int(np.argmax(profile[group]))])) + offset
            for group in groups
        ]

    @classmethod
    def _is_uniform_grid(cls, lines: list[int]) -> bool:
        """Xác nhận các đường biên cách đều nhau trong sai số ±20%."""
        if len(lines) < 3:
            return False
        diffs = np.diff(lines)
        median_diff = float(np.median(diffs))
        if median_diff <= 0:
            return False
        return bool(np.all(np.abs(diffs - median_diff) <= median_diff * 0.2))

    @classmethod
    def _detect_grid(cls, screen: np.ndarray) -> tuple[list[int], list[int]] | None:
        """Tự nhận diện biên lưới (rows x cols) trực tiếp từ ảnh bàn cờ."""
        height, width = screen.shape[:2]
        gray = cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY).astype(np.float32)
        min_gap = max(12, round(min(width, height) * _GRID_PEAK_GAP_RATIO))

        x1, x2 = int(width * 0.18), int(width * 0.82)
        y1_v, y2_v = int(height * 0.16), int(height * 0.84)
        sub_v = gray[y1_v:y2_v, x1:x2]
        v_profile = np.median(np.abs(sub_v[:, 2:] - sub_v[:, :-2]), axis=0)
        grid_x = cls._find_gradient_peaks(v_profile, x1 + 1, min_gap)
        if len(grid_x) < 3:
            return None

        y1_h, y2_h = int(height * 0.08), int(height * 0.92)
        sub_h = gray[y1_h:y2_h, grid_x[0]:grid_x[-1]]
        h_profile = np.median(np.abs(sub_h[2:, :] - sub_h[:-2, :]), axis=1)
        grid_y = cls._find_gradient_peaks(h_profile, y1_h + 1, min_gap)
        if len(grid_y) < 3:
            return None

        sub_v_refined = gray[grid_y[0]:grid_y[-1], x1:x2]
        v_profile_refined = np.median(
            np.abs(sub_v_refined[:, 2:] - sub_v_refined[:, :-2]), axis=0
        )
        grid_x = cls._find_gradient_peaks(v_profile_refined, x1 + 1, min_gap)

        if not cls._is_uniform_grid(grid_x) or not cls._is_uniform_grid(grid_y):
            return None
        return grid_x, grid_y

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

    def _create_board(self, context, grid_x: list[int], grid_y: list[int]):
        """Khởi tạo danh sách ô theo tọa độ biên lưới đã nhận diện."""
        rows = len(grid_y) - 1
        cols = len(grid_x) - 1
        if rows <= 0 or cols <= 0:
            context["log"](
                f"[{context['account'].display_name}] [Nối đường ống nước] "
                f"Biên lưới không hợp lệ: {rows}x{cols}."
            )
            return []

        cells = []
        for row in range(rows):
            for col in range(cols):
                cell_left = grid_x[col]
                cell_right = grid_x[col + 1]
                cell_top = grid_y[row]
                cell_bottom = grid_y[row + 1]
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
            f"Đã khởi tạo {len(cells)} ô ({rows}x{cols})."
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
                    context["state"] = "pre_classifying"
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

            if state == "pre_classifying":
                board_size = None
                if observation.get("bang_4x4") is not None:
                    board_size = (4, 4)
                    pipe_template_name = (
                        "hoat_dong.su_kien.noi_duong_ong_nuoc/duong_ong_4x4"
                    )
                elif observation.get("bang_4x5") is not None:
                    board_size = (4, 5)
                    pipe_template_name = (
                        "hoat_dong.su_kien.noi_duong_ong_nuoc/duong_ong_4x5"
                    )

                if board_size is None:
                    continue

                pipe_template = self.poller.templates.get(pipe_template_name)
                if pipe_template is None:
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        f"Không tải được template {pipe_template_name}."
                    )
                    return False

                context["board_rows"], context["board_cols"] = board_size
                context["search_rect"] = pipe_template.search_rect
                log(
                    f"[{account.display_name}] [Nối đường ống nước] "
                    f"Nhận diện bàn cờ {board_size[0]}x{board_size[1]}, "
                    f"search_rect={pipe_template.search_rect}."
                )
                context["state"] = "classifying"
                continue

            if state == "classifying":
                screen = observation.get("screen")
                if screen is None:
                    continue

                search_top, search_left, search_right, search_bottom = (
                    context["search_rect"]
                )
                search_screen = screen[
                    search_top:search_bottom, search_left:search_right
                ]
                detected_grid = self._detect_grid(search_screen)
                if detected_grid is None:
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        f"Chưa nhận diện được biên lưới trong search_rect="
                        f"{context['search_rect']}; thử lại."
                    )
                    continue

                grid_x, grid_y = detected_grid
                grid_x = [x + search_left for x in grid_x]
                grid_y = [y + search_top for y in grid_y]
                rows = len(grid_y) - 1
                cols = len(grid_x) - 1
                if (rows, cols) != (
                    context["board_rows"], context["board_cols"]
                ):
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        f"Grid phát hiện {rows}x{cols}, không khớp bàn cờ "
                        f"{context['board_rows']}x{context['board_cols']}; thử lại."
                    )
                    continue
                context["grid_x"] = grid_x
                context["grid_y"] = grid_y
                context["board_rows"] = rows
                context["board_cols"] = cols
                log(
                    f"[{account.display_name}] [Nối đường ống nước] "
                    f"Kích thước bàn cờ: {rows}x{cols} (grid_x={grid_x}, grid_y={grid_y})."
                )
                context["state"] = "solving"
                continue

            if state == "solving":
                screen = observation.get("screen")
                if screen is None:
                    continue

                rows = context["board_rows"]
                cols = context["board_cols"]
                cells = self._create_board(
                    context, context["grid_x"], context["grid_y"]
                )
                if len(cells) != rows * cols:
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        f"Không thể khởi tạo lưới {rows}x{cols}."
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
                    [cells[row * cols + col]["connections"] for col in range(cols)]
                    for row in range(rows)
                ]
                matrix_log = "\n".join(
                    f"  {row + 1}: {board[row]}" for row in range(rows)
                )
                log(
                    f"[{account.display_name}] [Nối đường ống nước] Ma trận bàn cờ "
                    f"({rows}x{cols}):\n{matrix_log}"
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
                    for row in range(rows)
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
                        "Không tìm được phương án kết nối toàn bộ bàn cờ phù hợp."
                    )
                    return False

                click_index = 0
                path_log = "\n".join(
                    f"  Lượt {index}: ô ({row + 1};{col + 1}), "
                    f"turns={turns}, "
                    f"center={cells[row * cols + col]['center']}"
                    for index, (row, col, turns) in enumerate(clicks, 1)
                )
                total_rotations = sum(abs(turns) for _, _, turns in clicks)
                log(
                    f"[{account.display_name}] [Nối đường ống nước] "
                    f"Phương án nối toàn bộ bàn cờ gồm {len(clicks)} ô, "
                    f"tổng số lượt xoay={total_rotations}:\n{path_log}"
                )
                context["state"] = "playing"
                continue

            if state == "playing":
                if observation.get("ai_ke_tiep") is not None:
                    x, y = click_match(device, observation["ai_ke_tiep"])
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        f"Click ải kế tiếp tại ({x}, {y})."
                    )
                    context["state"] = "pre_classifying"
                    continue

                if observation.get("tro_ve") is not None:
                    x, y = click_match(device, observation["tro_ve"])
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        f"Click trở về tại ({x}, {y}); chuyển sang reward."
                    )
                    context["state"] = "reward"
                    continue

                while click_index < len(clicks):
                    if not context["worker"]._wait_if_paused():
                        log(
                            f"[{account.display_name}] [Nối đường ống nước] "
                            "Đã dừng theo yêu cầu."
                        )
                        return False

                    row, col, turns = clicks[click_index]
                    if not turns:
                        click_index += 1
                        continue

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

                    point = cells[row * context["board_cols"] + col]["center"]
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        f"Click ô ({row + 1};{col + 1}) tại {point}."
                    )
                    tap(device, point, account=account, log=log)
                    time.sleep(_ACTION_DELAY_SECONDS)

                    for _ in range(abs(turns)):
                        x, y = click_match(device, rotation)
                        log(
                            f"[{account.display_name}] [Nối đường ống nước] "
                            f"Xoay ô ({row + 1};{col + 1}) "
                            f"{'thuận' if turns > 0 else 'ngược'} chiều "
                            f"tại ({x}, {y})."
                        )
                        time.sleep(_ACTION_DELAY_SECONDS)
                    click_index += 1

                context["state"] = "reward"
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
