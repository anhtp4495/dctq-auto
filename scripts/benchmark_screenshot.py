"""Benchmark tốc độ chụp màn hình ADB hiện tại và ADB exec-out pipe.

Ví dụ:
    python scripts/benchmark_screenshot.py --serial emulator-5554 --iterations 100 --warmup 10

Đo cả thời gian lấy ảnh và giải mã/chuyển ảnh về BGR để so sánh với screen_bgr().
"""
from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable

import cv2
import numpy as np
from adbutils import adb


def capture_current(device) -> tuple[np.ndarray, int]:
    """Luồng hiện tại: adbutils device.screenshot() -> PIL -> numpy -> BGR."""
    image = device.screenshot()
    screen = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)
    return screen, 0


def capture_pipe(serial: str, adb_path: str) -> tuple[np.ndarray, int]:
    """Luồng pipe: adb exec-out screencap -p -> bytes -> OpenCV BGR."""
    result = subprocess.run(
        [adb_path, "-s", serial, "exec-out", "screencap", "-p"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        error = result.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"adb exec-out thất bại ({result.returncode}): {error}")

    png_bytes = result.stdout
    screen = cv2.imdecode(np.frombuffer(png_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
    if screen is None:
        raise RuntimeError("Không giải mã được dữ liệu PNG từ adb exec-out.")
    return screen, len(png_bytes)


def percentile(values: list[float], percent: float) -> float:
    return float(np.percentile(values, percent))


def benchmark(
    name: str,
    capture: Callable[[], tuple[np.ndarray, int]],
    iterations: int,
    warmup: int,
) -> dict:
    for _ in range(warmup):
        capture()

    durations: list[float] = []
    byte_sizes: list[int] = []
    image_shape = None

    for _ in range(iterations):
        started = time.perf_counter()
        screen, byte_size = capture()
        durations.append((time.perf_counter() - started) * 1000)
        image_shape = screen.shape
        if byte_size:
            byte_sizes.append(byte_size)

    return {
        "name": name,
        "iterations": iterations,
        "mean_ms": statistics.mean(durations),
        "median_ms": statistics.median(durations),
        "p95_ms": percentile(durations, 95),
        "min_ms": min(durations),
        "max_ms": max(durations),
        "image_shape": image_shape,
        "mean_png_bytes": statistics.mean(byte_sizes) if byte_sizes else None,
    }


def print_result(result: dict) -> None:
    print(f"\n{result['name']}")
    print(f"  Kích thước ảnh : {result['image_shape']}")
    print(f"  Mean           : {result['mean_ms']:.2f} ms")
    print(f"  Median         : {result['median_ms']:.2f} ms")
    print(f"  P95            : {result['p95_ms']:.2f} ms")
    print(f"  Min / Max      : {result['min_ms']:.2f} / {result['max_ms']:.2f} ms")
    if result["mean_png_bytes"] is not None:
        print(f"  PNG trung bình : {result['mean_png_bytes'] / 1024:.1f} KiB")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="So sánh device.screenshot() với adb exec-out screencap -p."
    )
    parser.add_argument("--serial", default="emulator-5554", help="ADB serial của emulator.")
    parser.add_argument("--iterations", type=int, default=50, help="Số lần đo mỗi phương pháp.")
    parser.add_argument("--warmup", type=int, default=5, help="Số lần chạy làm nóng, không tính kết quả.")
    parser.add_argument("--adb", default="adb", help="Đường dẫn adb executable (mặc định: adb trong PATH).")
    parser.add_argument("--json", dest="json_path", help="Tùy chọn: lưu kết quả JSON vào file.")
    args = parser.parse_args()

    if args.iterations < 1 or args.warmup < 0:
        parser.error("--iterations phải >= 1 và --warmup phải >= 0.")

    try:
        device = adb.device(serial=args.serial)
        device.get_state()

        methods = [
            ("Hiện tại: device.screenshot() + RGB->BGR", lambda: capture_current(device)),
            ("Pipe: adb exec-out screencap -p + imdecode", lambda: capture_pipe(args.serial, args.adb)),
        ]

        # Chạy luân phiên thứ tự để giảm sai lệch do nhiệt độ/tải emulator.
        results: dict[str, dict] = {}
        durations: dict[str, list[float]] = {name: [] for name, _ in methods}
        byte_sizes: dict[str, list[int]] = {name: [] for name, _ in methods}
        shapes: dict[str, tuple | None] = {name: None for name, _ in methods}

        for _ in range(args.warmup):
            for _, capture in methods:
                capture()

        for index in range(args.iterations):
            ordered = methods if index % 2 == 0 else list(reversed(methods))
            for name, capture in ordered:
                started = time.perf_counter()
                screen, byte_size = capture()
                durations[name].append((time.perf_counter() - started) * 1000)
                shapes[name] = screen.shape
                if byte_size:
                    byte_sizes[name].append(byte_size)

        for name, _ in methods:
            values = durations[name]
            results[name] = {
                "name": name,
                "iterations": args.iterations,
                "mean_ms": statistics.mean(values),
                "median_ms": statistics.median(values),
                "p95_ms": percentile(values, 95),
                "min_ms": min(values),
                "max_ms": max(values),
                "image_shape": shapes[name],
                "mean_png_bytes": statistics.mean(byte_sizes[name]) if byte_sizes[name] else None,
            }

        print(f"Benchmark screenshot | serial={args.serial} | iterations={args.iterations} | warmup={args.warmup}")
        for name, _ in methods:
            print_result(results[name])

        current = results[methods[0][0]]["median_ms"]
        pipe = results[methods[1][0]]["median_ms"]
        delta = current - pipe
        if delta > 0:
            print(f"\nPipe nhanh hơn {delta:.2f} ms/lần ({delta / current * 100:.1f}% theo median).")
        elif delta < 0:
            print(f"\nLuồng hiện tại nhanh hơn {-delta:.2f} ms/lần ({-delta / pipe * 100:.1f}% theo median).")
        else:
            print("\nHai phương pháp có median bằng nhau.")

        if args.json_path:
            output = Path(args.json_path)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(
                json.dumps(
                    {
                        "serial": args.serial,
                        "iterations": args.iterations,
                        "warmup": args.warmup,
                        "results": results,
                    },
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            print(f"\nĐã lưu kết quả: {output.resolve()}")

        return 0
    except Exception as exc:
        print(f"Benchmark thất bại: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
