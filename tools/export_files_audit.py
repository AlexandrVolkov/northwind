#!/usr/bin/env python3
"""Audit all runtime file reads in Northwind against export_presets.cfg (G179).

Checks every file read by scripts/, remake/, scenes/, and project.godot against
the include_filter and exclude_filter of both export presets (Remake and Port):
  1. Existence and exact case on disk (PCK paths are case-sensitive).
  2. Packaging rule:
     - resource reads (GD.Load, ResourceLoader, scenes): must not be excluded,
       and must be a native Godot resource (.tscn/.tres/.cs/.ogv) or have a
       .import file.
     - raw reads (FileAccess, GameData.Read): must not be excluded, and must
       either match include_filter or have a .import with importer="keep".
  3. No ProjectSettings.GlobalizePath or System.IO calls on res:// paths.
  4. No runtime reads from tests/fixtures/ or docs/.
  5. No Port code (scripts/, scenes/) reading files under remake/.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

NATIVE_RESOURCE_EXTS = {".tscn", ".tres", ".cs", ".gd", ".ogv", ".shader", ".gdshader"}
RES_LITERAL_RE = re.compile(r'"(res://[A-Za-z0-9_./\-]+)"')
RES_INTERP_PREFIX_RE = re.compile(r'\$"(res://[^"]+)"')
GLOBALIZE_RES_RE = re.compile(r'GlobalizePath\s*\(\s*\$?"res://')
SYSTEM_IO_RES_RE = re.compile(r'(?:System\.IO\.)?(?:File|Directory)\.\w+\s*\(\s*\$?"res://')
PORT_REMAKE_REF_RE = re.compile(r'(?:res://remake/|Northwind\.Remake\b)')


@dataclass(frozen=True)
class ExportPreset:
    index: int
    name: str
    features: tuple[str, ...]
    export_filter: str
    include_patterns: tuple[str, ...]
    exclude_patterns: tuple[str, ...]

    def is_excluded(self, rel_path: str) -> bool:
        norm = rel_path.replace("\\", "/")
        return any(fnmatch.fnmatch(norm, pat) for pat in self.exclude_patterns)

    def matches_include(self, rel_path: str) -> bool:
        norm = rel_path.replace("\\", "/")
        base = os.path.basename(norm)
        return any(
            fnmatch.fnmatch(norm, pat) or fnmatch.fnmatch(base, pat)
            for pat in self.include_patterns
        )


@dataclass(frozen=True)
class FileRead:
    path: str          # repo-relative path without res://
    mode: str          # "resource" or "raw"
    scope: str         # "both" (Port+Remake) or "remake"
    source: str        # file or catalog where read originates


@dataclass(frozen=True)
class Violation:
    kind: str
    preset: str
    path: str
    source: str
    detail: str


@dataclass
class AuditReport:
    presets: list[ExportPreset] = field(default_factory=list)
    reads: list[FileRead] = field(default_factory=list)
    violations: list[Violation] = field(default_factory=list)
    port_unused_remake_assets: list[str] = field(default_factory=list)


def parse_export_presets(cfg_path: Path) -> list[ExportPreset]:
    text = cfg_path.read_text(encoding="utf-8")
    sections: dict[int, dict[str, str]] = {}
    current: int | None = None
    for raw in text.splitlines():
        line = raw.strip()
        m = re.match(r"^\[preset\.(\d+)\]$", line)
        if m:
            current = int(m.group(1))
            sections[current] = {}
            continue
        if line.startswith("["):
            current = None
            continue
        if current is not None and "=" in line:
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip()
            if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
                v = v[1:-1]
            sections[current][k] = v

    presets: list[ExportPreset] = []
    for idx in sorted(sections):
        s = sections[idx]
        inc = tuple(p.strip() for p in s.get("include_filter", "").split(",") if p.strip())
        exc = tuple(p.strip() for p in s.get("exclude_filter", "").split(",") if p.strip())
        feats = tuple(p.strip() for p in s.get("custom_features", "").split(",") if p.strip())
        presets.append(
            ExportPreset(
                index=idx,
                name=s.get("name", f"preset.{idx}"),
                features=feats,
                export_filter=s.get("export_filter", ""),
                include_patterns=inc,
                exclude_patterns=exc,
            )
        )
    return presets


def strip_line_comment(line: str) -> str:
    in_str = False
    escaped = False
    for i, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_str:
            escaped = True
            continue
        if ch == '"':
            in_str = not in_str
            continue
        if not in_str and ch == "/" and i + 1 < len(line) and line[i + 1] == "/":
            return line[:i]
    return line


def check_exact_case(root: Path, rel_path: str) -> tuple[bool, str | None]:
    parts = [p for p in rel_path.split("/") if p]
    cur = root
    matched: list[str] = []
    for part in parts:
        try:
            entries = os.listdir(cur)
        except OSError:
            return False, None
        if part in entries:
            matched.append(part)
            cur = cur / part
        else:
            lower = {e.lower(): e for e in entries}
            if part.lower() in lower:
                matched.append(lower[part.lower()])
                cur = cur / lower[part.lower()]
                # resolve remainder if possible
                continue
            return False, None
    actual = "/".join(matched)
    return actual == "/".join(parts), actual


def import_mode(root: Path, rel_path: str) -> str | None:
    imp = root / (rel_path + ".import")
    if not imp.is_file():
        return None
    for line in imp.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(r'^importer="([^"]+)"', line.strip())
        if m:
            return m.group(1)
    return "unknown"


IMPORTED_RESOURCE_EXTS = {".png", ".webp", ".wav", ".ogg", ".mp3", ".woff2", ".ttf", ".otf"}


def classify_line_mode(code: str, rel_path: str) -> str:
    ext = os.path.splitext(rel_path)[1].lower()
    if any(k in code for k in ("FileAccess.", "GameData.Read")):
        return "raw"
    if any(k in code for k in ("GD.Load", "ResourceLoader.", "ChangeSceneToFile", "ext_resource", "main_scene", "Display=")):
        return "resource"
    if ext in NATIVE_RESOURCE_EXTS or ext in IMPORTED_RESOURCE_EXTS:
        return "resource"
    return "raw"


def collect_reads(root: Path) -> tuple[list[FileRead], list[Violation]]:
    reads: list[FileRead] = []
    seen: set[tuple[str, str, str]] = set()
    static_violations: list[Violation] = []

    def add(rel: str, mode: str, scope: str, source: str) -> None:
        rel = rel.lstrip("/")
        if not rel or rel.endswith("/"):
            return
        if (root / rel).is_dir():
            return
        key = (rel, mode, scope)
        if key not in seen:
            seen.add(key)
            reads.append(FileRead(rel, mode, scope, source))

    # 1. Scan source files: scripts/, remake/, scenes/, project.godot
    scan_targets: list[tuple[Path, str]] = []
    for sub, scope in [("scripts", "both"), ("scenes", "both"), ("remake", "remake")]:
        d = root / sub
        if d.is_dir():
            for p in sorted(d.rglob("*")):
                if p.is_file() and p.suffix in {".cs", ".tscn", ".tres"}:
                    scan_targets.append((p, scope))
    proj = root / "project.godot"
    if proj.is_file():
        scan_targets.append((proj, "project"))

    for path, scope in scan_targets:
        rel_src = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")
        for raw_line in text.splitlines():
            code = strip_line_comment(raw_line) if path.suffix == ".cs" else raw_line
            if path.name == "project.godot" and code.lstrip().startswith(";"):
                continue

            if GLOBALIZE_RES_RE.search(code) or SYSTEM_IO_RES_RE.search(code):
                static_violations.append(
                    Violation(
                        "globalized_res",
                        "both" if scope != "remake" else "remake",
                        code.strip(),
                        rel_src,
                        "res:// read via GlobalizePath or System.IO does not work in exported .pck",
                    )
                )

            if scope == "both" and PORT_REMAKE_REF_RE.search(code):
                static_violations.append(
                    Violation(
                        "port_reads_remake",
                        "port",
                        code.strip(),
                        rel_src,
                        "Port code references remake/ or Northwind.Remake",
                    )
                )

            for m in RES_LITERAL_RE.finditer(code):
                rel = m.group(1)[6:]
                if rel.endswith("/"):
                    continue
                if scope == "project":
                    item_scope = "remake" if rel.startswith("remake/") else "both"
                else:
                    item_scope = scope
                mode = classify_line_mode(code, rel)
                add(rel, mode, item_scope, rel_src)
                if rel.startswith(("tests/fixtures/", "docs/")):
                    static_violations.append(
                        Violation(
                            "forbidden_dir",
                            item_scope,
                            rel,
                            rel_src,
                            "Runtime code reads from tests/fixtures/ or docs/",
                        )
                    )

            # Check special helper calls in scripts/OriginalFogGraphics.cs
            if rel_src == "scripts/OriginalFogGraphics.cs":
                for fm in re.finditer(r'ReadPng\(\s*directory\s*\+\s*"/([^"]+)"', code):
                    add(f"assets/imported/visibility/{fm.group(1)}", "raw", "both", rel_src)

            # Check InterfaceData.Screen("...")
            for sm in re.finditer(r'InterfaceData\.Screen\(\s*"([^"]+)"\s*\)', code):
                add(f"assets/imported/interface/{sm.group(1)}.png", "resource", scope, rel_src)
            if "DefeatScreen(" in code and rel_src == "scripts/OriginalMenus.cs":
                for stone in ("stone_a", "stone_b", "stone_c"):
                    add(f"assets/imported/interface/{stone}.png", "resource", "both", rel_src)

            # Check RemakePanel Picture("...") / Cut("...") / LoadFont
            if scope == "remake":
                for pm in re.finditer(r'\b(?:Picture|Cut)\(\s*"([^"]+)"', code):
                    add(f"remake/art/{pm.group(1)}.webp", "resource", "remake", rel_src)
                if "alegreya-sans-cyrillic-" in code:
                    for lang in ("cyrillic", "latin"):
                        for weight in ("500", "800"):
                            add(f"remake/art/alegreya-sans-{lang}-{weight}.woff2", "resource", "remake", rel_src)

    # 2. Dynamic catalog-driven runtime reads (only if catalogs exist in root)
    # 2a. WorldImage.DataFiles
    wi = root / "scripts/WorldImage.cs"
    if wi.is_file():
        m = re.search(r"DataFiles\s*=\s*\[([^\]]+)\]", wi.read_text(encoding="utf-8", errors="replace"))
        if m:
            for nm in re.findall(r'"([^"]+)"', m.group(1)):
                add(f"data/{nm}.json", "raw", "both", "scripts/WorldImage.cs")

    # 2b. Maps (MapAssets): map 1 + assets/imported/maps/*
    if (root / "assets/imported/map.json").is_file():
        add("assets/imported/map.json", "raw", "both", "scripts/MapAssets.cs")
        add("assets/imported/scenario.json", "raw", "both", "scripts/MapAssets.cs")
        add("assets/imported/terrain.png", "resource", "both", "scripts/MapAssets.cs")
    maps_dir = root / "assets/imported/maps"
    if maps_dir.is_dir():
        for sub in sorted(maps_dir.iterdir()):
            if sub.is_dir():
                rel_d = sub.relative_to(root).as_posix()
                add(f"{rel_d}/map.json", "raw", "both", "scripts/MapAssets.cs")
                add(f"{rel_d}/scenario.json", "raw", "both", "scripts/MapAssets.cs")
                add(f"{rel_d}/terrain.png", "resource", "both", "scripts/MapAssets.cs")

    # 2c. JSON asset manifests
    manifests = [
        ("assets/imported/interface/interface.json", "assets/imported/interface/", "both"),
        ("assets/imported/interface/campaign_window.json", "assets/imported/interface/", "both"),
        ("assets/imported/sound/manifest.json", "assets/imported/sound/", "both"),
        ("assets/imported/video/manifest.json", "assets/imported/video/", "both"),
        ("assets/imported/help/manifest.json", "assets/imported/help/", "both"),
        ("assets/imported/diplomacy/manifest.json", "assets/imported/diplomacy/", "both"),
    ]
    for mpath, base, scope in manifests:
        fp = root / mpath
        if not fp.is_file():
            continue
        add(mpath, "raw", scope, mpath)
        data = json.loads(fp.read_text(encoding="utf-8"))

        def walk(obj: object) -> None:
            if isinstance(obj, dict):
                for k, v in obj.items():
                    if (
                        k in ("atlas", "screen", "file", "image")
                        and isinstance(v, str)
                        and "." in v
                        and not v.upper().endswith((".FNT", ".SMK", ".FX", ".SPR", ".PAL"))
                    ):
                        add(base + v, "resource", scope, mpath)
                    elif k == "shifted" and isinstance(v, dict):
                        for sv in v.values():
                            if isinstance(sv, str):
                                add(base + sv, "resource", scope, mpath)
                    else:
                        walk(v)
            elif isinstance(obj, list):
                for item in obj:
                    walk(item)

        walk(data)
        if mpath.endswith("interface.json") and (root / "remake").is_dir():
            for army in data.get("armies", []):
                aid = army.get("army")
                if aid is not None:
                    add(f"remake/art/army0{aid}_portraits.webp", "resource", "remake", "remake/RemakePanel.cs")
                    add(f"remake/art/army0{aid}_buttons.webp", "resource", "remake", "remake/RemakePanel.cs")

    # 2d. battle_frames.json team sheets
    bf = root / "assets/imported/battle_frames.json"
    if bf.is_file():
        for t in json.loads(bf.read_text(encoding="utf-8")).get("team_tables", []):
            add(f"assets/imported/battle_frames_team_{t:02d}.png", "resource", "both", "scripts/SkirmishMain.cs")

    # 2e. observations.json samples
    obs = root / "assets/imported/observations.json"
    if obs.is_file():
        for s in json.loads(obs.read_text(encoding="utf-8")).get("samples", []):
            if s.get("image"):
                add("assets/imported/" + s["image"], "resource", "both", "scripts/ObservationView.cs")

    # 2f. CampaignDos raw SCN/OBE files
    for folder in ("scena", "obe"):
        cdir = root / "assets/imported/campaign" / folder
        if cdir.is_dir():
            for p in sorted(cdir.iterdir()):
                if p.is_file():
                    # CampaignDos.Original uppercases filenames before FileExists/GetFileAsBytes
                    add(f"assets/imported/campaign/{folder}/{p.name.upper()}", "raw", "both", "scripts/SkirmishCampaign.cs")

    # 2g. Credits & work_large textures
    for folder, src in [
        ("assets/imported/credits", "scripts/OriginalMenusCredits.cs"),
        ("assets/imported/work_large", "scripts/SkirmishInventory.cs"),
    ]:
        fdir = root / folder
        if fdir.is_dir():
            for p in sorted(fdir.iterdir()):
                if p.is_file() and p.suffix == ".png":
                    add(f"{folder}/{p.name}", "resource", "both", src)

    # 2h. Remake HD assets (assets/remake/hd)
    hd_dir = root / "assets/remake/hd"
    if hd_dir.is_dir():
        for p in sorted(hd_dir.iterdir()):
            if not p.is_file():
                continue
            rel = p.relative_to(root).as_posix()
            if p.suffix == ".json":
                add(rel, "raw", "remake", "remake/HdPictures.cs")
            elif p.suffix == ".webp":
                add(rel, "resource", "remake", "remake/HdPictures.cs")

    return reads, static_violations


def audit_repo(root: Path) -> AuditReport:
    presets = parse_export_presets(root / "export_presets.cfg")
    reads, violations = collect_reads(root)

    remake_preset = next((p for p in presets if "remake" in p.features), presets[0])
    port_preset = next((p for p in presets if "port" in p.features), presets[-1])

    for read in reads:
        target_presets = [remake_preset, port_preset] if read.scope == "both" else [remake_preset]

        # Check exact existence and case once per read
        ok_case, actual = check_exact_case(root, read.path)
        if not ok_case:
            if actual is not None:
                violations.append(
                    Violation(
                        "case_mismatch",
                        read.scope,
                        read.path,
                        read.source,
                        f"Case mismatch on disk: actual path is {actual}",
                    )
                )
            else:
                violations.append(
                    Violation(
                        "missing_file",
                        read.scope,
                        read.path,
                        read.source,
                        "File does not exist on disk",
                    )
                )
            continue

        ext = os.path.splitext(read.path)[1].lower()
        imp = import_mode(root, read.path)

        for preset in target_presets:
            if preset.is_excluded(read.path):
                violations.append(
                    Violation(
                        "excluded_by_preset",
                        preset.name,
                        read.path,
                        read.source,
                        f"Excluded by exclude_filter of {preset.name}",
                    )
                )
                continue

            if read.mode == "resource":
                if ext not in NATIVE_RESOURCE_EXTS and imp is None:
                    violations.append(
                        Violation(
                            "missing_import",
                            preset.name,
                            read.path,
                            read.source,
                            f"Loaded as Godot resource without .import file ({preset.name})",
                        )
                    )
            else:  # raw FileAccess / GameData.Read
                if not preset.matches_include(read.path) and imp != "keep":
                    detail = (
                        f"Read raw via FileAccess, but {ext or '(no ext)'} is not in include_filter "
                        f"({', '.join(preset.include_patterns)})"
                    )
                    if imp is not None:
                        detail += f" and .import uses importer=\"{imp}\" (raw file is stripped from .pck)"
                    violations.append(
                        Violation(
                            "raw_not_in_include_filter",
                            preset.name,
                            read.path,
                            read.source,
                            detail,
                        )
                    )

    # Check remake-only assets accidentally bundled into Port preset
    unused_in_port: list[str] = []
    assets_remake = root / "assets/remake"
    if assets_remake.is_dir():
        for p in sorted(assets_remake.rglob("*")):
            if p.is_file() and p.suffix in {".webp", ".png", ".json"}:
                rel = p.relative_to(root).as_posix()
                if not port_preset.is_excluded(rel):
                    unused_in_port.append(rel)

    return AuditReport(
        presets=presets,
        reads=reads,
        violations=violations,
        port_unused_remake_assets=unused_in_port,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit runtime file reads against export_presets.cfg")
    parser.add_argument("--root", type=Path, default=Path("."), help="Repository root")
    parser.add_argument("--check", action="store_true", help="Exit non-zero if any violation is found")
    parser.add_argument("--summary", action="store_true", help="Print summary counts")
    args = parser.parse_args(argv)

    report = audit_repo(args.root.resolve())
    if args.summary or not args.check:
        both_reads = sum(1 for r in report.reads if r.scope == "both")
        remake_reads = sum(1 for r in report.reads if r.scope == "remake")
        raw_reads = sum(1 for r in report.reads if r.mode == "raw")
        res_reads = sum(1 for r in report.reads if r.mode == "resource")
        print(f"Presets: {', '.join(f'{p.name} ({p.export_filter})' for p in report.presets)}")
        print(f"Runtime reads: {len(report.reads)} total ({both_reads} Port+Remake, {remake_reads} Remake-only; {res_reads} resource, {raw_reads} raw)")
        print(f"Violations: {len(report.violations)}")
        for v in report.violations:
            print(f"  [{v.kind}] ({v.preset}) {v.path} <- {v.source}: {v.detail}")
        print(f"Port unused remake assets under assets/remake/: {len(report.port_unused_remake_assets)}")

    if args.check and report.violations:
        for v in report.violations:
            print(f"FAIL [{v.kind}] ({v.preset}) {v.path} <- {v.source}: {v.detail}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
