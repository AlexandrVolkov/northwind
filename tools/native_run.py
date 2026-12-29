"""Shared input fingerprints and atomic publication for native diagnostic runners."""

import hashlib
import gzip
import time


def read_log(path):
    if path.suffix == ".gz":
        return gzip.decompress(path.read_bytes()).decode()
    try:
        return path.read_text()
    except FileNotFoundError:
        return gzip.decompress(path.with_name(path.name + ".gz").read_bytes()).decode()


def compress_log(path):
    """Atomically store a byte-identical completed log as gzip, then remove its duplicate."""
    data = path.read_bytes()
    packed = gzip.compress(data, compresslevel=6, mtime=0)
    if gzip.decompress(packed) != data:
        raise ValueError("native log compression changed its contents")
    output = path.with_name(path.name + ".gz")
    temporary = output.with_name(output.name + ".tmp")
    temporary.write_bytes(packed)
    temporary.replace(output)
    if path.read_bytes() != data:
        raise ValueError("native log changed during archival")
    path.unlink()
    return output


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
