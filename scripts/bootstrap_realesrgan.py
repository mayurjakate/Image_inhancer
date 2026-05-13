from __future__ import annotations

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.engine import ensure_model_weights, get_engine_status


def main() -> None:
    status = get_engine_status()
    print(f"Runtime: {status['detail']}")
    path = ensure_model_weights()
    print(f"Weights ready: {path}")


if __name__ == "__main__":
    main()
