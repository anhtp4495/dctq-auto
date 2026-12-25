"""Runner điều phối mini game Tranh đoạt lương lăng."""

import time

from dctq_auto.mini_game.algorithms.LightsOut import solve
from dctq_auto.tasks.common.battle.battle_utils import click_match, tap


_POLL_TIMEOUT_SECONDS = 180
_CELL_STATUS = {"lat": 1, "up": 0}


class LightsOutRunner:
    """State machine entry -> solving -> playing -> reward -> exiting."""

    def __init__(self, poller):
        self.poller = poller

    @staticmethod
    def _organize_board(cells):
        """Sắp xếp các ô theo hàng/cột từ tọa độ tâm, hỗ trợ 3x3 và 4x4."""
        if len(cells) not in (9, 16):
            raise ValueError(
                f"Số ô nhận diện được không hợp lệ: {len(cells)} (cần 9 hoặc 16)."
            )

        centers = sorted(
            (cell["center"][0], cell["center"][1], cell["status"])
            for cell in cells
        )
        size = 3 if len(cells) == 9 else 4
        rows = []
        for item in sorted(centers, key=lambda value: (value[1], value[0])):
            if not rows:
                rows.append([item])
                continue
            row_y = sum(value[1] for value in rows[-1]) / len(rows[-1])
            if abs(item[1] - row_y) <= 24:
                rows[-1].append(item)
            else:
                rows.append([item])

        if len(rows) != size or any(len(row) != size for row in rows):
            raise ValueError(
                "Không thể phân nhóm bàn cờ thành ma trận vuông "
                f"{size}x{size}; số ô mỗi hàng: {[len(row) for row in rows]}."
            )

        board = []
        coordinates = []
        for row in rows:
            row.sort(key=lambda value: value[0])
            board.append([_CELL_STATUS[value[2]] for value in row])
            coordinates.append([(value[0], value[1]) for value in row])
        return board, coordinates

    @staticmethod
    def _format_board(board):
        """Định dạng trạng thái toàn bộ bàn cờ để ghi log."""
        return "\n".join(
            " | ".join("lat" if status == 1 else "up" for status in row)
            for row in board
        )

    @staticmethod
    def _status_at(cells, point):
        """Tìm trạng thái ô gần tọa độ click nhất."""
        if not cells:
            return None
        cell = min(
            cells,
            key=lambda item: (
                (item["center"][0] - point[0]) ** 2
                + (item["center"][1] - point[1]) ** 2
            ),
        )
        distance = (
            (cell["center"][0] - point[0]) ** 2
            + (cell["center"][1] - point[1]) ** 2
        ) ** 0.5
        return cell["status"] if distance <= 35 else None

    def run(self, context) -> bool:
        account = context["account"]
        device = context["device"]
        log = context["log"]
        context["state"] = "entry"
        progress_current = 0
        deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS
        clicks = []
        coordinates = []
        click_index = 0
        expected_status = None
        board = None

        log(f"[{account.display_name}] [Tranh đoạt lương lăng] Bắt đầu.")

        while True:
            if context["state"] != "exiting" and time.monotonic() >= deadline:
                self.poller.finish(context, "failed", "Quá thời gian polling")
                log(
                    f"[{account.display_name}] [Tranh đoạt lương lăng] "
                    "Quá thời gian polling tối đa 3 phút."
                )
                return False

            # Khi đang chơi và chưa cần xác minh lượt trước, click ngay.
            # Không chụp màn hình ở đầu mỗi lượt vì poller chỉ cần chạy sau click.
            if context["state"] == "playing":
                if click_index >= len(clicks):
                    context.pop("verify_cell", None)
                    context["state"] = "reward"
                elif expected_status is None:
                    row, col = clicks[click_index]
                    point = coordinates[row][col]
                    expected_status = "up" if board[row][col] == 1 else "lat"
                    context["verify_cell"] = (row, col)
                    log(
                        f"[{account.display_name}] [Tranh đoạt lương lăng] "
                        f"Click ô ({row + 1};{col + 1}) tại {point}."
                    )
                    tap(device, point, account=account, log=log)
                    continue

            observation = self.poller.poll(context)
            if observation is None:
                return False

            state = context["state"]

            if state == "entry":
                if observation.get("da_hoan_thanh") is not None:
                    context["worker"].UpdateProcessInfo(
                        self.poller._progress_id, 3, 3
                    )
                    self.poller.finish(context, "success", "Hoàn thành")
                    log(
                        f"[{account.display_name}] [Tranh đoạt lương lăng] "
                        "Đã nhận diện trạng thái hoàn thành ngay tại entry."
                    )
                    return True

                if (
                    observation.get("bang_4x4") is not None
                    or observation.get("bang_3x3") is not None
                ):
                    context["state"] = "classifying"
                    continue

                found = observation.get("loi_vao")
                if found is not None:
                    x, y = click_match(device, found)
                    log(f"[{account.display_name}] Click lối vào tại ({x}, {y}).")
                    continue

                found = observation.get("bat_dau")
                if found is not None:
                    x, y = click_match(device, found)
                    log(f"[{account.display_name}] Click bắt đầu tại ({x}, {y}).")
                    continue

                found = observation.get("chua_chon_ngay_le")
                if found is not None:
                    x, y = click_match(device, found)
                    log(
                        f"[{account.display_name}] [Tranh đoạt lương lăng] "
                        f"Click chọn [Ngày lễ] tại ({x}, {y})."
                    )
                    continue

                found = observation.get("loi_vao_hoat_dong")
                if found is not None:
                    x, y = click_match(device, found)
                    log(
                        f"[{account.display_name}] [Tranh đoạt lương lăng] "
                        f"Click lối vào [Hoạt động] tại ({x}, {y})."
                    )
                    continue
                continue

            if state == "classifying":
                board_size = observation.get("board_size")
                if board_size not in (3, 4):
                    continue
                context["board_size"] = board_size
                log(
                    f"[{account.display_name}] [Tranh đoạt lương lăng] "
                    f"Đã nhận diện bàn cờ {board_size}x{board_size}."
                )
                context["state"] = "solving"
                continue

            if state == "solving":
                try:
                    board, coordinates = self._organize_board(observation["cells"])
                    log(
                        f"[{account.display_name}] [Tranh đoạt lương lăng] "
                        f"Trạng thái bàn cờ ban đầu:\n{self._format_board(board)}"
                    )
                    clicks = solve(board)
                except (KeyError, ValueError) as exc:
                    log(
                        f"[{account.display_name}] [Tranh đoạt lương lăng] "
                        f"Không dựng được bàn cờ: {exc}"
                    )
                    return False

                if clicks is None:
                    log(
                        f"[{account.display_name}] [Tranh đoạt lương lăng] "
                        "Bàn cờ hiện tại không có lời giải."
                    )
                    return False

                click_index = 0
                click_positions = ", ".join(
                    f"({row + 1};{col + 1})" for row, col in clicks
                )
                log(
                    f"[{account.display_name}] [Tranh đoạt lương lăng] "
                    f"Đã nhận diện bàn cờ {len(board)}x{len(board)}; "
                    f"cần click {len(clicks)} ô: [{click_positions}]"
                )
                context["state"] = "playing"
                if not clicks:
                    context["state"] = "reward"
                continue

            if state == "playing":
                ai_ke_tiep = observation.get("ai_ke_tiep")
                if ai_ke_tiep is not None:
                    x, y = click_match(device, ai_ke_tiep)
                    log(
                        f"[{account.display_name}] [Tranh đoạt lương lăng] "
                        f"Phát hiện ải kế tiếp trong lúc chơi; click tại ({x}, {y})."
                    )
                    expected_status = None
                    context.pop("verify_cell", None)
                    context["state"] = "classifying"
                    continue

                tro_ve = observation.get("tro_ve")
                if tro_ve is not None:
                    x, y = click_match(device, tro_ve)
                    log(
                        f"[{account.display_name}] [Tranh đoạt lương lăng] "
                        f"Phát hiện nút trở về; Click tại ({x}, {y}); chuyển sang state nhận diện phần thưởng."
                    )

                    expected_status = None
                    context.pop("verify_cell", None)
                    context["state"] = "reward"
                    continue

                row, col = clicks[click_index]
                if observation.get("cell_status") == expected_status:
                    # Một lần click lật cả ô được chọn và bốn ô kề cạnh.
                    for affected_row, affected_col in (
                        (row, col),
                        (row - 1, col),
                        (row + 1, col),
                        (row, col - 1),
                        (row, col + 1),
                    ):
                        if (
                            0 <= affected_row < len(board)
                            and 0 <= affected_col < len(board[0])
                        ):
                            board[affected_row][affected_col] ^= 1
                    click_index += 1
                    progress_current = min(3, progress_current + 1)
                    context["worker"].UpdateProcessInfo(
                        self.poller._progress_id, progress_current, 3
                    )
                    expected_status = None
                    context.pop("verify_cell", None)
                continue

            if state == "reward":
                ai_ke_tiep = observation.get("ai_ke_tiep")
                if ai_ke_tiep is not None:
                    x, y = click_match(device, ai_ke_tiep)
                    log(
                        f"[{account.display_name}] [Tranh đoạt lương lăng] "
                        f"Click ải kế tiếp tại ({x}, {y}); chuyển sang phân loại bàn cờ."
                    )
                    context["state"] = "classifying"
                    continue

                for key in ("nhan_thuong1", "nhan_thuong2", "nhan_thuong3"):
                    nhan_thuong = observation.get(key)
                    if nhan_thuong is None:
                        continue
                    x, y = click_match(device, nhan_thuong)
                    log(
                        f"[{account.display_name}] [Tranh đoạt lương lăng] "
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
                            f"[{account.display_name}] [Tranh đoạt lương lăng] "
                            f"Click nút thoát tại ({x}, {y}); tiếp tục nhận diện phần thưởng."
                        )
                    else:
                        context["state"] = "exiting"
                continue

            if state == "exiting":
                if observation.get("da_hoan_thanh") is not None:
                    context["worker"].UpdateProcessInfo(
                        self.poller._progress_id, 3, 3
                    )
                    self.poller.finish(context, "success", "Hoàn thành")
                    log(
                        f"[{account.display_name}] [Tranh đoạt lương lăng] "
                        "Đã nhận diện trạng thái hoàn thành. Hoàn thành."
                    )
                    return True

                found = observation.get("an_cho_trong_de_thoat")
                if found is not None:
                    x, y = click_match(device, found)
                    log(
                        f"[{account.display_name}] [Tranh đoạt lương lăng] "
                        f"Click ấn chỗ trống để thoát tại ({x}, {y})."
                    )
                    continue
