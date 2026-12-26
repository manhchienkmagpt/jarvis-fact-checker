from __future__ import annotations

import sys
from pathlib import Path

import uvicorn

ROOT = Path(__file__).resolve().parent
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import settings  # noqa: E402


def main() -> None:
    print(f"J.A.R.V.I.S. Backend online tại http://{settings.jarvis_host}:{settings.jarvis_port}")
    uvicorn.run(
        "app.main:app",
        host=settings.jarvis_host,
        port=settings.jarvis_port,
        reload=False,
    )


if __name__ == "__main__":
    main()
