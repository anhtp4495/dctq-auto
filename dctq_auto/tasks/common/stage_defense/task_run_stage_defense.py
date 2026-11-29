"""Run the simple Mưu Binh auto-deploy/reward loop."""

import random
import time
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from dctq_auto.config.button_positions import ButtonPositions
from dctq_auto.config.constants import (
    _TEMPLATE_CHIEN_TRANH_THUONG_VUOT_AI_KE_DAO_NHAN_BAO_THU,
    _TEMPLATE_CHIEN_TRANH_THUONG_VUOT_AI_BAO_THU,
    _TEMPLATE_CHIEN_TRANH_THUONG_VUOT_AI_ME_HOAC,
    _TEMPLATE_CHIEN_TRANH_THUONG_VUOT_AI_GIET_NHANH,
    _TEMPLATE_CHIEN_TRANH_THUONG_VUOT_AI_CUONG_CONG_10,
    _TEMPLATE_CHIEN_TRANH_THUONG_VUOT_AI_CUONG_CONG_6,
    _TEMPLATE_CHIEN_TRANH_THUONG_VUOT_AI_CUONG_CONG_4,
    _TEMPLATE_CHIEN_TRANH_THUONG_VUOT_AI_CUONG_CONG_2,
    _TEMPLATE_CHIEN_TRANH_THUONG_VUOT_AI_TRUONG_THANH_10,
    _TEMPLATE_MUU_BINH_THUONG_VUOT_AI_1,
    _TEMPLATE_MUU_BINH_THUONG_VUOT_AI_2,
    _TEMPLATE_MUU_BINH_THUONG_VUOT_AI_3,
    _TEMPLATE_MUU_BINH_RUT_LUI,
    _TEMPLATE_MUU_BINH_XAC_NHAN_THUONG_VUOT_AI,
)
from dctq_auto.tasks.common.battle.battle_utils import (
    click_match,
    match,
    screen_bgr,
    tap,
)
from dctq_auto.tasks.common.stage_defense.task_polling_stage_defense import poll
from dctq_auto.vision.template_matching import match_template
from dctq_auto.vision.template_store import get_templates


_MAX_SECONDS = 100 * 240

# Chỉnh vùng cắt ảnh tại đây: (left, top, right, bottom).
_STAGE_SCREENSHOT_RECT = (670, 20, 1250, 80)
_STAGE_IMAGE_WIDTH = _STAGE_SCREENSHOT_RECT[2] - _STAGE_SCREENSHOT_RECT[0]
_STAGE_IMAGE_HEIGHT = _STAGE_SCREENSHOT_RECT[3] - _STAGE_SCREENSHOT_RECT[1]
_STAGE_IMAGE_COUNT = 100
_STAGE_TEMPLATE_PATH = (
    Path(__file__).resolve().parents[4]
    / "resources"
    / "screens"
    / "muu_binh"
    / "danh_sach_ai.png"
)
_STAGE_TEMPLATE_WIDTH = 135
_STAGE_TEMPLATE_HEIGHT = 60
_STAGE_MATCH_THRESHOLD = 0.85
_STAGE_RECOGNITION_MAX_ATTEMPTS = 2
_STAGE_SOURCE_IMAGE_PATH = (
    Path(__file__).resolve().parents[4]
    / "resources"
    / "screens"
    / "muu_binh"
    / "source_nhan_dien_ai.png"
)
@lru_cache(maxsize=1)
def _load_stage_templates() -> tuple[np.ndarray, ...]:
    """Tách danh_sach_ai.png thành 100 template, mỗi template 135x60."""
    sheet = cv2.imread(str(_STAGE_TEMPLATE_PATH), cv2.IMREAD_COLOR)
    if sheet is None:
        raise FileNotFoundError(f"Không đọc được ảnh template: {_STAGE_TEMPLATE_PATH}")

    expected_size = (
        _STAGE_TEMPLATE_WIDTH,
        _STAGE_TEMPLATE_HEIGHT * _STAGE_IMAGE_COUNT,
    )
    actual_size = (sheet.shape[1], sheet.shape[0])
    if actual_size != expected_size:
        raise ValueError(
            f"Ảnh danh sách ải phải có kích thước {expected_size[0]}x{expected_size[1]}, "
            f"hiện tại {actual_size[0]}x{actual_size[1]}"
        )

    templates = []
    for index in range(_STAGE_IMAGE_COUNT):
        top = index * _STAGE_TEMPLATE_HEIGHT
        template = sheet[top : top + _STAGE_TEMPLATE_HEIGHT, :].copy()
        template.setflags(write=False)
        templates.append(template)
    return tuple(templates)


