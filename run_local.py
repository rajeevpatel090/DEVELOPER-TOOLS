"""One-command local runner: builds the frontend when needed and starts FastAPI."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATIC_INDEX = ROOT / "backend" / "static" / "index.html"


def main() -> None:
    rebuild = "--build" in sys.argv or not STATIC_INDEX.is_file()
    if rebuild:
        npm = "npm.cmd" if sys.platform == "win32" else "npm"
        print("Building Vue frontend into backend/static ...")
        result = subprocess.run([npm, "--prefix", "frontend", "run", "build"], cwd=ROOT)
        if result.returncode != 0:
            raise SystemExit(result.returncode)

    raise SystemExit(subprocess.run([sys.executable, "main.py"], cwd=ROOT).returncode)


if __name__ == "__main__":
    main()
