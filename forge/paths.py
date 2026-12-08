"""Dependency pins — FOEDUS is imported by path, never copied into this tree."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FOEDUS_FEDERATION = Path.home() / "Veltrix-Federation-Foedus" / "veltrix-federation"


def ensure_foedus_on_path(federation_root: Path | None = None) -> Path:
    root = Path(federation_root or DEFAULT_FOEDUS_FEDERATION).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"FOEDUS federation root missing: {root}")
    # Readonly path-import of FOEDUS stack modules. Never copy or patch sources.
    for sub in ("genesis", "sovereign", "foedus", "treaty"):
        p = str(root / sub)
        if p not in sys.path:
            sys.path.insert(0, p)
    return root
