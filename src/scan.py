from __future__ import annotations
from pathlib import Path
from typing import List
from .util import is_hidden


IGNORED_NAMES = {".DS_Store"}
IGNORED_PREFIXES = {"._"}


def scan_folder(root: Path) -> List[Path]:
    files: List[Path] = []
    for p in root.rglob("*"):
        if p.is_dir():
            continue
        if is_hidden(p):
            continue
        if p.name in IGNORED_NAMES:
            continue
        if any(p.name.startswith(pref) for pref in IGNORED_PREFIXES):
            continue
        files.append(p)
    return files