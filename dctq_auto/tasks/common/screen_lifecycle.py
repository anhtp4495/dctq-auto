"""Quản lý quyền sử dụng và đóng các screen dùng chung giữa nhiều step."""

import logging
from dataclasses import dataclass, field
from typing import Callable, Iterable


from dctq_auto.logging_config import TRACE_LEVEL

_logger = logging.getLogger("dctq_auto.lifecycle")


@dataclass
class _ScreenState:
    steps: set[str]
    close: Callable[[], object]
    active_steps: set[str] = field(default_factory=set)
    released_steps: set[str] = field(default_factory=set)
    close_requested: bool = False
    close_started: bool = False
    close_finished: bool = False


class ScreenLifecycleManager:
    """Theo dõi step đang sử dụng screen và gọi callback đóng khi an toàn."""

    def __init__(self, logger: logging.Logger | None = None):
        self._logger = logger or _logger
        self._screens: dict[str, _ScreenState] = {}
        self._step_screens: dict[str, str] = {}

    def register(
        self,
        screen: str,
        steps: Iterable[str],
        close: Callable[[], object],
    ) -> None:
        """Đăng ký các step sử dụng screen và callback đóng screen."""
        screen = self._validate_name(screen, "screen")
        step_set = {self._validate_name(step, "step") for step in steps}
        if not step_set:
            raise ValueError(f"Screen '{screen}' phải có ít nhất một step.")
        if not callable(close):
            raise TypeError(f"Callback close của screen '{screen}' phải callable.")
        if screen in self._screens:
            raise ValueError(f"Screen '{screen}' đã được đăng ký.")

        duplicated = step_set.intersection(self._step_screens)
        if duplicated:
            raise ValueError(
                "Step đã được đăng ký cho screen khác: "
                + ", ".join(sorted(duplicated))
            )

        self._screens[screen] = _ScreenState(steps=step_set, close=close)
        self._step_screens.update({step: screen for step in step_set})
        self._log(
            f"REGISTER screen='{screen}' steps={self._format_steps(step_set)} "
            f"close='{self._callback_name(close)}'."
        )

    def get_screen(self, step: str) -> str | None:
        """Trả về screen quản lý step; None nếu step không thuộc lifecycle."""
        step = self._validate_name(step, "step")
        return self._step_screens.get(step)

    def acquire(self, step: str) -> None:
        """Đánh dấu step bắt đầu sử dụng screen."""
        screen, state = self._get_state_by_step(step)
        if state.close_requested or state.close_started or state.close_finished:
            raise RuntimeError(f"Screen '{screen}' đã yêu cầu hoặc bắt đầu đóng.")
        if step in state.active_steps:
            self._log(f"ACQUIRE bỏ qua: screen='{screen}' step='{step}' đã active.")
            return
        if step in state.released_steps:
            state.released_steps.remove(step)
            self._log(f"ACQUIRE chạy lại step đã giải phóng: screen='{screen}' step='{step}'.")
        state.active_steps.add(step)
        self._log(
            f"ACQUIRE screen='{screen}' step='{step}' "
            f"active={self._format_steps(state.active_steps)}."
        )

    def release(self, step: str) -> None:
        """Giải phóng step; tự gọi callback đóng khi đủ điều kiện."""
        screen, state = self._get_state_by_step(step)
        if step not in state.active_steps:
            self._log(f"RELEASE bỏ qua: screen='{screen}' step='{step}' không active.")
            return
        state.active_steps.remove(step)
        state.released_steps.add(step)
        self._log(
            f"RELEASE screen='{screen}' step='{step}' "
            f"active={self._format_steps(state.active_steps)} "
            f"released={self._format_steps(state.released_steps)}."
        )
        self._try_close(screen, state)

    def request_close(self, screen: str) -> bool:
        """Yêu cầu đóng screen; chỉ gọi callback khi không còn step active."""
        state = self._get_state(screen)
        if state.close_finished:
            self._log(f"CLOSE_REQUEST bỏ qua: screen='{screen}' đã đóng.")
            return True
        state.close_requested = True
        self._log(
            f"CLOSE_REQUEST screen='{screen}' "
            f"active={self._format_steps(state.active_steps)}."
        )
        return self._try_close(screen, state)

    def can_close(self, screen: str) -> bool:
        state = self._get_state(screen)
        all_steps_released = state.steps.issubset(state.released_steps)
        result = (
            (state.close_requested or all_steps_released)
            and not state.active_steps
            and not state.close_started
            and not state.close_finished
        )
        self._log(
            f"CAN_CLOSE screen='{screen}' result={result} "
            f"active={self._format_steps(state.active_steps)} "
            f"released={self._format_steps(state.released_steps)} "
            f"total={self._format_steps(state.steps)} "
            f"requested={state.close_requested}."
        )
        return result

    def get_status(self, screen: str) -> dict:
        """Trả snapshot trạng thái để Flow kiểm tra hoặc ghi log."""
        state = self._get_state(screen)
        return {
            "steps": set(state.steps),
            "active_steps": set(state.active_steps),
            "released_steps": set(state.released_steps),
            "close_requested": state.close_requested,
            "close_started": state.close_started,
            "close_finished": state.close_finished,
        }

    def _try_close(self, screen: str, state: _ScreenState) -> bool:
        all_steps_released = state.steps.issubset(state.released_steps)
        if (not state.close_requested and not all_steps_released) or state.active_steps:
            self._log(
                f"CLOSE_WAIT screen='{screen}' "
                f"active={self._format_steps(state.active_steps)} "
                f"released={self._format_steps(state.released_steps)} "
                f"total={self._format_steps(state.steps)} "
                f"requested={state.close_requested}."
            )
            return False
        if state.close_started or state.close_finished:
            self._log(f"CLOSE_SKIP screen='{screen}' callback đã được gọi.")
            return state.close_finished

        state.close_started = True
        self._log(
            f"CLOSE_CALL screen='{screen}' callback='{self._callback_name(state.close)}'."
        )
        try:
            state.close()
        except Exception:
            state.close_started = False
            state.close_requested = False
            self._logger.exception(
                "CLOSE_ERROR screen='%s' callback='%s'.",
                screen,
                self._callback_name(state.close),
            )
            raise
        state.close_finished = True
        self._log(f"CLOSE_DONE screen='{screen}'.")
        return True

    def _get_state(self, screen: str) -> _ScreenState:
        try:
            return self._screens[screen]
        except KeyError as exc:
            raise KeyError(f"Screen '{screen}' chưa được đăng ký.") from exc

    def _get_state_by_step(self, step: str) -> tuple[str, _ScreenState]:
        step = self._validate_name(step, "step")
        screen = self._step_screens.get(step)
        if screen is None:
            raise KeyError(f"Step '{step}' chưa được đăng ký trong lifecycle.")
        return screen, self._screens[screen]

    @staticmethod
    def _validate_name(value: str, field_name: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"'{field_name}' phải là chuỗi không rỗng.")
        return value

    @staticmethod
    def _format_steps(steps: set[str]) -> str:
        return "[" + ", ".join(sorted(steps)) + "]"

    @staticmethod
    def _callback_name(callback: Callable) -> str:
        return getattr(callback, "__name__", callback.__class__.__name__)

    def _log(self, message: str) -> None:
        self._logger.log(TRACE_LEVEL, message)
