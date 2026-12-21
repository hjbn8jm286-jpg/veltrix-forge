"""Load FOEDUS from a separate checkout without modifying its sources."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOEDUS_REV = "5265c4a77012ab473cfb3914fe028a4ad13e718d"
FOEDUS_MODULES = ("genesis", "sovereign", "foedus", "treaty")
DEFAULT_FOEDUS_FEDERATION = Path.home() / "Veltrix-Federation-Foedus" / "veltrix-federation"


def cached_foedus() -> Path:
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return cache.expanduser() / "veltrix-forge" / FOEDUS_REV


def validate_foedus(root: Path) -> Path:
    root = root.expanduser().resolve()
    missing = [
        name for name in FOEDUS_MODULES
        if not (root / name / f"veltrix_{name}" / "engine.py").is_file()
    ]
    if missing:
        hint = "Run python3 -m forge.setup_foedus"
        if root == cached_foedus().resolve() and root.exists():
            hint = "Move the incomplete cache aside and rerun python3 -m forge.setup_foedus"
        raise FileNotFoundError(
            f"Incomplete FOEDUS checkout at {root} (missing {', '.join(missing)}). "
            f"{hint} or set FORGE_FOEDUS_ROOT to a complete veltrix-foedus checkout."
        )
    return root


def ensure_foedus_on_path(federation_root: Path | None = None) -> Path:
    selected = federation_root or os.environ.get("FORGE_FOEDUS_ROOT")
    if selected:
        root = Path(selected)
    else:
        cache = cached_foedus()
        root = cache if cache.exists() else DEFAULT_FOEDUS_FEDERATION
    root = validate_foedus(root)
    for sub in FOEDUS_MODULES:
        p = str(root / sub)
        if p not in sys.path:
            sys.path.insert(0, p)
    return root
