"""Shared input fingerprints and atomic publication for native diagnostic runners."""

import hashlib
import time


def data_fingerprint(project):
    digest = hashlib.sha256()
    paths = sorted((project / "data").rglob("*.json")) + sorted((project / "assets/imported").rglob("*.json"))
    for path in paths:
        digest.update(path.relative_to(project).as_posix().encode())
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def publish(attempt, path, status):
    if status in ("PASS", "EARLY"):
        attempt.replace(path)
    else:
        attempt.replace(path.with_name(path.stem + f".failure-{time.time_ns()}.log"))
