"""Build the pixelshift wheel and put it in web/ for the website.

Run from the project root with: uv run python scripts/build_web.py

It also writes web/version.js, which tells the worker the wheel's file name and a
short hash of its contents. The worker adds the hash to the wheel's URL, so
browsers fetch a new wheel after every change instead of a cached one.
"""

import hashlib
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
WEB = ROOT / "web"


def main() -> None:
    """Build the wheel, copy it to web/ and write web/version.js."""
    for old in DIST.glob("pixelshift-*.whl"):
        old.unlink()
    subprocess.run(
        ["uv", "build", "--wheel", "--out-dir", str(DIST)], cwd=ROOT, check=True
    )
    (wheel,) = DIST.glob("pixelshift-*.whl")

    for old in WEB.glob("pixelshift-*.whl"):
        old.unlink()
    shutil.copy2(wheel, WEB / wheel.name)

    build = hashlib.sha256(wheel.read_bytes()).hexdigest()[:12]
    (WEB / "version.js").write_text(
        "// Written by scripts/build_web.py. Do not edit.\n"
        f'export const WHEEL = "{wheel.name}";\n'
        f'export const BUILD = "{build}";\n'
    )
    print(f"web/{wheel.name} (build {build})")


if __name__ == "__main__":
    main()
