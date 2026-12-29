"""Verzamelt de licentieteksten van alles wat in het installatiebestand zit in build/licenties."""
import importlib.metadata as md
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "licenties"
BUILD_ONLY = {"pytest", "iniconfig", "pluggy", "pygments", "sympy", "mpmath", "setuptools", "pyinstaller-hooks-contrib", "altgraph", "pefile", "packaging", "matchcutmaker"}


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    shutil.copy(ROOT / "THIRD-PARTY.md", OUT / "Overview.md")
    for f in ("GPL-3.0.txt", "LGPL-3.0.txt"):
        shutil.copy(ROOT / "bouw" / f, OUT / f)
    python = next((p for p in (Path(sys.base_prefix) / "LICENSE.txt", *Path(sys.base_prefix).glob("lib/python3*/LICENSE.txt")) if p.exists()), None)
    if python:
        shutil.copy(python, OUT / "Python.txt")
    for d in md.distributions():
        name = d.metadata["Name"]
        if name.lower() in BUILD_ONLY:
            continue
        texts = [f for f in d.files or [] if re.search(r"licen[sc]e|copying|notice", f.name, re.I) and f.suffix.lower() not in (".py", ".pyc")]
        body = [f"{name} {d.version}", d.metadata.get("Project-URL") or d.metadata.get("Home-page") or ""]
        body += [f"\n----- {f} -----\n" + f.locate().read_text("utf-8", "replace") for f in texts if f.locate().is_file()]
        if len(body) == 2:
            body.append(f"Licentie: {d.metadata.get('License-Expression') or d.metadata.get('License') or [c for c in d.metadata.get_all('Classifier') or [] if c.startswith('License')]}")
        (OUT / f"{name}.txt").write_text("\n".join(body), "utf-8")


if __name__ == "__main__":
    main()
