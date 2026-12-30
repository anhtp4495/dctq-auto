"""Runner điều phối mini game Nối đường ống nước."""

import time

from dctq_auto.mini_game.algorithms.pipe_puzzle import solve
from dctq_auto.tasks.common.battle.battle_utils import click_match, tap


_POLL_TIMEOUT_SECONDS = 180


class PipePuzzleRunner:
    """Điều hướng vào mini game, giải bàn cờ và thực hiện các lần xoay."""

    def __init__(self, poller):
        self.poller = poller

    def run(self, context) -> bool:
        account = context["account"]
        device = context["device"]
        log = context["log"]
        context["state"] = "entry"
        deadline = time.monotonic() + _POLL_TIMEOUT_SECONDS

        log(f"[{account.display_name}] [Nối đường ống nước] Bắt đầu.")

        while True:
            if time.monotonic() >= deadline:
                self.poller.finish(context, "failed", "Quá thời gian polling")
                log(
                    f"[{account.display_name}] [Nối đường ống nước] "
                    "Quá thời gian polling tối đa 3 phút."
                )
                return False

            observation = self.poller.poll(context)
            if observation is None:
                return False

            state = context["state"]

            if state == "entry":
                if observation.get("da_hoan_thanh") is not None:
                    self.poller.finish(context, "success", "Hoàn thành")
                    return True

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

                if observation.get("board") is not None:
                    context["state"] = "solving"
                continue

            if state == "solving":
                board = observation.get("board")
                start = observation.get("start")
                end = observation.get("end")
                cells = observation.get("cells")

                if board is None or start is None or end is None or cells is None:
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        "Poller chưa cung cấp đủ board, start, end và cells."
                    )
                    return False

                try:
                    route = solve(board, start, end, max_rotations=30)
                except (TypeError, ValueError) as exc:
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        f"Dữ liệu bàn cờ không hợp lệ: {exc}"
                    )
                    return False

                if route is None:
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        "Không tìm được đường nối trong giới hạn 30 lần xoay."
                    )
                    return False

                log(
                    f"[{account.display_name}] [Nối đường ống nước] "
                    f"Tìm được đường đi gồm {len(route)} ô."
                )

                clockwise = observation.get("xoay_cung_chieu_kim_dong_ho")
                counterclockwise = observation.get("xoay_nguoc_chieu_kim_dong_ho")
                if any(turns > 0 for _, _, turns in route) and clockwise is None:
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        "Không nhận diện được nút xoay thuận chiều kim đồng hồ."
                    )
                    return False
                if any(turns < 0 for _, _, turns in route) and counterclockwise is None:
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        "Không nhận diện được nút xoay ngược chiều kim đồng hồ."
                    )
                    return False

                for row, col, turns in route:
                    if cells and isinstance(cells[0], dict):
                        cell_index = row * 10 + col
                        cell = cells[cell_index] if 0 <= cell_index < len(cells) else None
                    else:
                        cell = (
                            cells[row][col]
                            if 0 <= row < len(cells) and 0 <= col < len(cells[row])
                            else None
                        )
                    if cell is None:
                        log(
                            f"[{account.display_name}] [Nối đường ống nước] "
                            f"Tọa độ ô ({row};{col}) nằm ngoài lưới."
                        )
                        return False

                    point = cell["center"]
                    tap(device, point, account=account, log=log)
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        f"Chọn ô ({row + 1};{col + 1}) tại {point}."
                    )

                    rotation = clockwise if turns > 0 else counterclockwise
                    for _ in range(abs(turns)):
                        if rotation is None:
                            return False
                        x, y = click_match(device, rotation)
                        direction = "thuận" if turns > 0 else "ngược"
                        log(
                            f"[{account.display_name}] [Nối đường ống nước] "
                            f"Xoay ô ({row + 1};{col + 1}) {direction} chiều "
                            f"tại ({x}, {y})."
                        )

                context["state"] = "completed"
                continue

            if state == "completed":
                if observation.get("da_hoan_thanh") is not None:
                    self.poller.finish(context, "success", "Hoàn thành")
                    log(
                        f"[{account.display_name}] [Nối đường ống nước] "
                        "Đã nhận diện hoàn thành."
                    )
                    return True

                log(
                    f"[{account.display_name}] [Nối đường ống nước] "
                    "Đã thực hiện xong các thao tác xoay; chờ poller xác nhận hoàn thành."
                )
                continue

            raise ValueError(f"State Nối đường ống nước không hợp lệ: {state}")
