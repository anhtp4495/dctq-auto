"""Application entry point."""

import argparse

from dctq_auto.gui.app import run_gui


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="DCTQ Auto")
    parser.add_argument(
        "--log-level",
        choices=("trace", "debug", "info", "warning", "error", "critical"),
        default="info",
        help="Mức log tối thiểu cần ghi (mặc định: info).",
    )
    args = parser.parse_args(argv)
    raise SystemExit(run_gui(log_level=args.log_level))


if __name__ == "__main__":
    main()