def _recognize_stage_number(
    device, account, log, *, fallback: bool = False
) -> int | None:
    """Nhận diện số ải; fallback dùng source_image rộng 105px với ải 1 đến 9."""
    try:
        screenshot = device.screenshot()
        if screenshot.width < _STAGE_SCREENSHOT_RECT[2] or screenshot.height < _STAGE_SCREENSHOT_RECT[3]:
            raise ValueError(
                f"Ảnh màn hình quá nhỏ: {screenshot.width}x{screenshot.height}"
            )

        row = screenshot.crop(_STAGE_SCREENSHOT_RECT).convert("RGBA")
        pixels = []
        for red, green, blue, _alpha in row.getdata():
            darkest = min(red, green, blue)
            brightest = max(red, green, blue)
            if darkest >= 180 and brightest - darkest <= 60:
                alpha = min(255, max(0, int((darkest - 160) * 255 / 95)))
                pixels.append((255, 255, 255, alpha))
            else:
                pixels.append((0, 0, 0, 0))
        row.putdata(pixels)

        source = cv2.cvtColor(np.asarray(row.convert("RGB")), cv2.COLOR_RGB2BGR)
        #_STAGE_SOURCE_IMAGE_PATH.parent.mkdir(parents=True, exist_ok=True)
        #if not cv2.imwrite(str(_STAGE_SOURCE_IMAGE_PATH), source):
        #    raise OSError(f"Không lưu được ảnh source: {_STAGE_SOURCE_IMAGE_PATH}")
        #log(
        #    f"[{account.display_name}] Đã lưu ảnh source nhận diện ải: "
        #    f"{_STAGE_SOURCE_IMAGE_PATH}"
        #)

        # Căn nội dung theo pixel trắng ngoài cùng bên trái, giống logic
        # khi lưu ảnh ải: đưa pixel trái nhất về x=10.
        alpha = row.getchannel("A").point(
            lambda value: 255 if value >= 128 else 0
        )

        bbox = alpha.getbbox()
        left_offset = bbox[0] if bbox else 0

        aligned = Image.new(
            "RGBA", (_STAGE_IMAGE_WIDTH, _STAGE_IMAGE_HEIGHT), (0, 0, 0, 0)
        )
        content = row.crop(
            (left_offset, 0, _STAGE_IMAGE_WIDTH, _STAGE_IMAGE_HEIGHT)
        )
        aligned.paste(content, (10, 0))

        # Nhận diện chính dùng source_image 135x60; fallback giảm chiều rộng
        # source_image đi 30px còn 105x60, không thay đổi template.
        if fallback:
            source_image = aligned.crop((0, 0, _STAGE_TEMPLATE_WIDTH - 30, _STAGE_TEMPLATE_HEIGHT))
        else:
            source_image = aligned.crop(
                (0, 0, _STAGE_TEMPLATE_WIDTH, _STAGE_TEMPLATE_HEIGHT)
            )
        source = cv2.cvtColor(
            np.asarray(source_image.convert("RGB")), cv2.COLOR_RGB2BGR
        )
        #if not cv2.imwrite(str(_STAGE_SOURCE_IMAGE_PATH), source):
        #    raise OSError(f"Không lưu được ảnh source: {_STAGE_SOURCE_IMAGE_PATH}")

        templates = _load_stage_templates()
        if fallback:
            templates = templates[:9]
        scores = []
        best_stage = None
        best_score = float("-inf")
        for stage_number, template in enumerate(templates, start=1):
            # Fallback source_image nhỏ hơn template theo chiều ngang;
            # đảo vai trò để tìm vùng khớp 105x60 bên trong template 135x60.
            if fallback:
                result = cv2.matchTemplate(
                    template,
                    source,
                    cv2.TM_CCOEFF_NORMED,
                )
            else:
                result = cv2.matchTemplate(
                    source,
                    template,
                    cv2.TM_CCOEFF_NORMED,
                )
            _min_value, max_value, _min_location, _max_location = cv2.minMaxLoc(result)
            score = float(max_value)
            scores.append((stage_number, score))
            if score > best_score:
                best_stage = stage_number
                best_score = score

        log(
            f"[{account.display_name}] Điểm matching "
            f"{'fallback 9 template (source_image 105x60)' if fallback else '100 template'}: "
            + ", ".join(f"ải {stage}: {score:.3f}" for stage, score in scores)
        )

        if best_stage is None or best_score < _STAGE_MATCH_THRESHOLD:
            log(
                f"[{account.display_name}] Không nhận diện được ải "
                f"(ứng viên gần nhất: ải {best_stage}, score={best_score:.3f}, "
                f"ngưỡng={_STAGE_MATCH_THRESHOLD:.2f})."
            )
            return None

        log(
            f"[{account.display_name}] Nhận diện ải {best_stage} "
            f"(score={best_score:.3f})."
        )
        return best_stage
    except Exception as exc:
        log(f"[{account.display_name}] Không nhận diện được ải từ danh sách template: {exc}")
        return None

