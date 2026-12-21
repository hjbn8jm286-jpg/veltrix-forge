"""Offline tests for the FOEDUS checkout and import paths."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from forge import paths, setup_foedus


def checkout(root):
    for name in paths.FOEDUS_MODULES:
        package = root / name / f"veltrix_{name}"
        package.mkdir(parents=True)
        (package / "engine.py").touch()
    return root


class FoedusPathsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.legacy = self.root / "legacy"
        for ctx in (
            patch.dict(os.environ, XDG_CACHE_HOME=str(self.root), FORGE_FOEDUS_ROOT=""),
            patch.object(paths, "DEFAULT_FOEDUS_FEDERATION", self.legacy),
            patch.object(sys, "path", sys.path.copy()),
        ):
            ctx.start()
            self.addCleanup(ctx.stop)

    def test_missing_or_incomplete_has_actionable_error(self):
        before = sys.path.copy()
        with self.assertRaisesRegex(FileNotFoundError, "forge.setup_foedus"):
            paths.ensure_foedus_on_path()
        checkout(self.legacy)
        os.environ["FORGE_FOEDUS_ROOT"] = str(self.root)
        with self.assertRaisesRegex(FileNotFoundError, "FORGE_FOEDUS_ROOT"):
            paths.ensure_foedus_on_path()
        self.assertEqual(sys.path, before)

    def test_precedence_and_reuse(self):
        checkout(self.legacy)
        self.assertEqual(paths.ensure_foedus_on_path(), self.legacy)
        cached = checkout(paths.cached_foedus())
        with patch("subprocess.run") as git:
            self.assertEqual(setup_foedus.setup(), cached)
            self.assertEqual(paths.ensure_foedus_on_path(), cached)
            override = checkout(self.root / "local checkout")
            os.environ["FORGE_FOEDUS_ROOT"] = str(override)
            self.assertEqual(setup_foedus.setup(), override)
            self.assertEqual(paths.ensure_foedus_on_path(), override)
            git.assert_not_called()
        explicit = checkout(self.root / "explicit")
        for _ in range(2):
            self.assertEqual(paths.ensure_foedus_on_path(explicit), explicit)
        for name in paths.FOEDUS_MODULES:
            self.assertEqual(sys.path.count(str(explicit / name)), 1)

    def test_failed_fetch_does_not_publish_partial_checkout(self):
        failure = subprocess.CalledProcessError(1, "git fetch")
        with patch("subprocess.run", side_effect=[None, failure]):
            with self.assertRaises(subprocess.CalledProcessError):
                setup_foedus.setup()
        self.assertFalse(paths.cached_foedus().exists())
