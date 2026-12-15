"""Application entry point."""

from dctq_auto.gui.app import run_gui


def main() -> None:
    raise SystemExit(run_gui())


if __name__ == "__main__":
    main()
