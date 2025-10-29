"""Entry point for python -m jobbuilder."""

from .cli import main


if __name__ == "__main__":  # pragma: no cover - manual invocation
    raise SystemExit(main())
