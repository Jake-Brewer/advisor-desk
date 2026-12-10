#!/usr/bin/env python3
"""Package one firm's release: the shared tool plus that firm's folder, and no other firm's.

    python3 bundle.py northwind dist/advisor-desk-northwind.zip
"""
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SHARED = (".claude-plugin/marketplace.json", "README.md", "requirements.txt", "setup.sh", "start.sh", "report.py")


def wanted(path: str, firm: str) -> bool:
    if path.startswith("plugins/advisor-desk/"):
        return "/evals/" not in path
    return path in SHARED or path.startswith(f"firms/{firm}/")


def build(firm: str, out: Path) -> list[str]:
    # Only files in git, so a local log or note can never end up in a release.
    tracked = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    names = [p for p in tracked.split("\0") if p and wanted(p, firm)]
    if not any(p.startswith(f"firms/{firm}/") for p in names):
        raise SystemExit(f"no firm: {firm}")
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name in names:
            z.write(ROOT / name, name)
    return names


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    print(f"{len(build(sys.argv[1], Path(sys.argv[2])))} files -> {sys.argv[2]}")
