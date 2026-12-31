"""Runner điều phối mini game Nối đường ống nước."""

import time

import cv2

from dctq_auto.config.constants import (
    _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_4X4,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_4X5,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_5X5,
)
from dctq_auto.mini_game.algorithms.pipe_puzzle import solve
from dctq_auto.tasks.common.battle.battle_utils import click_match, tap
from dctq_auto.utils.pipe_puzzle import (
    create_board,
    decode_connection_symbols,
    detect_cell_connections,
    detect_grid,
)


_POLL_TIMEOUT_SECONDS = 180
_ACTION_DELAY_SECONDS = 0.8
_BOARD_PRESETS = (
    ("bang_4x4", (4, 4), _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_4X4),
    ("bang_4x5", (4, 5), _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_4X5),
    ("bang_5x5", (5, 5), _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_5X5),
)


class PipePuzzleRunner:
    """State machine entry -> pre_classifying -> classifying -> solving -> playing -> reward -> exiting."""

    def __init__(self, poller):
        self.poller = poller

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
                pipe_template_name = None
                for key, candidate_size, candidate_template in _BOARD_PRESETS:
                    if observation.get(key) is not None:
                        board_size = candidate_size
                        pipe_template_name = candidate_template
                        break

                if board_size is None or pipe_template_name is None:
                    continue

                pipe_template = self.poller.templates.get(pipe_template_name)
                if pipe_template is None or pipe_template.search_rect is None:
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        f"Không tải được template {pipe_template_name} hoặc search_rect."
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

                search_rect = context.get("search_rect")
                if search_rect is not None:
                    top, left, right, bottom = map(int, search_rect)
                    target_image = screen[top:bottom, left:right]
                    if target_image.size == 0:
                        log(
                            f"[{account.display_name}] [Nối đường ống nước] "
                            f"Vùng crop search_rect rỗng: {search_rect}."
                        )
                        return False
                else:
                    top, left = 0, 0
                    target_image = screen

                detected_grid = detect_grid(target_image)
                if detected_grid is None:
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        f"Chưa nhận diện được biên lưới trong search_rect="
                        f"{context.get('search_rect')}; thử lại."
                    )
                    continue

                grid_x, grid_y = detected_grid
                grid_x = [x + left for x in grid_x]
                grid_y = [y + top for y in grid_y]
                rows = len(grid_y) - 1
                cols = len(grid_x) - 1
                log(
                    f"[{account.display_name}] [Nối đường ống nước] "
                    f"detect_grid phát hiện grid {rows}x{cols} "
                    f"(grid_x={grid_x}, grid_y={grid_y})."
                )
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
                cells = create_board(context["grid_x"], context["grid_y"])
                if len(cells) != rows * cols:
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        f"Không thể khởi tạo lưới {rows}x{cols}."
                    )
                    return False

                search_rect = context.get("search_rect")
                if search_rect is not None:
                    crop_top, crop_left, crop_right, crop_bottom = map(int, search_rect)
                    target_image = screen[crop_top:crop_bottom, crop_left:crop_right]
                    if target_image.size == 0:
                        log(
                            f"[{account.display_name}] [Nối đường ống nước] "
                            f"Vùng crop search_rect rỗng: {search_rect}."
                        )
                        return False
                else:
                    crop_top, crop_left = 0, 0
                    target_image = screen

                value_channel = cv2.cvtColor(target_image, cv2.COLOR_BGR2HSV)[:, :, 2]

                for cell in cells:
                    crop_cell = {
                        "top": cell["top"] - crop_top,
                        "left": cell["left"] - crop_left,
                        "right": cell["right"] - crop_left,
                        "bottom": cell["bottom"] - crop_top,
                    }
                    detected = detect_cell_connections(value_channel, crop_cell)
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

                decoded_matrix = decode_connection_symbols(board)
                decoded_text = "\n".join(
                    f"  {row_index + 1}: {'  '.join(row)}"
                    for row_index, row in enumerate(decoded_matrix)
                )
                log(
                    f"[{account.display_name}] [Nối đường ống nước] "
                    f"Giải mã kết nối (Bắc/Đông/Nam/Tây):\n{decoded_text}"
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
                    context["state"] = "pre_classifying"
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
