#!/usr/bin/env python3
"""Prepare an isolated source/assets tree for a historical save compatibility run."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import tarfile
import tempfile

REVISIONS = {
    "329d3522",
    "92886de2",
    "e60356d7",
    "9c3a1b73",
}
ARCHIVE_PATHS = (
    "scripts",
    "remake",
    "scenes",
    "data",
    "Northwind.csproj",
    "project.godot",
    "global.json",
    ".godot-version",
)


def safe_relative(value: str) -> Path:
    """Convert a git/tar relative path, rejecting traversal and absolute names."""
    path = PurePosixPath(value)
    if (
        not value
        or path.is_absolute()
        or any(part in ("", ".", "..") for part in value.rstrip("/").split("/"))
    ):
        raise ValueError(f"unsafe relative path: {value!r}")
    return Path(*path.parts)


def run_git(repo: Path, *args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=repo, check=True, stdout=subprocess.PIPE).stdout


def git_path_exists(repo: Path, revision: str, path: str) -> bool:
    result = subprocess.run(
        ["git", "cat-file", "-e", f"{revision}:{path}"],
        cwd=repo,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return result.returncode == 0


def tree_blobs(repo: Path, revision: str, prefix: str) -> dict[str, tuple[str, str]]:
    """Return relative path -> (mode, blob id) for ordinary files in a tree."""
    raw = run_git(repo, "ls-tree", "-r", "-z", revision, "--", prefix)
    result = {}
    for item in raw.split(b"\0"):
        if not item:
            continue
        header, raw_path = item.split(b"\t", 1)
        mode, kind, oid = header.decode("ascii").split()
        if kind != "blob" or mode not in ("100644", "100755"):
            raise ValueError(f"unsupported git asset type or mode: {mode} {kind}")
        full = safe_relative(raw_path.decode("utf-8"))
        try:
            rel = full.relative_to(prefix)
        except ValueError as exc:
            raise ValueError(f"asset escaped {prefix}: {full}") from exc
        result[rel.as_posix()] = (mode, oid)
    return result


def worktree_blob_id(path: Path) -> str | None:
    if not path.is_file() or path.is_symlink():
        return None
    data = path.read_bytes()
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def validate_destination(repo: Path, destination: Path) -> Path:
    destination = destination.expanduser().absolute()
    resolved_repo = repo.resolve()
    resolved_destination = destination.resolve(strict=False)
    if resolved_destination == resolved_repo or resolved_repo in resolved_destination.parents:
        raise ValueError("project destination must be outside the current repository")
    if destination.is_symlink():
        raise ValueError("project destination cannot be a symlink")
    if destination.exists() and (not destination.is_dir() or any(destination.iterdir())):
        raise ValueError("project destination must be absent or an empty directory")
    return destination


def prepare(repo: Path, revision: str, destination: Path, with_driver: bool = False) -> dict:
    if revision not in REVISIONS:
        raise ValueError(f"revision is not allowlisted: {revision}")
    destination = validate_destination(repo, destination)

    archive_paths = [p for p in ARCHIVE_PATHS if git_path_exists(repo, revision, p)]
    archive = run_git(repo, "archive", "--format=tar", revision, *archive_paths)
    old_assets = tree_blobs(repo, revision, "assets")
    head_assets = tree_blobs(repo, "HEAD", "assets")

    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="save-compat-", dir=destination.parent) as temp:
        stage = Path(temp) / "project"
        stage.mkdir()
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as tar:
            for member in tar.getmembers():
                rel = safe_relative(member.name)
                if member.isdir():
                    (stage / rel).mkdir(parents=True, exist_ok=True)
                elif member.isfile():
                    target = stage / rel
                    target.parent.mkdir(parents=True, exist_ok=True)
                    source = tar.extractfile(member)
                    if source is None:
                        raise ValueError(f"cannot read archive member: {member.name}")
                    target.write_bytes(source.read())
                    target.chmod(member.mode & 0o777)
                else:
                    raise ValueError(f"unsupported archive member type: {member.name}")

        linked = copied = 0
        for rel_text, (mode, old_oid) in old_assets.items():
            rel = safe_relative(rel_text)
            target = stage / "assets" / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            current = repo / "assets" / rel
            if (
                rel_text in head_assets
                and head_assets[rel_text] == (mode, old_oid)
                and worktree_blob_id(current) == old_oid
            ):
                target.symlink_to(os.path.relpath(current, (destination / "assets" / rel).parent))
                linked += 1
            else:
                target.write_bytes(run_git(repo, "cat-file", "blob", old_oid))
                target.chmod(0o755 if mode == "100755" else 0o644)
                copied += 1

        provenance = {
            "revision": revision,
            "commit": run_git(repo, "rev-parse", f"{revision}^{{commit}}").decode().strip(),
            "assets_tree": run_git(repo, "rev-parse", f"{revision}:assets").decode().strip(),
            "current_asset_source": str(repo.resolve()),
            "asset_links": linked,
            "asset_copies": copied,
        }
        if with_driver:
            driver = (repo / "tools/save_compat_driver.cs.txt").read_bytes()
            scratch = stage / "scratch"
            scratch.mkdir()
            (scratch / "SaveCompatDriver.cs").write_bytes(driver)
            (scratch / "SaveCompatDriver.tscn").write_text(
                "[gd_scene load_steps=2 format=3]\n\n"
                '[ext_resource type="Script" path="res://scratch/SaveCompatDriver.cs" id="1"]\n\n'
                '[node name="SaveCompatDriver" type="Node"]\nscript = ExtResource("1")\n'
            )
            provenance["driver_sha256"] = hashlib.sha256(driver).hexdigest()
        (stage / "save-compat-project.json").write_text(
            json.dumps(provenance, indent=2) + "\n", encoding="utf-8"
        )
        if destination.exists():
            destination.rmdir()
        os.replace(stage, destination)
    return provenance


def verify_assets(repo: Path, project: Path) -> dict:
    """Shared links must still resolve to the old blobs after a later main merge."""
    provenance = json.loads((project / "save-compat-project.json").read_text())
    revision = provenance["revision"]
    if revision not in REVISIONS:
        raise ValueError("historical revision is not allowlisted")
    expected = tree_blobs(repo, revision, "assets")
    for relative, (_, oid) in expected.items():
        path = project / "assets" / relative
        data = path.read_bytes()
        actual = hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()
        if actual != oid:
            raise ValueError(f"historical asset changed: {relative}")
    return {"revision": provenance["commit"], "verified_assets": len(expected)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", choices=sorted(REVISIONS))
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--driver", action="store_true", help="include the standalone native save driver")
    parser.add_argument(
        "--verify", action="store_true", help="check every prepared asset against its old blob"
    )
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    if args.verify:
        result = verify_assets(repo, args.project)
    else:
        if args.revision is None:
            parser.error("--revision is required for preparation")
        result = prepare(repo, args.revision, args.project, with_driver=args.driver)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