_REWARD_TEMPLATES = (
    _TEMPLATE_CHIEN_TRANH_THUONG_VUOT_AI_KE_DAO_NHAN_BAO_THU,
    _TEMPLATE_CHIEN_TRANH_THUONG_VUOT_AI_BAO_THU,
    _TEMPLATE_CHIEN_TRANH_THUONG_VUOT_AI_ME_HOAC,
    _TEMPLATE_CHIEN_TRANH_THUONG_VUOT_AI_GIET_NHANH,
    _TEMPLATE_CHIEN_TRANH_THUONG_VUOT_AI_CUONG_CONG_10,
    _TEMPLATE_CHIEN_TRANH_THUONG_VUOT_AI_CUONG_CONG_6,
    _TEMPLATE_CHIEN_TRANH_THUONG_VUOT_AI_CUONG_CONG_4,
    _TEMPLATE_CHIEN_TRANH_THUONG_VUOT_AI_CUONG_CONG_2,
    _TEMPLATE_CHIEN_TRANH_THUONG_VUOT_AI_TRUONG_THANH_10,
    _TEMPLATE_MUU_BINH_THUONG_VUOT_AI_1,
    _TEMPLATE_MUU_BINH_THUONG_VUOT_AI_2,
    _TEMPLATE_MUU_BINH_THUONG_VUOT_AI_3,
)
_REWARD_FALLBACK_BUTTONS = (
    "thuong_vuot_ai_1",
    "thuong_vuot_ai_2",
    "thuong_vuot_ai_3",
)


def _handle_reward_dialog(device, account, log, templates, positions) -> bool:
    """Chọn một thưởng nhận diện được và xử lý nút xác nhận."""
    try:
        screen = screen_bgr(device)
    except Exception as exc:
        log(f"[{account.display_name}] Không chụp được màn hình chọn thưởng Mưu Binh: {exc}")
        return False

    selected = None
    for template_name in _REWARD_TEMPLATES:
        template = templates.get(template_name)
        found = match(screen, template, account=account, log=log)
        if found is not None:
            selected = (template_name, found)
            break

    if selected is not None:
        reward_name, reward_match = selected
        x, y = click_match(device, reward_match)
        log(f"[{account.display_name}] Chọn thưởng {reward_name.rsplit('/', 1)[-1]} tại ({x}, {y}).")
    else:
        fallback_name = random.choice(_REWARD_FALLBACK_BUTTONS)
        try:
            point = positions.get("chien_tranh.muu_binh", fallback_name)
            tap(device, point, account=account, log=log)
            log(
                f"[{account.display_name}] Không match 7 template thưởng; "
                f"chọn ngẫu nhiên {fallback_name} tại ({point[0]}, {point[1]})."
            )
        except (KeyError, ValueError) as exc:
            log(f"[{account.display_name}] Không lấy được tọa độ thưởng Mưu Binh {fallback_name}: {exc}")
            return False

    # Dùng lại ảnh đã chụp khi quét 7 lựa chọn, không chụp màn hình lần nữa.
    confirm_template = templates.get(_TEMPLATE_MUU_BINH_XAC_NHAN_THUONG_VUOT_AI)
    confirm_match = match(screen, confirm_template, account=account, log=log)
    if confirm_match is not None:
        x, y = click_match(device, confirm_match)
        log(f"[{account.display_name}] Click Xác nhận thưởng vượt ải theo template tại ({x}, {y}).")
    else:
        try:
            point = positions.get("chien_tranh.muu_binh", "xac_nhan_thuong_vuot_ai")
            tap(device, point, account=account, log=log)
            log(
                f"[{account.display_name}] Không match template xác nhận thưởng; "
                f"click tọa độ dự phòng tại ({point[0]}, {point[1]})."
            )
        except (KeyError, ValueError) as exc:
            log(f"[{account.display_name}] Không lấy được tọa độ xác nhận thưởng Mưu Binh: {exc}")
            return False

    return True


