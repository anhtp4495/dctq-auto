"""Runner điều phối mini game Nối đường ống nước."""

import time

from dctq_auto.config.constants import (
    _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_NGANG,
    _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_THANG,
)
from dctq_auto.mini_game.algorithms.pipe_puzzle import EAST, NORTH, SOUTH, WEST, solve
from dctq_auto.tasks.common.battle.battle_utils import click_match, match_all, tap
from dctq_auto.vision.template_store import get_templates


_POLL_TIMEOUT_SECONDS = 180


class PipePuzzleRunner:
    """State machine entry -> classifying -> solving -> playing -> reward -> exiting."""

    def __init__(self, poller):
        self.poller = poller
        self.templates = get_templates(
            (
                _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_THANG,
                _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_NGANG,
            )
        )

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

                # Tạm thời cố định 10x10; thuật toán nhận diện n sẽ bổ sung tại Runner.
                n = 10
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

                board_top = cells[0]["top"]
                board_left = cells[0]["left"]
                board_right = cells[-1]["right"]
                board_bottom = cells[-1]["bottom"]
                straight_template = self.templates.get(
                    _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_THANG
                )
                horizontal_template = self.templates.get(
                    _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_NGANG
                )
                if straight_template is None or horizontal_template is None:
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        "Không tải được template ống thẳng hoặc ống ngang."
                    )
                    return False

                for template, direction_name in (
                    (straight_template, "ống thẳng"),
                    (horizontal_template, "ống ngang"),
                ):
                    matches = match_all(
                        screen,
                        template,
                        account=account,
                        log=log,
                        max_matches=n * n,
                    )
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        f"match_all {direction_name}: {len(matches)} kết quả."
                    )
                    for matched in matches:
                        match_x = round((matched.left + matched.right) / 2)
                        match_y = round((matched.top + matched.bottom) / 2)
                        if not (
                            board_left <= match_x < board_right
                            and board_top <= match_y < board_bottom
                        ):
                            log(
                                f"[{account.display_name}] [Nối đường ống nước] "
                                f"Bỏ match {direction_name} ngoài bàn cờ: "
                                f"center=({match_x}, {match_y}), "
                                f"score={matched.score:.3f}."
                            )
                            continue

                        cell_width = (board_right - board_left) / n
                        cell_height = (board_bottom - board_top) / n
                        col = min(n - 1, int((match_x - board_left) / cell_width))
                        row = min(n - 1, int((match_y - board_top) / cell_height))
                        cell = cells[row * n + col]
                        if direction_name == "ống thẳng":
                            direction = NORTH if match_y < cell["center"][1] else SOUTH
                            direction_label = "North" if direction == NORTH else "South"
                        else:
                            direction = WEST if match_x < cell["center"][0] else EAST
                            direction_label = "West" if direction == WEST else "East"

                        cell["connections"] |= direction
                        log(
                            f"[{account.display_name}] [Nối đường ống nước] "
                            f"Match {direction_name} center=({match_x}, {match_y}), "
                            f"score={matched.score:.3f} -> ô ({row + 1};{col + 1}), "
                            f"hướng {direction_label}, "
                            f"connections={cell['connections']}."
                        )

                board = [
                    [cells[row * n + col]["connections"] for col in range(n)]
                    for row in range(n)
                ]
                for row in range(n):
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        f"Board hàng {row + 1}: {board[row]}."
                    )

                start = observation.get("start")
                end = observation.get("end")
                if start is None or end is None:
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        "Đã nhận diện hướng ống nhưng chưa có tọa độ ô bắt đầu "
                        "và ô kết thúc."
                    )
                    return False

                try:
                    clicks = solve(board, start, end, max_rotations=30) or []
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
