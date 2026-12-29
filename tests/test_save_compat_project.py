import importlib.util
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import subprocess

MODULE_PATH = Path(__file__).resolve().parents[1] / "tools" / "save_compat_project.py"
SPEC = importlib.util.spec_from_file_location("save_compat_project", MODULE_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class SaveCompatProjectSafetyTests(unittest.TestCase):
    def test_safe_relative_rejects_traversal_and_absolute_paths(self):
        for value in ("", ".", "../outside", "assets/./file", "assets/../../outside", "/tmp/outside"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                MODULE.safe_relative(value)

    def test_destination_must_be_empty_and_outside_repo(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo = root / "repo"
            repo.mkdir()
            empty = root / "empty"
            empty.mkdir()
            self.assertEqual(MODULE.validate_destination(repo, empty), empty)

            occupied = root / "occupied"
            occupied.mkdir()
            (occupied / "keep").write_text("present", encoding="utf-8")
            with self.assertRaises(ValueError):
                MODULE.validate_destination(repo, occupied)
            with self.assertRaises(ValueError):
                MODULE.validate_destination(repo, repo)
            with self.assertRaises(ValueError):
                MODULE.validate_destination(repo, repo / "scratch")

    def test_historical_bytes_and_links_survive_staging_move(self):
        with tempfile.TemporaryDirectory() as temp:
            repo = Path(temp) / "repo"
            repo.mkdir()

            def git(*args):
                return (
                    subprocess.check_output(["git", *args], cwd=repo, stderr=subprocess.DEVNULL)
                    .decode()
                    .strip()
                )

            git("init")
            git("config", "user.name", "Save compatibility test")
            git("config", "user.email", "test@example.invalid")
            (repo / "scripts").mkdir()
            (repo / "scripts/Old.cs").write_text("old source")
            (repo / "assets").mkdir()
            for name in ("same", "changed", "dirty", "removed"):
                (repo / "assets" / name).write_bytes(b"old bytes")
            git("add", ".")
            git("commit", "-qm", "old")
            revision = git("rev-parse", "HEAD")
            (repo / "assets/changed").write_bytes(b"new bytes")
            (repo / "assets/removed").unlink()
            git("add", ".")
            git("commit", "-qm", "new")
            current_revision = git("rev-parse", "HEAD")
            (repo / "assets/dirty").write_bytes(b"uncommitted bytes")
            (repo / "tools").mkdir()
            driver = b"public partial class SaveCompatDriver {}"
            (repo / "tools/save_compat_driver.cs.txt").write_bytes(driver)
            destination = Path(temp) / "nested" / "old-project"
            with patch.object(MODULE, "REVISIONS", {revision}):
                result = MODULE.prepare(repo, revision, destination, with_driver=True)
            self.assertEqual(result["commit"], revision)
            self.assertEqual((result["asset_links"], result["asset_copies"]), (1, 3))
            self.assertTrue((destination / "assets/same").is_symlink())
            for name in ("same", "changed", "dirty", "removed"):
                self.assertEqual((destination / "assets" / name).read_bytes(), b"old bytes")
            self.assertEqual((destination / "scripts/Old.cs").read_text(), "old source")
            self.assertEqual((destination / "scratch/SaveCompatDriver.cs").read_bytes(), driver)
            self.assertEqual(result["driver_sha256"], hashlib.sha256(driver).hexdigest())
            self.assertEqual(git("rev-parse", "HEAD"), current_revision)
            self.assertFalse((destination / ".git").exists())
            with patch.object(MODULE, "REVISIONS", {revision}):
                self.assertEqual(MODULE.verify_assets(repo, destination)["verified_assets"], 4)
                (repo / "assets/same").write_bytes(b"a later main update")
                with self.assertRaisesRegex(ValueError, "historical asset changed"):
                    MODULE.verify_assets(repo, destination)


if __name__ == "__main__":
    unittest.main()
