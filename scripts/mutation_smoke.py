"""Local mutation-testing smoke for the security-critical modules.

Usage: ``python scripts/mutation_smoke.py``

Requires the dev extra (``pip install -e ".[dev]"``) or ``pip install mutmut``.
This is advisory and intentionally not part of CI: it mutates the sanitizer,
media validation, signing and the `.toon` parser, and runs the focused tests
configured in ``[tool.mutmut]``.
"""

import importlib.util
import os
import shutil
import site
import subprocess
import sys
import sysconfig
from pathlib import Path


def _mutmut_command() -> str | None:
    found = shutil.which("mutmut")
    if found:
        return found
    name = "mutmut.exe" if os.name == "nt" else "mutmut"
    candidates = [
        Path(sysconfig.get_path("scripts")) / name,
        Path(site.getuserbase()) / ("Scripts" if os.name == "nt" else "bin") / name,
    ]
    spec = importlib.util.find_spec("mutmut")
    if spec is not None and spec.origin:
        site_packages = Path(spec.origin).parent.parent
        candidates.append(site_packages.parent / ("Scripts" if os.name == "nt" else "bin") / name)
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return None


def main() -> int:
    if importlib.util.find_spec("mutmut") is None:
        print('mutmut is not installed; run: pip install -e ".[dev]"', file=sys.stderr)
        return 2
    command = _mutmut_command()
    if command is None:
        print("mutmut executable not found; reinstall the dev extra", file=sys.stderr)
        return 2
    children = os.environ.get("MUTMUT_MAX_CHILDREN", "2")
    status = subprocess.run([command, "run", "--max-children", children], check=False).returncode  # noqa: S603
    subprocess.run([command, "results"], check=False)  # noqa: S603
    return status


if __name__ == "__main__":
    raise SystemExit(main())
