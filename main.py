"""Embarko and production entrypoint.

Exports ``app`` at module scope so Railpack/uvicorn (``uvicorn main:app``)
works directly, and also runs uvicorn on ``0.0.0.0:$PORT`` when invoked as a script.
"""

from __future__ import annotations

import os

import uvicorn

from backend.main import app  # noqa: F401  (required by `uvicorn main:app`)


def main() -> None:
    port = int(os.environ.get("PORT", "8000"))
    log_level = os.environ.get("LOG_LEVEL", "info").lower()
    uvicorn.run(
        "backend.main:app",
        host="0.0.0.0",
        port=port,
        log_level=log_level,
        proxy_headers=True,
        forwarded_allow_ips="*",
    )


if __name__ == "__main__":
    main()
