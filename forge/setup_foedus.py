"""Fetch the pinned FOEDUS checkout once. Run with python3 -m forge.setup_foedus."""
from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

from .paths import FOEDUS_REV, cached_foedus, validate_foedus

REPOSITORY = "https://github.com/hjbn8jm286-jpg/veltrix-foedus.git"


def setup() -> Path:
    override = os.environ.get("FORGE_FOEDUS_ROOT")
    if override:
        return validate_foedus(Path(override))
    target = cached_foedus()
    if target.exists():
        return validate_foedus(target)

    # Publish only a complete checkout. Interrupted downloads can be retried.
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        checkout = Path(tmp) / "foedus"
        subprocess.run(["git", "init", "-q", str(checkout)], check=True)
        subprocess.run(
            ["git", "fetch", "--quiet", "--depth=1", "--no-tags", REPOSITORY, FOEDUS_REV],
            cwd=checkout, check=True,
        )
        subprocess.run(["git", "checkout", "-q", "--detach", FOEDUS_REV],
                       cwd=checkout, check=True)
        validate_foedus(checkout)
        checkout.rename(target)
    return target


if __name__ == "__main__":
    try:
        print(f"FOEDUS ready at {setup()}")
    except (OSError, subprocess.CalledProcessError) as exc:
        raise SystemExit(f"FOEDUS setup failed: {exc}") from exc
