"""Poller hỗ trợ dựng lưới cho mini game Nối đường ống nước."""

from dctq_auto.config.constants import (
    _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_THANG,
)
from dctq_auto.tasks.common.poller import BasePoller
from dctq_auto.vision.template_store import get_templates


_BOARD_SIZE = 10


class PipePuzzlePoller(BasePoller):
    """Khởi tạo tọa độ 100 ô từ search_rect của template đường ống thẳng."""

    def __init__(self):
        super().__init__()
        self.templates = get_templates(
            (_TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_THANG,)
        )

    def _create_board(self, context):
        """Chia search_rect thành lưới 10x10 và trả về danh sách ô theo hàng."""
        template = self.templates.get(
            _TEMPLATE_NOI_DUONG_ONG_NUOC_DUONG_ONG_THANG
        )
        if template is None or template.search_rect is None:
            context["log"](
                f"[{context['account'].display_name}] [Nối đường ống nước] "
                "Không tải được template duong_ong_thang hoặc search_rect."
            )
            return []

        top, left, right, bottom = map(int, template.search_rect)
        if right <= left or bottom <= top:
            context["log"](
                f"[{context['account'].display_name}] [Nối đường ống nước] "
                f"search_rect không hợp lệ: {template.search_rect}."
            )
            return []

        cell_width = (right - left) / _BOARD_SIZE
        cell_height = (bottom - top) / _BOARD_SIZE
        cells = []

        context["log"](
            f"[{context['account'].display_name}] [Nối đường ống nước] "
            f"Khởi tạo lưới {_BOARD_SIZE}x{_BOARD_SIZE} từ search_rect "
            f"(top={top}, left={left}, right={right}, bottom={bottom}); "
            f"kích thước ô={cell_width:.2f}x{cell_height:.2f}."
        )

        for row in range(_BOARD_SIZE):
            for col in range(_BOARD_SIZE):
                cell_left = round(left + col * cell_width)
                cell_right = round(left + (col + 1) * cell_width)
                cell_top = round(top + row * cell_height)
                cell_bottom = round(top + (row + 1) * cell_height)
                cell = {
                    "row": row,
                    "col": col,
                    "rect": (
                        cell_top,
                        cell_left,
                        cell_right,
                        cell_bottom,
                    ),
                    "center": (
                        round((cell_left + cell_right) / 2),
                        round((cell_top + cell_bottom) / 2),
                    ),
                }
                cells.append(cell)
                context["log"](
                    f"[{context['account'].display_name}] [Nối đường ống nước] "
                    f"Ô ({row + 1};{col + 1}): rect={cell['rect']}, "
                    f"center={cell['center']}."
                )

        context["log"](
            f"[{context['account'].display_name}] [Nối đường ống nước] "
            f"Đã khởi tạo {len(cells)} ô."
        )
        return cells