def _save_stage_screenshot(device, account, log, stage_number: int) -> None:
    """Save the configured top status strip after a stage reward is confirmed."""
    try:
        image = device.screenshot()
        left, top, right, bottom = _STAGE_SCREENSHOT_RECT
        if image.width < right or image.height < bottom:
            raise ValueError(
                f"Kích thước màn hình không đủ để cắt vùng "
                f"{_STAGE_IMAGE_WIDTH}x{_STAGE_IMAGE_HEIGHT}: {image.width}x{image.height}"
            )

        if not 1 <= stage_number <= 100:
            raise ValueError(f"Số ải phải nằm trong khoảng 1-100, nhận được: {stage_number}")

        # Mỗi ải chiếm một hàng cố định trong canvas 100 ải.
        row = image.crop(_STAGE_SCREENSHOT_RECT).convert("RGBA")
        pixels = []
        for red, green, blue, _alpha in row.getdata():
            darkest = min(red, green, blue)
            brightest = max(red, green, blue)
            if darkest >= 180 and brightest - darkest <= 60:
                alpha = min(255, max(0, int((darkest - 160) * 255 / 95)))
                pixels.append((255, 255, 255, alpha))
            else:
                pixels.append((0, 0, 0, 0))
        row.putdata(pixels)

        # Tìm cột trái nhất có pixel chữ rõ, rồi dịch toàn bộ nội dung
        # sang trái đúng bằng khoảng lề đã tìm được (giống script thử).
        solid_alpha = row.getchannel("A").point(
            lambda value: 255 if value >= 128 else 0
        )
        alpha_bbox = solid_alpha.getbbox()
        left_offset = alpha_bbox[0] if alpha_bbox else 0
        if left_offset > 0:
            aligned_row = Image.new(
                "RGBA", (_STAGE_IMAGE_WIDTH, _STAGE_IMAGE_HEIGHT), (0, 0, 0, 0)
            )
            content = row.crop(
                (left_offset, 0, _STAGE_IMAGE_WIDTH, _STAGE_IMAGE_HEIGHT)
            )
            aligned_row.paste(content, (10, 0))
            row = aligned_row

        output_dir = Path("resources/screens/muu_binh")
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / "danh_sach_ai_1.png"
        combined = Image.new(
            "RGBA",
            (_STAGE_IMAGE_WIDTH, _STAGE_IMAGE_COUNT * _STAGE_IMAGE_HEIGHT),
            (0, 0, 0, 0),
        )
        if output_path.exists():
            with Image.open(output_path) as existing_file:
                existing = existing_file.convert("RGBA")
            if existing.size == combined.size:
                combined.paste(existing, (0, 0))
            elif existing.width == _STAGE_IMAGE_WIDTH:
                # Giữ dữ liệu cũ dạng nối dọc nếu cùng chiều rộng.
                copy_height = min(existing.height, combined.height)
                combined.paste(
                    existing.crop((0, 0, _STAGE_IMAGE_WIDTH, copy_height)),
                    (0, 0),
                )
            existing.close()

        combined.paste(row, (0, (stage_number - 1) * _STAGE_IMAGE_HEIGHT))
        combined.save(output_path, format="PNG")
        log(
            f"[{account.display_name}] Đã thêm ảnh ải {stage_number} "
            f"vào danh sách: {output_path}"
        )
    except Exception as exc:
        log(f"[{account.display_name}] Không lưu được ảnh ải {stage_number}: {exc}")


