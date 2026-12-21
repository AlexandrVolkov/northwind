#!/usr/bin/env python3
"""G61: Reusable in-process and build/ disk cache for parsed game-file metadata.

Caches analyze(game) reports under build/game_parse_cache/ (gitignored) keyed by
actual SHA-256 digests of the source files in game_dir, so sabotage tests that
mutate any EXE/DAT/WRK byte automatically miss the cache and stay 100% honest.

Never writes raw EXE/DAT/WRK binaries to the repo tree.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

from analyze_executable import INNER_MZ, analyze, read_le_objects  # noqa: E402

CACHE_DIR = ROOT / "build" / "game_parse_cache"
_MEM_ANALYZE: dict[str, tuple[dict[str, Any], bytes]] = {}
_MEM_LE: dict[str, tuple[int, list[dict[str, Any]]]] = {}


def _source_key(game_dir: Path) -> str:
    """Compute a content-addressed fingerprint over NORWIND.EXE and ARMY__00..05.{DAT,WRK}."""
    h = hashlib.sha256()
    for name in ("NORWIND.EXE", *(f"ARMY__0{i}.DAT" for i in range(6)), *(f"ARMY__0{i}.WRK" for i in range(6))):
        p = game_dir / name
        if p.is_file():
            st = p.stat()
            h.update(f"{name}:{st.st_size}:".encode("ascii"))
            h.update(p.read_bytes())
        else:
            h.update(f"{name}:MISSING;".encode("ascii"))
    return h.hexdigest()


def cached_analyze(game_dir: Path, cache_dir: Path = CACHE_DIR) -> tuple[dict[str, Any], bytes]:
    """Return (report, le1_code) with content-addressed in-process + metadata JSON cache."""
    key = _source_key(game_dir)
    hit = _MEM_ANALYZE.get(key)
    if hit is not None:
        return hit

    cache_dir.mkdir(parents=True, exist_ok=True)
    rep_path = cache_dir / f"analyze-{key[:16]}.json"
    if rep_path.is_file():
        report = json.loads(rep_path.read_text(encoding="utf-8"))
        exe_bytes = (game_dir / "NORWIND.EXE").read_bytes()
        _, objs = cached_read_le_objects(exe_bytes)
        code = next(o["payload"] for o in objs if o["index"] == 1)
        _MEM_ANALYZE[key] = (report, code)
        return report, code

    report, code = analyze(game_dir)
    rep_path.write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
    _MEM_ANALYZE[key] = (report, code)
    return report, code


def cached_read_le_objects(exe_bytes: bytes) -> tuple[int, list[dict[str, Any]]]:
    """Return (le_offset, objects) with in-process content-addressed cache."""
    key = hashlib.sha256(exe_bytes).hexdigest()
    hit = _MEM_LE.get(key)
    if hit is not None:
        return hit
    res = read_le_objects(exe_bytes, INNER_MZ)
    _MEM_LE[key] = res
    return res


def clear_memory_cache() -> None:
    _MEM_ANALYZE.clear()
    _MEM_LE.clear()
