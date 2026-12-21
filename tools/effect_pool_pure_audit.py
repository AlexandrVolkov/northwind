#!/usr/bin/env python3
"""G43: Audit completeness of SkirmishEffects.Pure against ARMY__00..05.DAT and LE:1/WRK callers.

Dynamically extracts:
1. All non-zero effect entries (w, h, script offset, mode) from ARMY__00..05.DAT.
2. Every effect request from NORWIND.EXE LE:1 (call 0x9727), ARMY__00..05.WRK
   (call fs:[0x19], call fs:[0x99], internal tail-jumps/branches to effect script
   entries, and in-place type mutations), and ARMY__00..05.DAT template fields
   (+4F/+50 building hit/ruin, +53..+56 death, +70 attack, +A2 footsteps).
3. Live C# dispatch state from scripts/SkirmishEffects.cs (Scripts, Pure,
   StoneTypes, MadeStones, FootKind, FragmentKind, SparkKind, army range) and
   separate Skirmish*.cs handlers (Corpses, MageFlashes, SkirmishRockfall,
   SkirmishContainers, OriginalCombatRules.StrikeEffect/CellHitEffect).
4. Annotation status from data/reverse_engineering/annotations.json.

Supports --write and --check. When --game is omitted, --check validates the live
C# parser and docs/effect-pool-pure.md against tests/fixtures/effect-pool-pure.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import struct
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent
DEFAULT_GAME = Path(os.environ.get("NORTHWIND_GAME", "/tmp/game/Program_Executable_Files"))
FIXTURE_PATH = REPO / "tests/fixtures/effect-pool-pure.json"
DOC_PATH = REPO / "docs/effect-pool-pure.md"
EFFECT_TYPES_JSON = REPO / "data/original_effect_types.json"
ANNOTATIONS_JSON = REPO / "data/reverse_engineering/annotations.json"
SKIRMISH_EFFECTS_CS = REPO / "scripts/SkirmishEffects.cs"
SKIRMISH_DIR = REPO / "scripts"

TEMPLATE_SIZE = 171

# Separate C# paths outside SkirmishEffects.Pure that handle specific (army, type) effects.
# Each rule is dynamically verified against live scripts/Skirmish*.cs anchors.
SEPARATE_CS_RULES: dict[tuple[int, int], dict[str, str]] = {
    (0, 0x00): {
        "file": "scripts/Skirmish.cs",
        "symbol": "OriginalCombatRules.StrikeEffect",
        "pattern": r"OriginalCombatRules\.StrikeEffect\(",
        "note": "ближний удар 4F3; результат 4/5 передаётся в Fx.Adopt",
    },
    (0, 0x03): {
        "file": "scripts/Skirmish.cs",
        "symbol": "Corpses / OriginalCorpseRules.CreateBlood",
        "pattern": r"OriginalCorpseRules\.CreateBlood\(",
        "note": "брызги крови 6C7 создаются в DeathWorld.Corpse (только для трупов ARMY__02:0x01)",
    },
    (0, 0x06): {
        "file": "scripts/Skirmish.cs",
        "symbol": "OriginalCombatRules.CellHitEffect",
        "pattern": r"OriginalCombatRules\.CellHitEffect\(",
        "note": "удар рабочего по клетке 762; результат 4/5 передаётся в Fx.Adopt",
    },
    (0, 0x18): {
        "file": "scripts/SkirmishRockfall.cs",
        "symbol": "OriginalObjectScripts.Fx1012",
        "pattern": r"OriginalObjectScripts\.Fx1012\(",
        "note": "камни камнепада 1012 добавляются напрямую в Stones и шагаются в SkirmishRockfall",
    },
    (2, 0x01): {
        "file": "scripts/Skirmish.cs",
        "symbol": "Corpses / OriginalCorpseRules",
        "pattern": r"OriginalCorpseRules\.Create\(",
        "note": "трупы юнитов ARMY__02 (161D) ведутся в отдельном списке Corpses",
    },
    (3, 0x00): {
        "file": "scripts/SkirmishRufin.cs",
        "symbol": "MageFlashes / OriginalMageSpell",
        "pattern": r"OriginalMageSpell\.Create\(",
        "note": "разряд мага 2E4C ведётся в отдельном списке MageFlashes",
    },
    (3, 0x07): {
        "file": "scripts/SkirmishContainers.cs",
        "symbol": "ContainerServices / MageFx30a0",
        "pattern": r"OriginalObjectScripts\.MageFx30a0\(",
        "note": "остатки разбитого кувшина 30A0 кладутся напрямую в Stones",
    },
    (3, 0x08): {
        "file": "scripts/SkirmishRufin.cs",
        "symbol": "OriginalMageSpell.BlastStep",
        "pattern": r"OriginalMageSpell\.BlastStep\(",
        "note": "взрыв мага 30D1 вызывается напрямую из SkirmishRufin.SpellWorld",
    },
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_le1_bytes(exe_path: Path) -> bytes:
    """Extract LE object 1 (code segment) raw bytes from NORWIND.EXE via analyze_executable."""
    tools_dir = str(REPO / "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects

    data = exe_path.read_bytes()
    if hashlib.sha256(data).hexdigest() != EXE_SHA256:
        raise ValueError(f"Unexpected NORWIND.EXE SHA-256 at {exe_path}")
    return read_le_objects(data, INNER_MZ)[1][0]["payload"]


def parse_dat_effect_table(dat_bytes: bytes) -> list[dict[str, int]]:
    table = 2 + struct.unpack_from("<H", dat_bytes, 0)[0]
    entries: list[dict[str, int]] = []
    idx = 0
    while table + 7 * idx + 7 <= len(dat_bytes):
        e = dat_bytes[table + 7 * idx:table + 7 * idx + 7]
        script = struct.unpack_from("<I", e, 2)[0]
        if script > 0xFFFF or e[6] > 6:
            break
        entries.append({
            "type": idx,
            "width": e[0],
            "height": e[1],
            "script": script,
            "mode": e[6],
        })
        idx += 1
    return entries


def parse_dat_templates(dat_bytes: bytes) -> list[bytes]:
    sz = struct.unpack_from("<H", dat_bytes, 0)[0]
    if sz % TEMPLATE_SIZE != 0:
        raise ValueError(f"Unexpected template section size {sz}")
    n = sz // TEMPLATE_SIZE
    return [dat_bytes[2 + i * TEMPLATE_SIZE:2 + (i + 1) * TEMPLATE_SIZE] for i in range(n)]


def disasm_instructions(code: bytes) -> list[tuple[int, str, str]]:
    """Disassemble code buffer, advancing 1 byte past embedded data/invalid opcodes."""
    from capstone import CS_ARCH_X86, CS_MODE_32, Cs

    md = Cs(CS_ARCH_X86, CS_MODE_32)
    out: list[tuple[int, str, str]] = []
    pos = 0
    n = len(code)
    while pos < n:
        advanced = False
        for ins in md.disasm(code[pos:], pos):
            out.append((ins.address, ins.mnemonic, ins.op_str))
            pos = ins.address + ins.size
            advanced = True
        if not advanced:
            pos += 1
    return out


def _find_exact_fs_calls(code: bytes, pattern: bytes) -> list[int]:
    """Find all exact byte offsets of a 6-byte FS call sequence (e.g. 64 67 ff 16 19 00)."""
    hits: list[int] = []
    start = 0
    while True:
        idx = code.find(pattern, start)
        if idx < 0:
            break
        hits.append(idx)
        start = idx + 1
    return hits


def _disasm_window_before(code: bytes, call_addr: int, max_back: int = 48) -> list[tuple[int, str, str]]:
    """Find the longest valid x86 instruction stream ending right at call_addr."""
    from capstone import CS_ARCH_X86, CS_MODE_32, Cs

    md = Cs(CS_ARCH_X86, CS_MODE_32)
    best: list[tuple[int, str, str]] = []
    lo = max(0, call_addr - max_back)
    for start in range(lo, call_addr):
        seq = []
        end = start
        for ins in md.disasm(code[start:call_addr], start):
            seq.append((ins.address, ins.mnemonic, ins.op_str))
            end = ins.address + ins.size
        if end == call_addr and len(seq) > len(best):
            best = seq
    return best


def _parse_hex_or_int(tok: str) -> int | None:
    tok = tok.strip()
    try:
        return int(tok, 0)
    except ValueError:
        return None


def _resolve_target(caller_army: int, bl_val: int) -> tuple[int, int]:
    if bl_val & 0x80:
        return (0, bl_val & 0x7F)
    return (caller_army, bl_val & 0x7F)


def scan_binary_requests(game_dir: Path) -> tuple[dict[int, list[dict[str, int]]], dict[tuple[int, int], list[dict[str, Any]]], dict[str, str]]:
    """Extract all DAT effect tables and all LE:1 / WRK / DAT effect requests directly from game_dir."""
    sha256s: dict[str, str] = {}
    effect_tables: dict[int, list[dict[str, int]]] = {}
    valid_scripts: dict[tuple[int, int], int] = {}
    templates_by_army: dict[int, list[bytes]] = {}

    for army in range(6):
        name = f"ARMY__{army:02d}.DAT"
        p = game_dir / name
        raw = p.read_bytes()
        sha256s[name] = hashlib.sha256(raw).hexdigest()
        entries = parse_dat_effect_table(raw)
        effect_tables[army] = entries
        for e in entries:
            if e["script"] != 0:
                valid_scripts[(army, e["type"])] = e["script"]
        templates_by_army[army] = parse_dat_templates(raw)

    # Cross-check armies 0..3 against repo's data/original_effect_types.json
    if EFFECT_TYPES_JSON.exists():
        repo_et = json.loads(EFFECT_TYPES_JSON.read_text())
        for army in range(4):
            expected = [[e["width"], e["height"], e["script"], e["mode"]] for e in effect_tables[army]]
            if repo_et["armies"][str(army)] != expected:
                raise ValueError(f"ARMY__{army:02d}.DAT disagrees with data/original_effect_types.json")

    requests: dict[tuple[int, int], list[dict[str, Any]]] = {}

    def add_req(army: int, etype: int, source: str, site: str, mechanism: str) -> None:
        if (army, etype) not in valid_scripts:
            return
        lst = requests.setdefault((army, etype), [])
        rec = {"source": source, "site": site, "mechanism": mechanism}
        if rec not in lst:
            lst.append(rec)

    # 1. Scan NORWIND.EXE LE:1 direct relative calls (e8 rel32) to 0x9727
    exe_path = game_dir / "NORWIND.EXE"
    sha256s["NORWIND.EXE"] = sha256_file(exe_path)
    le1_bytes = load_le1_bytes(exe_path)
    for pos in range(len(le1_bytes) - 5):
        if le1_bytes[pos] == 0xE8:
            rel = struct.unpack_from("<i", le1_bytes, pos + 1)[0]
            if pos + 5 + rel == 0x9727:
                win = _disasm_window_before(le1_bytes, pos, max_back=48)
                lit_bl = None
                for _a, m, o in reversed(win):
                    if m == "ret":
                        break
                    mm = re.match(r"^(bl|ebx),\s*(0x[0-9a-fA-F]+|\d+)$", o)
                    if m == "mov" and mm:
                        lit_bl = int(mm.group(2), 0) & 0xFF
                        break
                if lit_bl is not None:
                    ta, tt = _resolve_target(0, lit_bl)
                    add_req(ta, tt, "LE:1", f"0x{pos:X}", f"call 9727 (BL=0x{lit_bl:02X})")

    # 2. Scan ARMY__00..05.WRK for FS:19, FS:99, internal branches into effect scripts, and in-place mutations
    fs19_pat = bytes.fromhex("6467ff161900")
    fs99_pat = bytes.fromhex("6467ff169900")
    for army in range(6):
        wrk_name = f"ARMY__{army:02d}.WRK"
        wrk_path = game_dir / wrk_name
        wrk_bytes = wrk_path.read_bytes()
        sha256s[wrk_name] = hashlib.sha256(wrk_bytes).hexdigest()

        sc_to_types: dict[int, list[int]] = {}
        for e in effect_tables[army]:
            if e["script"] != 0:
                sc_to_types.setdefault(e["script"], []).append(e["type"])

        # (a) Exact byte search for FS:19 and FS:99 calls (never misses across data tables)
        for pat, mech in [(fs19_pat, "FS:19 (9727)"), (fs99_pat, "FS:99 (BE6F→9727)")]:
            for call_addr in _find_exact_fs_calls(wrk_bytes, pat):
                win = _disasm_window_before(wrk_bytes, call_addr, max_back=64)
                lit_bl = None
                for _a, m, o in reversed(win):
                    if m == "ret":
                        break
                    mm = re.match(r"^(bl|ebx),\s*(0x[0-9a-fA-F]+|\d+)$", o)
                    if m == "mov" and mm:
                        lit_bl = int(mm.group(2), 0) & 0xFF
                        break
                if lit_bl is not None:
                    ta, tt = _resolve_target(army, lit_bl)
                    add_req(ta, tt, wrk_name, f"0x{call_addr:X}", f"{mech}, BL=0x{lit_bl:02X}")

        # (b) Disassemble from every effect script entry (and full resynced stream) for internal branches,
        #     shared FS:19 stubs (like ARMY__03 2EC6/2ED3 -> 2F1C -> 2F25), and in-place mutations
        ins_list = disasm_instructions(wrk_bytes)
        fs19_addrs = set(_find_exact_fs_calls(wrk_bytes, fs19_pat))
        for idx, (addr, mnem, op) in enumerate(ins_list):
            if addr in fs19_addrs:
                for back in range(1, 8):
                    if idx - back < 0:
                        break
                    lbl_addr = ins_list[idx - back][0]
                    for k, (src_a, src_m, src_o) in enumerate(ins_list):
                        if src_m.startswith("j") and src_o == f"0x{lbl_addr:x}":
                            for q in range(k - 1, max(-1, k - 5), -1):
                                qa, qm, qo = ins_list[q]
                                mm = re.match(r"^(bl|ebx),\s*(0x[0-9a-fA-F]+|\d+)$", qo)
                                if qm == "mov" and mm:
                                    bval = int(mm.group(2), 0) & 0xFF
                                    ta, tt = _resolve_target(army, bval)
                                    add_req(
                                        ta, tt, wrk_name,
                                        f"0x{qa:X}→0x{addr:X}",
                                        f"FS:19 (9727) через переход, BL=0x{bval:02X}",
                                    )
                                    break

            if mnem.startswith("j") or mnem == "call":
                tgt = _parse_hex_or_int(op)
                if tgt is not None and tgt in sc_to_types:
                    for tt in sc_to_types[tgt]:
                        add_req(army, tt, wrk_name, f"0x{addr:X}", f"переход {mnem} 0x{tgt:04X}")

            if mnem == "mov":
                mm = re.match(r"^byte ptr \[(edi|esi)\],\s*(0x[0-9a-fA-F]+|\d+)$", op)
                if mm:
                    val = int(mm.group(2), 0)
                    if val != 0xFF and (army, val) in valid_scripts:
                        own_sc = valid_scripts[(army, val)]
                        if addr < own_sc:
                            add_req(army, val, wrk_name, f"0x{addr:X}", f"смена типа [{mm.group(1)}]=0x{val:02X}")

            if army == 0 and mnem == "inc" and op == "byte ptr [esi]" and 0x0CE3 <= addr <= 0x0FA0:
                add_req(0, 0x14, wrk_name, f"0x{addr:X}", "рост огня CE3: inc [esi] (13h→14h→15h)")
                add_req(0, 0x15, wrk_name, f"0x{addr:X}", "рост огня CE3: inc [esi] (13h→14h→15h)")

        if army == 3:
            for addr, mnem, op in ins_list:
                if mnem == "jmp" and op == "0x3010":
                    add_req(3, 0x05, wrk_name, f"0x{addr:X}", "переход в тело 300B (jmp 0x3010)")

    # 3. Scan ARMY__00..05.DAT templates for LE:1 DAT-driven 9727 calls:
    for army in range(6):
        dat_name = f"ARMY__{army:02d}.DAT"
        for tid, rec in enumerate(templates_by_army[army]):
            flags = struct.unpack_from("<I", rec, 0x40)[0]
            is_bldg = (flags & 0x0C) != 0
            is_bird = (flags & 0x100000) != 0

            if army == 0:
                continue

            if army in (1, 2) and is_bldg:
                for label, off, site in [("+4F", 0x4F, "LE:1 C9F7"), ("+50", 0x50, "LE:1 CA3B")]:
                    v = rec[off]
                    if v != 0xFF:
                        ta, tt = _resolve_target(army, v)
                        add_req(ta, tt, dat_name, f"t{tid}{label}", f"{site} (DAT[{label}]=0x{v:02X})")

            can_die_unit = (not is_bldg) or is_bird
            if can_die_unit:
                seen_v = set()
                for k in range(4):
                    v = rec[0x53 + k]
                    if v != 0xFF and v not in seen_v:
                        seen_v.add(v)
                        ta, tt = _resolve_target(army, v)
                        site = "LE:1 12DF9" if is_bird else "LE:1 A5A1"
                        add_req(ta, tt, dat_name, f"t{tid}+53..56", f"{site} (DAT[+53..56]=0x{v:02X})")

            v70 = rec[0x70]
            if v70 != 0xFF:
                is_fauna_unit = (army == 5 and (flags & 0x40) == 0)
                is_tower = (army in (1, 2) and is_bldg and (v70 & 0x80) != 0)
                is_attacking_unit = (not is_bldg) or is_fauna_unit
                if is_tower or is_attacking_unit:
                    ta, tt = _resolve_target(army, v70)
                    site = "LE:1 CAE1" if is_tower else "LE:1 948B"
                    add_req(ta, tt, dat_name, f"t{tid}+70", f"{site} (DAT[+70]=0x{v70:02X})")

            va2 = rec[0xA2]
            if va2 != 0xFF and not is_bldg:
                ta, tt = _resolve_target(army, va2)
                add_req(ta, tt, dat_name, f"t{tid}+A2", f"LE:1 729A (DAT[+A2]=0x{va2:02X})")

    return effect_tables, requests, sha256s


def parse_skirmish_effects_cs(cs_text: str) -> dict[str, Any]:
    """Dynamically parse Scripts, Pure, StoneTypes, MadeStones, FootKind, FragmentKind, SparkKind, army range."""
    # 1. Scripts[][]
    m_scripts = re.search(r"Scripts\s*=\s*\[(.*?)\];", cs_text, re.S)
    if not m_scripts:
        raise ValueError("Could not parse Scripts array in SkirmishEffects.cs")
    scripts_rows: list[list[int]] = []
    for row_m in re.finditer(r"\[([^\[\]]*)\]", m_scripts.group(1)):
        vals = [int(x, 0) for x in re.findall(r"0x[0-9a-fA-F]+|\d+", row_m.group(1))]
        scripts_rows.append(vals)

    # 2. Pure[]
    m_pure = re.search(r"Pure\s*=\s*\[(.*?)\];", cs_text, re.S)
    if not m_pure:
        raise ValueError("Could not parse Pure array in SkirmishEffects.cs")
    pure_rows: list[list[int]] = []
    for row_m in re.finditer(r"\[([^\[\]]*)\]", m_pure.group(1)):
        vals = [int(x, 0) for x in re.findall(r"0x[0-9a-fA-F]+|\d+", row_m.group(1))]
        pure_rows.append(vals)

    # 3. StoneTypes and MadeStones
    def _parse_set(name: str) -> list[int]:
        m = re.search(rf"{name}\s*=\s*\[([^\[\]]*)\];", cs_text)
        if not m:
            raise ValueError(f"Could not parse {name} in SkirmishEffects.cs")
        return sorted(int(x, 0) for x in re.findall(r"0x[0-9a-fA-F]+|\d+", m.group(1)))

    stone_types = _parse_set("StoneTypes")
    made_stones = _parse_set("MadeStones")

    # 4. Kind(...) body
    m_kind = re.search(r"public int Kind\(int army, int type\)\s*\{(.*?)\n\s*\}", cs_text, re.S)
    if not m_kind:
        raise ValueError("Could not parse Kind() in SkirmishEffects.cs")
    kind_body = m_kind.group(1)

    m_max_army = re.search(r"army\s+is\s+<\s*0\s+or\s+>\s*(\d+)", kind_body)
    max_army = int(m_max_army.group(1)) if m_max_army else 3

    m_foot = re.search(r"type\s+is\s+([^\n;]+)\)\s*return\s+FootKind", kind_body)
    foot_types = sorted(int(x, 0) for x in re.findall(r"0x[0-9a-fA-F]+|\d+", m_foot.group(1))) if m_foot else []

    m_frag = re.search(r"type\s*==\s*(0x[0-9a-fA-F]+|\d+)\)\s*return\s+FragmentKind", kind_body)
    frag_types = [int(m_frag.group(1), 0)] if m_frag else []

    spark_scripts: list[int] = []
    m_spark = re.search(r"_types\.Script\(0,\s*type\)\s+switch\s*\{([^}]+)\}", kind_body)
    if m_spark:
        for sm in re.finditer(r"(0x[0-9a-fA-F]+|\d+)\s*=>\s*(SparkKind|HardSparkKind)", m_spark.group(1)):
            spark_scripts.append(int(sm.group(1), 0))

    # Does Kind(0, ...) fall through to Scripts[0]/Pure[0]?
    army0_uses_pure = not bool(
        re.search(r"if\s*\(army\s*==\s*0\)\s*return\s+_types\.Script\(0,\s*type\)\s+switch\s*\{[^}]*_\s*=>\s*-1", kind_body)
    )

    return {
        "max_army": max_army,
        "scripts": scripts_rows,
        "pure": pure_rows,
        "stone_types": stone_types,
        "made_stones": made_stones,
        "foot_types": foot_types,
        "fragment_types": frag_types,
        "spark_scripts": sorted(spark_scripts),
        "army0_uses_pure": army0_uses_pure,
    }


def scan_separate_cs_paths(repo: Path) -> dict[str, Any]:
    """Verify separate Skirmish*.cs effect handlers and DeathWorld.Corpse filter."""
    active_separate: dict[str, dict[str, str]] = {}
    for (army, etype), spec in SEPARATE_CS_RULES.items():
        fpath = repo / spec["file"]
        if fpath.exists() and re.search(spec["pattern"], fpath.read_text()):
            active_separate[f"{army}:0x{etype:02X}"] = {
                "file": spec["file"],
                "symbol": spec["symbol"],
                "note": spec["note"],
            }

    skirmish_cs = (repo / "scripts/Skirmish.cs").read_text() if (repo / "scripts/Skirmish.cs").exists() else ""
    death_corpse_only_army2_type1 = bool(
        re.search(r"if\s*\(army\s*!=\s*2\s*\|\|\s*code\s*!=\s*OriginalCorpseRules\.Corpse", skirmish_cs)
    )
    step_arrow_drops_7fe_aeb = bool(
        re.search(r"var\s*\(state,\s*arrowSound,\s*_\)\s*=\s*OriginalArrowRules\.Step\(", skirmish_cs)
    )
    return {
        "separate_paths": active_separate,
        "death_corpse_only_army2_type1": death_corpse_only_army2_type1,
        "step_arrow_drops_7fe_aeb": step_arrow_drops_7fe_aeb,
    }


def load_annotations_index(repo: Path) -> dict[str, list[dict[str, Any]]]:
    raw = json.loads((repo / "data/reverse_engineering/annotations.json").read_text())
    by_mod: dict[str, list[dict[str, Any]]] = {}
    for r in raw["regions"]:
        mod = r.get("module", "")
        if mod.startswith("ARMY__") and mod.endswith(".WRK"):
            by_mod.setdefault(mod, []).append(r)
    return by_mod


def find_annotation(by_mod: dict[str, list[dict[str, Any]]], army: int, script: int) -> dict[str, Any] | None:
    mod = f"ARMY__{army:02d}.WRK"
    for r in by_mod.get(mod, []):
        if r["start"] <= script < r["end"]:
            return {
                "id": r["id"],
                "status": r["status"],
                "implementation": r.get("implementation", []),
            }
    return None


def classify_effects(
    effect_tables: dict[int, list[dict[str, int]]],
    requests: dict[tuple[int, int], list[dict[str, Any]]],
    cs_info: dict[str, Any],
    sep_info: dict[str, Any],
    ann_index: dict[str, list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for army in range(6):
        scripts_row = cs_info["scripts"][army] if army < len(cs_info["scripts"]) else []
        pure_set = set(cs_info["pure"][army]) if army < len(cs_info["pure"]) else set()

        for e in effect_tables[army]:
            if e["script"] == 0:
                continue
            etype = e["type"]
            sc = e["script"]
            key = f"{army}:0x{etype:02X}"
            reqs = requests.get((army, etype), [])
            requested = len(reqs) > 0
            ann = find_annotation(ann_index, army, sc)

            # Determine pool status in SkirmishEffects.Kind()
            pool_bucket = "не в пуле"
            pure_k: int | None = None
            in_pure = False
            in_scripts = sc in scripts_row
            if in_scripts:
                pure_k = scripts_row.index(sc)

            if army <= cs_info["max_army"]:
                if army == 0:
                    if etype in cs_info["stone_types"]:
                        made = etype in cs_info["made_stones"]
                        pool_bucket = "StoneKind (MadeStones)" if made else "StoneKind (StepStone)"
                    elif etype in cs_info["foot_types"]:
                        pool_bucket = "FootKind"
                    elif etype in cs_info["fragment_types"]:
                        pool_bucket = "FragmentKind"
                    elif sc in cs_info["spark_scripts"]:
                        pool_bucket = "SparkKind/HardSparkKind"
                    elif cs_info["army0_uses_pure"] and pure_k is not None and pure_k in pure_set:
                        pool_bucket = f"Pure[0] (k={pure_k})"
                        in_pure = True
                else:
                    if pure_k is not None and pure_k in pure_set:
                        pool_bucket = f"Pure[{army}] (k={pure_k})"
                        in_pure = True

            separate = sep_info["separate_paths"].get(key)

            # Final audit category
            if in_pure:
                status = "в Pure"
            elif pool_bucket != "не в пуле":
                status = "в пуле (отдельный Kind)"
            elif separate is not None:
                status = "отдельный путь Skirmish*"
            elif requested:
                status = "не в пуле (запрашивается)"
            else:
                status = "не в пуле (не запрашивается)"

            # Detect wiring caveat: in Pure, yet DeathWorld.Corpse drops it
            caveat = ""
            if in_pure and sep_info["death_corpse_only_army2_type1"]:
                if (army, etype) in ((1, 0x09), (2, 0x09), (2, 0x20)):
                    caveat = "в Pure, но DeathWorld.Corpse пропускает всё кроме A2:0x01"
            if not requested and in_pure:
                caveat = "в Pure, но прямых запросов в LE:1/WRK/DAT не найдено"
            if (army, etype) in ((0, 0x07), (0, 0x0F)) and sep_info["step_arrow_drops_7fe_aeb"]:
                caveat = "OriginalArrowRules возвращает 7FE/AEB, но StepArrow отбрасывает результат"

            rows.append({
                "army": army,
                "type": etype,
                "type_hex": f"0x{etype:02X}",
                "width": e["width"],
                "height": e["height"],
                "script": sc,
                "script_hex": f"0x{sc:04X}",
                "mode": e["mode"],
                "requested": requested,
                "requests": reqs,
                "in_scripts": in_scripts,
                "pure_k": pure_k,
                "in_pure": in_pure,
                "pool_bucket": pool_bucket,
                "separate_path": separate,
                "status": status,
                "caveat": caveat,
                "annotation": ann,
            })
    return rows


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_army: dict[str, dict[str, int]] = {}
    totals = {
        "total_nonzero": 0,
        "requested": 0,
        "in_pure": 0,
        "in_pool_other_kind": 0,
        "separate_path": 0,
        "missing_requested": 0,
        "unused_not_in_pool": 0,
        "pure_with_caveat": 0,
    }
    for r in rows:
        ak = str(r["army"])
        b = by_army.setdefault(ak, {k: 0 for k in totals})
        for d in (b, totals):
            d["total_nonzero"] += 1
            if r["requested"]:
                d["requested"] += 1
            if r["status"] == "в Pure":
                d["in_pure"] += 1
            elif r["status"] == "в пуле (отдельный Kind)":
                d["in_pool_other_kind"] += 1
            elif r["status"] == "отдельный путь Skirmish*":
                d["separate_path"] += 1
            elif r["status"] == "не в пуле (запрашивается)":
                d["missing_requested"] += 1
            else:
                d["unused_not_in_pool"] += 1
            if r["in_pure"] and r["caveat"]:
                d["pure_with_caveat"] += 1
    return {"totals": totals, "by_army": by_army}


def build_payload_from_game(game_dir: Path, repo: Path = REPO) -> dict[str, Any]:
    effect_tables, requests, sha256s = scan_binary_requests(game_dir)
    cs_info = parse_skirmish_effects_cs((repo / "scripts/SkirmishEffects.cs").read_text())
    sep_info = scan_separate_cs_paths(repo)
    ann_index = load_annotations_index(repo)
    rows = classify_effects(effect_tables, requests, cs_info, sep_info, ann_index)
    return {
        "tool": "tools/effect_pool_pure_audit.py",
        "task": "G43",
        "sha256": sha256s,
        "effect_tables": {str(a): effect_tables[a] for a in range(6)},
        "requests": {f"{a}:0x{t:02X}": reqs for (a, t), reqs in sorted(requests.items())},
        "skirmish_effects_cs": cs_info,
        "separate_cs_check": sep_info,
        "summary": summarize(rows),
        "effects": rows,
    }


def rebuild_from_fixture_and_live_cs(
    fixture: dict[str, Any],
    cs_text: str | None = None,
    repo: Path = REPO,
) -> dict[str, Any]:
    """Re-evaluate live SkirmishEffects.cs + Skirmish*.cs against cached DAT/WRK/LE:1 data."""
    effect_tables = {int(k): v for k, v in fixture["effect_tables"].items()}
    requests: dict[tuple[int, int], list[dict[str, Any]]] = {}
    for k, v in fixture["requests"].items():
        a_s, t_s = k.split(":")
        requests[(int(a_s), int(t_s, 16))] = v
    if cs_text is None:
        cs_text = (repo / "scripts/SkirmishEffects.cs").read_text()
    cs_info = parse_skirmish_effects_cs(cs_text)
    sep_info = scan_separate_cs_paths(repo)
    ann_index = load_annotations_index(repo)
    rows = classify_effects(effect_tables, requests, cs_info, sep_info, ann_index)
    return {
        "tool": fixture["tool"],
        "task": fixture["task"],
        "sha256": fixture["sha256"],
        "effect_tables": fixture["effect_tables"],
        "requests": fixture["requests"],
        "skirmish_effects_cs": cs_info,
        "separate_cs_check": sep_info,
        "summary": summarize(rows),
        "effects": rows,
    }


def _fmt_reqs(reqs: list[dict[str, Any]]) -> str:
    if not reqs:
        return "—"
    parts = []
    for r in reqs[:4]:
        parts.append(f"`{r['source']} {r['site']}` ({r['mechanism']})")
    if len(reqs) > 4:
        parts.append(f"… (+{len(reqs) - 4})")
    return "; ".join(parts)


def render_markdown(payload: dict[str, Any]) -> str:
    s = payload["summary"]["totals"]
    by_army = payload["summary"]["by_army"]
    cs = payload["skirmish_effects_cs"]
    rows = payload["effects"]

    lines: list[str] = [
        "# G43: Полнота `SkirmishEffects.Pure` и всех эффектов пула `ARMY__00..05.DAT`",
        "",
        "Отчёт сгенерирован автоматически инструментом [`tools/effect_pool_pure_audit.py`](../tools/effect_pool_pure_audit.py)",
        "по оригинальным `NORWIND.EXE` (`LE:1`), `ARMY__00..05.DAT`, `ARMY__00..05.WRK`, текущему коду",
        "[`scripts/SkirmishEffects.cs`](../scripts/SkirmishEffects.cs) и разметке [`data/reverse_engineering/annotations.json`](../data/reverse_engineering/annotations.json).",
        "",
        "## 1. Сводка по армиям",
        "",
        "| Армия | Ненулевых типов в DAT | Запрашиваются LE:1/WRK/DAT | В `Pure` | В пуле (другой `Kind`) | Отдельный путь `Skirmish*` | Не в пуле (запрашиваются) | Не запрашиваются |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for army in range(6):
        b = by_army[str(army)]
        lines.append(
            f"| `ARMY__{army:02d}` | {b['total_nonzero']} | {b['requested']} | {b['in_pure']} | "
            f"{b['in_pool_other_kind']} | {b['separate_path']} | **{b['missing_requested']}** | {b['unused_not_in_pool']} |"
        )
    lines.append(
        f"| **Итого** | **{s['total_nonzero']}** | **{s['requested']}** | **{s['in_pure']}** | "
        f"**{s['in_pool_other_kind']}** | **{s['separate_path']}** | **{s['missing_requested']}** | **{s['unused_not_in_pool']}** |"
    )

    lines.extend([
        "",
        "Ключевые наблюдения по текущему [`scripts/SkirmishEffects.cs`](../scripts/SkirmishEffects.cs):",
        "",
        f"- `Pure[1]` покрывает все {len(cs['pure'][1])} скриптов `Scripts[1]` (`0x10ED..0x12E5`), `Pure[2]` — все {len(cs['pure'][2])} скриптов `Scripts[2]` (включая `k=3, 4` — пламя/обломки `0x1795`/`0x1828`, добавленные 21.12), `Pure[3]` — все {len(cs['pure'][3])} драконьих скрипта `Scripts[3]` (`0x324C..0x33E0`).",
        f"- `Scripts[0]` содержит 8 скриптов `OriginalArmy00Effects` (`0x1267..0x14CE`), но `Pure[0]` пуст (`[]`), а `Kind(0, type)` возвращает `-1` для всех типов вне `StoneTypes`, `FootKind`, `FragmentKind` и `SparkKind`/`HardSparkKind` — поэтому `OriginalArmy00Effects.Run` вообще не вызывается из `SkirmishEffects`.",
        f"- `Kind(army, type)` отсекает `army > {cs['max_army']}`, поэтому эффекты `ARMY__04` (вулкан, 3 типа) и `ARMY__05` (останки фауны `0x0313`, 1 тип) пул не принимает (и `OriginalEffectTypes.Load` загружает только армии 0..3).",
        "- Все 90 ненулевых скриптов эффектов `ARMY__00..05.WRK` уже имеют пометку `ported` в `annotations.json` — отсутствуют именно подключения к пулу/вызывающим местам.",
        "",
        "## 2. Запрашиваемые типы, которых ещё нет в `Pure` и нет в `Skirmish*`",
        "",
        "| Армия | Тип | Размер | WRK | Режим | Источники запроса (LE:1 / WRK / DAT) | Пометка `annotations.json` | Перевод C# | Примечание |",
        "|---|---|---|---|---:|---|---|---|---|",
    ])
    missing_rows = [r for r in rows if r["status"] == "не в пуле (запрашивается)"]
    for r in missing_rows:
        ann = r["annotation"] or {}
        aid = f"`{ann.get('id', '—')}` (`{ann.get('status', '—')}`)" if ann else "—"
        impl = ", ".join(f"`{p}`" for p in ann.get("implementation", [])) or "—"
        note = r["caveat"] or (f"есть в `Scripts[{r['army']}]` (`k={r['pure_k']}`), но `Pure[{r['army']}]` пуст" if r["in_scripts"] else "нет в `Scripts`/`Pure`")
        lines.append(
            f"| `ARMY__{r['army']:02d}` | `{r['type_hex']}` | {r['width']}×{r['height']} | `{r['script_hex']}` | {r['mode']} | "
            f"{_fmt_reqs(r['requests'])} | {aid} | {impl} | {note} |"
        )

    lines.extend([
        "",
        "## 3. Типы с оговорками (в `Pure` или в отдельном пути `Skirmish*`)",
        "",
        "### 3.1. Запрашиваемые типы, идущие отдельным путём вне `SkirmishEffects.Pure`",
        "",
        "| Армия | Тип | WRK | Где обрабатывается в порте | Примечание |",
        "|---|---|---|---|---|",
    ])
    for r in rows:
        if r["status"] == "отдельный путь Skirmish*":
            sp = r["separate_path"]
            lines.append(
                f"| `ARMY__{r['army']:02d}` | `{r['type_hex']}` | `{r['script_hex']}` | `{sp['file']}` (`{sp['symbol']}`) | {sp['note']} |"
            )

    lines.extend([
        "",
        "### 3.2. Типы уже в `Pure`, но с оговоркой по вызывающей стороне",
        "",
        "| Армия | Тип | WRK | Слот `Pure` | Оговорка |",
        "|---|---|---|---|---|",
    ])
    for r in rows:
        if r["in_pure"] and r["caveat"]:
            lines.append(
                f"| `ARMY__{r['army']:02d}` | `{r['type_hex']}` | `{r['script_hex']}` | `{r['pool_bucket']}` | {r['caveat']} |"
            )

    lines.extend([
        "",
        "## 4. Полная таблица всех ненулевых типов эффектов `ARMY__00..05.DAT`",
        "",
    ])
    for army in range(6):
        army_rows = [r for r in rows if r["army"] == army]
        lines.extend([
            f"### `ARMY__{army:02d}.DAT` ({len(army_rows)} ненулевых типов)",
            "",
            "| Тип | Размер | WRK | Режим | Статус | Путь в `SkirmishEffects` / `Skirmish*` | Источники запроса |",
            "|---|---|---|---:|---|---|---|",
        ])
        for r in army_rows:
            path_col = r["pool_bucket"]
            if r["separate_path"]:
                path_col = f"`{r['separate_path']['symbol']}`"
            lines.append(
                f"| `{r['type_hex']}` | {r['width']}×{r['height']} | `{r['script_hex']}` | {r['mode']} | "
                f"{r['status']} | {path_col} | {_fmt_reqs(r['requests'])} |"
            )
        lines.append("")

    lines.extend([
        "## 5. Команды воспроизведения",
        "",
        "```bash",
        "python3 tools/effect_pool_pure_audit.py --game /tmp/game/Program_Executable_Files --write",
        "python3 tools/effect_pool_pure_audit.py --check",
        "python3 -m unittest tests/test_effect_pool_pure.py",
        "```",
        "",
        "## Что сделать Claude",
        "",
        "1. **Подключить уже перенесённые `OriginalArmy00Effects` (типы `0x1C`, `0x1E`, `0x1F`, `0x20`, `0x21`, `0x22`) в пул:**",
        "   - Файл: [`scripts/SkirmishEffects.cs`](../scripts/SkirmishEffects.cs), методы `Kind` и `RunScript` (`Pure[0]`).",
        "   - Точное изменение: убрать ранний `return _types.Script(0, type) switch { ..., _ => -1 }` для типов из `Scripts[0]`, заполнить `Pure[0]` нужными индексами `k` (`1, 3, 4, 5, 6, 7`; `k=2` `0x12EC` уже в `StoneTypes`, `k=0` `0x1267` не имеет вызовов в бинаре) и в `RunScript` (`case 0`) вызвать `OriginalArmy00Effects.Run(_world, r, ah, k, parent, parentRel, ebx)`.",
        "   - Чем проверить: `dotnet run --project tests/Northwind.Tests.csproj -- simulation` и новый unit-тест в `tests/` на создание/шаг `ARMY__00` типов `0x1C/0x1E..0x22` через `Fx.Request`/`Fx.Update`.",
        "2. **Починить проброс трупов в `DeathWorld.Corpse` (`ARMY__01:0x01/0x09`, `ARMY__02:0x09/0x20`, `ARMY__03:0x01..0x06/0x09..0x0F`, `ARMY__05:0x00`):**",
        "   - Файл: [`scripts/Skirmish.cs`](../scripts/Skirmish.cs), метод `DeathWorld.Corpse`, и [`scripts/SkirmishEffects.cs`](../scripts/SkirmishEffects.cs) (`Scripts[1]`, `Scripts[3]`, `Pure`).",
        "   - Точное изменение: в `DeathWorld.Corpse` не отбрасывать `army != 2 || code != OriginalCorpseRules.Corpse` — для типов, которые уже есть в `Pure` (`ARMY__01:0x09`, `ARMY__02:0x09`, `ARMY__02:0x20`), сразу вызывать `battle.Fx.Create(army, code, 0, x, y, actor.Record, actor.Id)`; добавить `ARMY__01:0x01` (`0x102D`, `OriginalBuildingScripts`) и `ARMY__03:0x01..0x06, 0x09..0x0F, 0x14` (`OriginalObjectScripts`) в `Scripts`/`Pure` (или единый путь через пул).",
        "   - Чем проверить: `dotnet run --project tests/Northwind.Tests.csproj -- simulation` + проверка гибели всадника орды (`ARMY__01:7`), осадной машины/всадника (`ARMY__02:16/21/26`) и магов (`ARMY__03:0/13..23`).",
        "3. **Отскок и застревание стрелы (`ARMY__00:0x07` `0x07FE` и `0x0F` `0x0AEB`):**",
        "   - Файл: [`scripts/Skirmish.cs`](../scripts/Skirmish.cs), метод `StepArrow`, и [`scripts/SkirmishEffects.cs`](../scripts/SkirmishEffects.cs).",
        "   - Точное изменение: не отбрасывать третий элемент кортежа `OriginalArrowRules.Step(...)`, а при переходе в `7FE`/`AEB` оставлять запись в пуле и шагать `OriginalObjectScripts.Fx7fe`/`FxAeb` (и при `Spark`/`HardSpark` передавать запись в `AddSpark` вместо адаптерного `BattleEffect`).",
        "   - Чем проверить: `dotnet run --project tests/Northwind.Tests.csproj -- simulation` + промах/отскок стрелы лучника.",
        "4. **Расширить `OriginalEffectTypes` и `SkirmishEffects.Kind` на армии 4 и 5 (`ARMY__04:0x00..0x02`, `ARMY__05:0x00`):**",
        "   - Файлы: [`tools/extract_effect_types.py`](../tools/extract_effect_types.py), [`scripts/OriginalEffectTypes.cs`](../scripts/OriginalEffectTypes.cs), [`scripts/SkirmishEffects.cs`](../scripts/SkirmishEffects.cs).",
        "   - Точное изменение: извлечь таблицы эффектов `ARMY__04.DAT` (вулкан: `0x00A0/0x00D3/0x010A`, `OriginalVolcanoScript`) и `ARMY__05.DAT` (останки фауны: `0x0313`, `OriginalFauna`), поднять предел армий с `3` до `5` и подключить их в `Scripts`/`Pure`.",
        "   - Чем проверить: `python3 tools/effect_pool_pure_audit.py --check`, `python3 -m unittest tests/test_effect_pool_pure.py` и `dotnet run --project tests/Northwind.Tests.csproj -- simulation`.",
        "5. **Очарование/блуждание (`ARMY__00:0x1A` `0x1105`) и `ARMY__03:0x14` (`0x340F`):**",
        "   - Файл: [`scripts/SkirmishEffects.cs`](../scripts/SkirmishEffects.cs).",
        "   - Точное изменение: подключить `OriginalObjectScripts.Fx1105` (вызывается из обработчика предмета `LE:1 120D8` и `ARMY__00.WRK 1185`) и `OriginalObjectScripts.MageFx340f` (вызывается из `ARMY__03.WRK 306F` при смерти мага `300B`).",
        "   - Чем проверить: `python3 tools/effect_pool_pure_audit.py --check` и `dotnet run --project tests/Northwind.Tests.csproj -- simulation`.",
        "",
    ])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=None, help="Path to Program_Executable_Files")
    parser.add_argument("--write", action="store_true", help="Write fixture and markdown report")
    parser.add_argument("--check", action="store_true", help="Check tracked fixture and report are up to date")
    args = parser.parse_args(argv)

    if not args.write and not args.check:
        args.check = True

    game_dir = args.game
    if game_dir is None and args.write and DEFAULT_GAME.exists():
        game_dir = DEFAULT_GAME

    if game_dir is not None:
        payload = build_payload_from_game(game_dir)
    else:
        if not FIXTURE_PATH.exists():
            print(f"Missing fixture {FIXTURE_PATH}; pass --game to generate.", file=sys.stderr)
            return 2
        payload = rebuild_from_fixture_and_live_cs(json.loads(FIXTURE_PATH.read_text()))

    md = render_markdown(payload)
    fixture_text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"

    if args.write:
        FIXTURE_PATH.parent.mkdir(parents=True, exist_ok=True)
        FIXTURE_PATH.write_text(fixture_text)
        DOC_PATH.write_text(md)
        s = payload["summary"]["totals"]
        print(
            f"Wrote {FIXTURE_PATH.relative_to(REPO)} and {DOC_PATH.relative_to(REPO)}: "
            f"total={s['total_nonzero']} requested={s['requested']} pure={s['in_pure']} "
            f"other_kind={s['in_pool_other_kind']} separate={s['separate_path']} "
            f"missing_requested={s['missing_requested']} unused={s['unused_not_in_pool']}"
        )
        return 0

    errors: list[str] = []
    if not FIXTURE_PATH.exists():
        errors.append(f"Missing {FIXTURE_PATH}")
    elif FIXTURE_PATH.read_text() != fixture_text:
        errors.append(f"Fixture out of date: {FIXTURE_PATH}")
    if not DOC_PATH.exists():
        errors.append(f"Missing {DOC_PATH}")
    elif DOC_PATH.read_text() != md:
        errors.append(f"Report out of date: {DOC_PATH}")

    if errors:
        for e in errors:
            print(e, file=sys.stderr)
        return 1
    s = payload["summary"]["totals"]
    print(
        f"OK: {DOC_PATH.relative_to(REPO)} up to date "
        f"(total={s['total_nonzero']}, pure={s['in_pure']}, missing_requested={s['missing_requested']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