def run(worker, account, device, log) -> bool:
    """Repeat Xuất chiến and reward selection until timeout or main screen."""
    deadline = time.monotonic() + _MAX_SECONDS
    log(f"[{account.display_name}] Bắt đầu tự động vượt ải Mưu Binh (tối đa {_MAX_SECONDS // 60} phút).")

    templates = get_templates(
        _REWARD_TEMPLATES
        + (_TEMPLATE_MUU_BINH_RUT_LUI, _TEMPLATE_MUU_BINH_XAC_NHAN_THUONG_VUOT_AI)
    )
    positions = ButtonPositions()

    config = getattr(worker, "_config", {}) or {}
    #save_screenshot = bool(config.get("muu_binh_save_screenshot", False))
    save_screenshot = False
    try:
        stage_number = min(100, max(1, int(config.get("muu_binh_stage_number", 1))))
    except (TypeError, ValueError):
        stage_number = 1

    root_progress_id = worker._ensure_progress_root().id
    battle_progress_id = worker.UpdateOrCreateProcessProgress(
        name="Chiến đấu",
        status="pending",
        current=0,
        total=0,
    )
    reward_progress_id = worker.UpdateOrCreateProcessProgress(
        name="Nhận thưởng",
        status="pending",
        current=0,
        total=0,
    )

    completed_stages = 0
    battle_screenshot_saved = False
    recognized_stage = None
    stage_recognition_attempts = 0

    while time.monotonic() < deadline:
        if not worker._wait_if_paused():
            log(f"[{account.display_name}] Đã dừng khi đang vượt ải Mưu Binh.")
            return False

        observation = poll(device, account, log)
        if observation is None:
            return False

        if observation["quan_su"] is not None:
            worker.UpdateProcessStatus(battle_progress_id, "success")
            worker.UpdateProcessInfo(battle_progress_id, 0, 0)
            worker.UpdateProcessStatus(reward_progress_id, "success")
            worker.UpdateProcessInfo(reward_progress_id, 0, 0)
            log(
                f"[{account.display_name}] Đã hoàn thành Mưu Binh; "
                "phát hiện màn hình chính Quân Sự."
            )
            return True

        if observation["hop_thoai_thuong_vuot_ai"] is not None:
            battle_screenshot_saved = False
            worker.UpdateProcessStatus(battle_progress_id, "success")
            worker.UpdateProcessStatus(reward_progress_id, "running")
            worker.UpdateProcessInfo(reward_progress_id, 0, 0)
            reward_confirmed = _handle_reward_dialog(
                device, account, log, templates, positions
            )
            if reward_confirmed:
                stage_number += 1
                worker._config["muu_binh_stage_number"] = stage_number
                worker.stage_number_changed.emit(stage_number)
                worker.UpdateProcessMessage(
                    root_progress_id,
                    f"Ải {stage_number if recognized_stage is not None else '?'}",
                )
            completed_stages += 1
            worker.UpdateProcessStatus(battle_progress_id, "running")
            worker.UpdateProcessStatus(reward_progress_id, "pending")
            time.sleep(1)
            continue

        if observation["tu_dong_den_ai_tiep_theo"] is not None:
            x, y = click_match(device, observation["tu_dong_den_ai_tiep_theo"])
            log(f"[{account.display_name}] Click Tự động đến ải tiếp theo tại ({x}, {y}).")
            time.sleep(1)
            continue

        if observation["rut_lui"] is not None:
            if (
                recognized_stage is None
                and stage_recognition_attempts < _STAGE_RECOGNITION_MAX_ATTEMPTS
            ):
                stage_recognition_attempts += 1
                log(
                    f"[{account.display_name}] Thử nhận diện chính "
                    f"lần {stage_recognition_attempts}/{_STAGE_RECOGNITION_MAX_ATTEMPTS}."
                )
                recognized_stage = _recognize_stage_number(device, account, log)
                if recognized_stage is not None:
                    stage_number = recognized_stage
                    worker._config["muu_binh_stage_number"] = stage_number
                    worker.stage_number_changed.emit(stage_number)
                elif stage_recognition_attempts == 1:
                    log(
                        f"[{account.display_name}] Nhận diện chính lần 1 thất bại; "
                        "thử fallback ngay với source_image 105x60, chỉ so khớp ải 1-9."
                    )
                    recognized_stage = _recognize_stage_number(
                        device, account, log, fallback=True
                    )
                    if recognized_stage is not None:
                        stage_number = recognized_stage
                        worker._config["muu_binh_stage_number"] = stage_number
                        worker.stage_number_changed.emit(stage_number)
                    else:
                        log(
                            f"[{account.display_name}] Fallback thất bại; "
                            "sẽ thử nhận diện chính lần 2."
                        )
                else:
                    log(
                        f"[{account.display_name}] Nhận diện chính lần 2 cũng thất bại; "
                        "dừng nhận diện ải trong lượt chạy này."
                    )

            worker.UpdateProcessMessage(
                root_progress_id,
                f"Ải {stage_number if recognized_stage is not None else '?'}",
            )
            if not battle_screenshot_saved:
                if save_screenshot and stage_number <= 100:
                    _save_stage_screenshot(device, account, log, stage_number)
                battle_screenshot_saved = True
                log(f"[{account.display_name}] Đã ghi nhận trạng thái đang chiến đấu ở ải {stage_number}.")
            worker.UpdateProcessStatus(battle_progress_id, "running")
            worker.UpdateProcessStatus(reward_progress_id, "pending")
            time.sleep(1)
            continue

        if observation["chien_dau"] is not None:
            worker.UpdateProcessStatus(battle_progress_id, "running")
            worker.UpdateProcessStatus(reward_progress_id, "pending")
            x, y = click_match(device, observation["chien_dau"])
            log(f"[{account.display_name}] Click Chiến đấu tại ({x}, {y}).")
            time.sleep(1)
            continue

        time.sleep(3)

    log(f"[{account.display_name}] Dừng Mưu Binh vì đã hết thời gian {_MAX_SECONDS // 60} phút.")
    return True
