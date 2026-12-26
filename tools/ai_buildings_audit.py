#!/usr/bin/env python3
"""G154: Audit every AI-built structure across maps 1-10 over 3000 full native 319F..3221 updates.

Runs the real DOS loader (285E -> 3396 -> 2D9E -> FC63) and full frame loop (319F..3221) in
Unicorn without player orders for maps 1..10, recording every new building placed by AI
(LE:1 B163 -> A758 with ZF=1 and LE:1 235F5 -> A758 with ZF=1):
  - map, participant, update (42BB pass 1..3000), frame (319F step 0..5999)
  - army, template, template name
  - cell [x, y]
  - stores_before [metal, wood, gold, free_people] captured before AFDB B0D7..B0E6 deducts cost
  - choice_addr (exact LE:1 call site that queued the build order into +34F via 1EB05, or 235F5)

Also provides --compare-port <port_log.json> to compare a port building log against the x86
oracle and print the first difference per (map, participant).

Paths are resolved from NORTHWIND_GAME (or --game); no hardcoded /tmp paths.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

FIXTURE_PATH = ROOT / "tests" / "fixtures" / "ai-buildings.json"
DOC_PATH = ROOT / "docs" / "ai-buildings.md"
TEMPLATES_PATH = ROOT / "assets" / "imported" / "templates.json"

HEROES: dict[int, int] = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0, 6: 0, 7: 1, 8: 0, 9: 2, 10: 0}
DEFAULT_UPDATES = 3000
FB_BASE = 0x5000000

# Verified LE:1 call-site descriptions for +34F order insertions and direct 23551 build
CHOICE_LABELS: dict[str, str] = {
    "LE1:1F294": "1F078 (отряд)",
    "LE1:1FA9A": "1FA01 (мост для отряда)",
    "LE1:20A2E": "209B0 (гарнизон)",
    "LE1:20E62": "20DD0 (военная заявка)",
    "LE1:21058": "20DD0 (казарма/конюшня/завод)",
    "LE1:21264": "20DD0 (военное здание)",
    "LE1:21370": "20DD0 (укрепление)",
    "LE1:220B1": "21E99 (ферма)",
    "LE1:22198": "21E99 (экономика)",
    "LE1:2223D": "221AE (рабочие/экономика)",
    "LE1:222D3": "221AE (шахта)",
    "LE1:22351": "221AE (лесопилка/ресурсы)",
    "LE1:2237F": "221AE (лесопилка)",
    "LE1:22890": "227C7 (зависимость дерева технологий)",
    "LE1:22B49": "227C7 (промежуточный заказ)",
    "LE1:22BC2": "227C7 (повторный заказ)",
    "LE1:235F5": "23551 (восстановление замка)",
    "LE1:23657": "23551 (церковь/храм)",
    "LE1:23C7B": "23C11 (лаборатория)",
    "LE1:23D03": "23C11 (завод)",
}

# Real LE:1 instruction mutations for sabotage verification (never mutating JSON fixture)
# Each entry: (name, map_num, updates, le1_offset, expected_bytes, patch_bytes)
SABOTAGE_CASES: list[tuple[str, int, int, int, bytes, bytes]] = [
    ("nop_23d03_map1", 1, 350, 0x23D03, bytes.fromhex("e854aeffff"), b"\x90" * 5),
    ("nop_23c7b_map2", 2, 350, 0x23C7B, bytes.fromhex("e8dcaeffff"), b"\x90" * 5),
    ("nop_2237f_map3", 3, 350, 0x2237F, bytes.fromhex("e8d8c7ffff"), b"\x90" * 5),
]


def resolve_game_dir(arg: str | None = None) -> Path | None:
    val = arg or os.environ.get("NORTHWIND_GAME")
    if not val:
        return None
    p = Path(val)
    if not (p / "NORWIND.EXE").is_file():
        raise FileNotFoundError(f"NORWIND.EXE not found under {p}")
    return p


def load_template_names() -> dict[tuple[int, int], str]:
    data = json.loads(TEMPLATES_PATH.read_text(encoding="utf-8"))
    out: dict[tuple[int, int], str] = {}
    for army_idx in range(6):
        key = f"ARMY__{army_idx:02d}.DAT"
        army_data = data.get("armies", {}).get(key, {})
        for tmpl in army_data.get("templates", []):
            out[(army_idx, int(tmpl["template_index"]))] = str(tmpl["name"])
    return out


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_map_oracle(
    game: Path,
    map_num: int,
    updates: int = DEFAULT_UPDATES,
    mutation: tuple[int, bytes, bytes] | None = None,
) -> dict[str, Any]:
    """Execute full 319F..3221 frames for `updates` 42BB updates on `map_num` and log AI buildings."""
    from unicorn import UC_HOOK_CODE
    from unicorn.x86_const import (
        UC_X86_REG_EAX,
        UC_X86_REG_EBX,
        UC_X86_REG_ECX,
        UC_X86_REG_EDI,
        UC_X86_REG_EFLAGS,
        UC_X86_REG_EIP,
        UC_X86_REG_ESI,
        UC_X86_REG_ESP,
    )
    import verify_campaign_revisit as core
    from campaign_runtime import initializer, run
    from scenario_full_load import L3
    from verify_campaign_marks import BASE
    from verify_start_phantom import BOUNDARIES

    tmpl_names = load_template_names()
    player = HEROES[map_num]
    base_init = initializer(game)

    def my_init(cpu, case):
        base_init(cpu, case)
        # Zero SCENA read buffer at 0x30000 (prevents 0xA5 sentinel past SCENA_05.SCN EOF leaking into slot 8 inventory)
        cpu.mem_write(0x30000, bytes(4096))

    events: list[dict[str, Any]] = []
    meta: dict[str, Any] = {}

    def observe(cpu, state, case, pl, place):
        run(cpu, 0x1E6C2)
        cpu.mem_map(FB_BASE, 0x100000)
        cpu.mem_write(0x68E, struct.pack("<I", FB_BASE))

        for at in list(BOUNDARIES) + [0xC06E, 0xC0A4]:
            cpu.mem_write(BASE + at, b"\xc3")

        if mutation is not None:
            m_off, m_old, m_new = mutation
            cur = bytes(cpu.mem_read(BASE + m_off, len(m_old)))
            if cur != m_old:
                raise ValueError(f"Mutation guard failed at LE1:{m_off:X}: got {cur.hex()}, expected {m_old.hex()}")
            cpu.mem_write(BASE + m_off, m_new)

        cpu.mem_write(0x19EB, bytes(3))
        read = lambda a, n: bytes(cpu.mem_read(a, n))
        u32 = lambda a: struct.unpack("<I", read(a, 4))[0]

        count = read(0x6C6, 1)[0]
        slot_origin: dict[int, tuple[int, int, int]] = {}   # +34F entry ptr -> (caller_off, order_kind, tag)
        builder_origin: dict[int, tuple[int, int]] = {}     # builder ptr -> (choice_off, tag)
        afdb_stores_before: dict[int, list[int]] = {}       # owner -> [metal, wood, gold, free_people] before B0D7
        cur_frame = [0]
        cur_upd = [0]

        def on_1eb05(uc, pc, sz, _):
            edi = uc.reg_read(UC_X86_REG_EDI)
            caller = u32(uc.reg_read(UC_X86_REG_ESP)) - BASE - 5
            al = uc.reg_read(UC_X86_REG_EAX) & 0xFF
            bl = uc.reg_read(UC_X86_REG_EBX) & 0xFF
            slot_origin[edi] = (caller, al, bl)

        def on_22f82(uc, pc, sz, _):
            esi = uc.reg_read(UC_X86_REG_ESI)
            entry_ptr = u32(L3 + 0xED28)
            orig = slot_origin.get(entry_ptr)
            if orig is not None:
                builder_origin[esi] = (orig[0], orig[2])
            else:
                builder_origin[esi] = (0x229CF, 0)

        def on_b0d1(uc, pc, sz, _):
            ecx = uc.reg_read(UC_X86_REG_ECX)
            esi = uc.reg_read(UC_X86_REG_ESI)
            owner = read(esi + 3, 1)[0]
            afdb_stores_before[owner] = [u32(ecx + f) for f in (0x18, 0x1C, 0x20, 0x24)]

        def on_b168(uc, pc, sz, _):
            # Right after B163 call 0xA758: ZF=1 (bit 6 of EFLAGS) means new building succeeded
            if (uc.reg_read(UC_X86_REG_EFLAGS) & 0x40) == 0:
                return
            edi = uc.reg_read(UC_X86_REG_EDI)
            esi = uc.reg_read(UC_X86_REG_ESI)
            r = read(edi, 0x20)
            army, owner, tmpl = r[0], r[3], r[0x0E]
            x, y = struct.unpack_from("<II", r, 4)
            stores = afdb_stores_before.get(owner) or [u32(0x97A + owner * 245 + f) for f in (0x18, 0x1C, 0x20, 0x24)]
            bo = builder_origin.get(esi)
            choice_addr = f"LE1:{bo[0]:X}" if bo else "LE1:AFDB"
            order_tag = f"0x{bo[1]:02X}" if bo else None
            events.append(
                {
                    "map": map_num,
                    "participant": owner,
                    "update": cur_upd[0],
                    "frame": cur_frame[0],
                    "army": army,
                    "template": tmpl,
                    "name": tmpl_names.get((army, tmpl), f"A{army}:{tmpl}"),
                    "cell": [x >> 5, y >> 5],
                    "stores_before": stores,
                    "choice_addr": choice_addr,
                    "order_tag": order_tag,
                }
            )

        def on_235fa(uc, pc, sz, _):
            if (uc.reg_read(UC_X86_REG_EFLAGS) & 0x40) == 0:
                return
            edi = uc.reg_read(UC_X86_REG_EDI)
            r = read(edi, 0x20)
            army, owner, tmpl = r[0], r[3], r[0x0E]
            x, y = struct.unpack_from("<II", r, 4)
            stores = [u32(0x97A + owner * 245 + f) for f in (0x18, 0x1C, 0x20, 0x24)]
            events.append(
                {
                    "map": map_num,
                    "participant": owner,
                    "update": cur_upd[0],
                    "frame": cur_frame[0],
                    "army": army,
                    "template": tmpl,
                    "name": tmpl_names.get((army, tmpl), f"A{army}:{tmpl}"),
                    "cell": [x >> 5, y >> 5],
                    "stores_before": stores,
                    "choice_addr": "LE1:235F5",
                    "order_tag": None,
                }
            )

        hooks = [
            cpu.hook_add(UC_HOOK_CODE, on_1eb05, begin=BASE + 0x1EB05, end=BASE + 0x1EB05),
            cpu.hook_add(UC_HOOK_CODE, on_22f82, begin=BASE + 0x22F82, end=BASE + 0x22F82),
            cpu.hook_add(UC_HOOK_CODE, on_b0d1, begin=BASE + 0xB0D1, end=BASE + 0xB0D1),
            cpu.hook_add(UC_HOOK_CODE, on_b168, begin=BASE + 0xB168, end=BASE + 0xB168),
            cpu.hook_add(UC_HOOK_CODE, on_235fa, begin=BASE + 0x235FA, end=BASE + 0x235FA),
        ]
        cpu.ctl_remove_cache(BASE, BASE + 0x40000)

        for frame in range(updates * 2):
            cur_frame[0] = frame
            cur_upd[0] = (frame // 2) + 1
            cpu.mem_write(0x19E4, bytes([((frame + 1) * 2) & 0xFF]))
            cpu.mem_write(0x1C35, bytes(4))
            cpu.reg_write(UC_X86_REG_ESP, 0x80000)
            cpu.emu_start(BASE + 0x319F, BASE + 0x3221, count=5_000_000)
            eip = cpu.reg_read(UC_X86_REG_EIP)
            esp = cpu.reg_read(UC_X86_REG_ESP)
            if eip != BASE + 0x3221 or esp != 0x80000:
                raise RuntimeError(f"Map {map_num} stopped early at frame {frame}: EIP={hex(eip)} ESP={hex(esp)}")

        for h in hooks:
            cpu.hook_del(h)

        meta.update(
            map=map_num,
            player=player,
            participants=count,
            updates=updates,
            final_rng=list(read(0x19EB, 3)),
            final_time=u32(0x1CA9),
            buildings=events,
        )
        return False

    core.generate(game, players=(player,), route=(map_num,), initialize=my_init, observe=observe)
    if not meta:
        raise RuntimeError(f"Oracle produced no metadata for map {map_num}")
    return meta


def _worker_run(args: tuple[str, int, int]) -> dict[str, Any]:
    game_str, map_num, updates = args
    try:
        return run_map_oracle(Path(game_str), map_num, updates)
    except Exception as exc:
        raise RuntimeError(f"Map {map_num} failed: {exc}") from None


def build_fixture(game: Path, maps: list[int] | None = None, updates: int = DEFAULT_UPDATES, workers: int = 4) -> dict[str, Any]:
    target_maps = sorted(maps) if maps is not None else sorted(HEROES)
    work = [(str(game), m, updates) for m in target_maps]
    if workers > 1 and len(work) > 1:
        with ProcessPoolExecutor(max_workers=min(workers, len(work))) as pool:
            rows = list(pool.map(_worker_run, work))
    else:
        rows = [_worker_run(w) for w in work]
    rows.sort(key=lambda r: r["map"])

    total_buildings = sum(len(r["buildings"]) for r in rows)
    if total_buildings == 0:
        raise RuntimeError("Oracle recorded 0 AI buildings across all maps")

    source_names = ["NORWIND.EXE", "GAME.EPI", "ARMY__01.DAT", "ARMY__02.DAT"] + [
        f"SCENA_{m:02d}.SCN" for m in target_maps
    ]
    sources = {name: sha256_file(game / name) for name in source_names}
    return {
        "format_version": 1,
        "updates": updates,
        "seed": [0, 0, 0],
        "sound_enabled": False,
        "sources": sources,
        "maps": rows,
    }


def _extract_events(payload: Any) -> list[dict[str, Any]]:
    """Accept either fixture format {'maps': [{'buildings': [...]}]} or flat {'events': [...]} / [...]."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        if "maps" in payload and isinstance(payload["maps"], list):
            out: list[dict[str, Any]] = []
            for mrow in payload["maps"]:
                for ev in mrow.get("buildings", []):
                    out.append(ev)
            return out
        if "events" in payload and isinstance(payload["events"], list):
            return payload["events"]
        if "buildings" in payload and isinstance(payload["buildings"], list):
            return payload["buildings"]
    raise ValueError("Unsupported building log JSON format")


def compare_port_log(oracle_payload: Any, port_payload: Any) -> list[dict[str, Any]]:
    """Compare x86 oracle building log against a port building log.

    Returns a deterministic sorted list of first differences per (map, participant).
    Empty list means exact match across all compared (map, participant) pairs.
    """
    orig_events = _extract_events(oracle_payload)
    port_events = _extract_events(port_payload)

    by_orig: dict[tuple[int, int], list[dict[str, Any]]] = {}
    by_port: dict[tuple[int, int], list[dict[str, Any]]] = {}
    for ev in orig_events:
        key = (int(ev["map"]), int(ev["participant"]))
        by_orig.setdefault(key, []).append(ev)
    for ev in port_events:
        key = (int(ev["map"]), int(ev["participant"]))
        by_port.setdefault(key, []).append(ev)

    keys = sorted(set(by_orig) | set(by_port))
    diffs: list[dict[str, Any]] = []
    fields = ("update", "army", "template", "cell", "stores_before")

    for map_num, participant in keys:
        ol = by_orig.get((map_num, participant), [])
        pl = by_port.get((map_num, participant), [])
        n = min(len(ol), len(pl))
        found_diff = False
        for idx in range(n):
            oe, pe = ol[idx], pl[idx]
            for fld in fields:
                if fld not in pe:
                    continue
                if oe.get(fld) != pe.get(fld):
                    diffs.append(
                        {
                            "map": map_num,
                            "participant": participant,
                            "index": idx,
                            "kind": "field_mismatch",
                            "field": fld,
                            "original": oe.get(fld),
                            "port": pe.get(fld),
                            "original_event": oe,
                            "port_event": pe,
                        }
                    )
                    found_diff = True
                    break
            if found_diff:
                break
        if not found_diff and len(ol) != len(pl):
            diffs.append(
                {
                    "map": map_num,
                    "participant": participant,
                    "index": n,
                    "kind": "missing_in_port" if len(ol) > len(pl) else "extra_in_port",
                    "field": "count",
                    "original": len(ol),
                    "port": len(pl),
                    "original_event": ol[n] if len(ol) > n else None,
                    "port_event": pl[n] if len(pl) > n else None,
                }
            )
    return diffs


def render_doc(fixture: dict[str, Any]) -> str:
    rows = fixture["maps"]
    updates = fixture["updates"]
    total = sum(len(r["buildings"]) for r in rows)
    exe_sha = fixture["sources"]["NORWIND.EXE"][:16]

    lines = [
        "# Что строит ИИ на картах 1–10 за 3000 обновлений (G154)",
        "",
        f"Эталонный журнал всех зданий, построенных ИИ на картах **1–10** за **{updates}** обновлений полного кадра `LE:1 319F..3221` (6000 шагов мира, без приказов игрока, звук выключен `[9091]=0`, начальные индексы `[19EB..19ED] = [0, 0, 0]`, настоящая загрузка `285E → 3396 → 2D9E → FC63`).",
        "",
        f"- **Инструмент:** [`tools/ai_buildings_audit.py`](../tools/ai_buildings_audit.py) (`--write` / `--check` / `--compare-port <port.json>`).",
        f"- **Фикстура:** [`tests/fixtures/ai-buildings.json`](../tests/fixtures/ai-buildings.json) (`NORWIND.EXE` sha256 `{exe_sha}…`, всего **{total}** построек, исполнено в Unicorn).",
        "- **Методика фиксации (исполнено в Unicorn):**",
        "  - При записи заказа в список `+34F` (`LE:1 1EB05`) запоминается точный адрес вызова `call 1EB5C`/`1EAED` и тег `BL`.",
        "  - При передаче заказа строителю (`LE:1 229CF → 22F82`) источник связывается с указателем здания-строителя `ESI`.",
        "  - Запасы до постройки (`[металл, лес, золото, люди]`) снимаются в `LE:1 B0D1` непосредственно **до** вычета стоимости `B0D7..B0E6`.",
        "  - Новое здание фиксируется в `LE:1 B168` (`ZF=1` после `B163 call A758`) и `LE:1 235FA` (`ZF=1` после `235F5 call A758`, восстановление замка).",
        "  - Для карты 5 буфер чтения сценария `0x30000` обнулён перед `2D9E` (как в `tools/settlement_watch.py`), чтобы за концом `SCENA_05.SCN` не читался мусор `0xA5` в инвентарь слота 8.",
        "",
        "## Сводка по картам (исполнено в Unicorn)",
        "",
        "| Карта | Герой (слот) | Участников | Построек ИИ | Кто строил | Итог `[19EB..19ED]` |",
        "| ---: | :---: | ---: | ---: | --- | --- |",
    ]
    for r in rows:
        builders = sorted({b["participant"] for b in r["buildings"]})
        builders_str = ", ".join(str(p) for p in builders) if builders else "никто"
        rng_str = f"`{r['final_rng']}`"
        lines.append(
            f"| {r['map']} | {r['player']} | {r['participants']} | {len(r['buildings'])} | {builders_str} | {rng_str} |"
        )

    lines.extend([
        "",
        "## Все постройки ИИ (карты 1–10, 3000 обновлений)",
        "",
        "| Карта | Участник | Обн. | Армия:шаблон | Здание | Клетка | Запасы до постройки (М / Л / З / Люди) | Откуда выбор |",
        "| ---: | ---: | ---: | :---: | --- | :---: | --- | --- |",
    ])
    for r in rows:
        for b in r["buildings"]:
            m, w, g, p = b["stores_before"]
            addr = b["choice_addr"]
            label = CHOICE_LABELS.get(addr, "")
            origin = f"`{addr}` ({label})" if label else f"`{addr}`"
            if b.get("order_tag"):
                origin += f" `BL={b['order_tag']}`"
            lines.append(
                f"| {b['map']} | {b['participant']} | {b['update']} | `A{b['army']}:{b['template']}` | {b['name']} | `({b['cell'][0]}, {b['cell'][1]})` | `{m} / {w} / {g} / {p}` | {origin} |"
            )

    lines.extend([
        "",
        "## Сравнение с журналом порта",
        "",
        "Инструмент принимает JSON-журнал порта в том же формате (список записей `{map, participant, update, army, template, cell, stores_before}` или словарь `{\"maps\": [{\"buildings\": [...]}]}`) и печатает **первое расхождение по каждому `(карта, участник)`**:",
        "",
        "```sh",
        "python3 tools/ai_buildings_audit.py --compare-port path/to/port-ai-buildings.json",
        "```",
        "",
        "## Намеренные поломки (`tests/test_ai_buildings.py`)",
        "",
        "| Поломка | Адрес `LE:1` | Что меняется в живом прогоне Unicorn |",
        "| --- | --- | --- |",
        "| `nop_23d03_map1` | `23D03` (`call 1EB5C` → `NOP×5`) | На карте 1 участник 3 перестаёт заказывать и строить `Завод (15)` из `23D03`. |",
        "| `nop_23c7b_map2` | `23C7B` (`call 1EB5C` → `NOP×5`) | На карте 2 участник 3 перестаёт заказывать и строить `Лаборатория (12)` из `23C7B`. |",
        "| `nop_2237f_map3` | `2237F` (`call 1EB5C` → `NOP×5`) | На карте 3 участники 3 и 4 перестают заказывать лесопилки (`A2:4`, `A1:13`) из `2237F`. |",
        "",
    ])
    return "\n".join(lines)


def check_no_constant_columns(doc_text: str) -> list[str]:
    errs: list[str] = []
    lines = doc_text.splitlines()
    i = 0
    while i < len(lines):
        if lines[i].startswith("|") and i + 1 < len(lines) and lines[i + 1].startswith("| ---"):
            headers = [c.strip() for c in lines[i].strip("|").split("|")]
            rows: list[list[str]] = []
            j = i + 2
            while j < len(lines) and lines[j].startswith("|"):
                rows.append([c.strip() for c in lines[j].strip("|").split("|")])
                j += 1
            if len(rows) >= 2:
                for ci, cname in enumerate(headers):
                    vals = {r[ci] for r in rows if ci < len(r)}
                    if len(vals) <= 1:
                        errs.append(f"Constant column {cname!r} with value {next(iter(vals))!r}")
            i = j
        else:
            i += 1
    return errs


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=str, default=None, help="Path to Program_Executable_Files (default: NORTHWIND_GAME)")
    parser.add_argument("--updates", type=int, default=DEFAULT_UPDATES, help="42BB updates per map (default: 3000)")
    parser.add_argument("--workers", type=int, default=4, help="Parallel worker count (default: 4)")
    parser.add_argument("--maps", type=int, nargs="+", default=None, help="Subset of maps for targeted --check")
    parser.add_argument("--write", action="store_true", help="Run Unicorn on maps 1..10 and write fixture + doc")
    parser.add_argument("--check", action="store_true", help="Re-run Unicorn (when NORTHWIND_GAME is set) and verify fixture + doc")
    parser.add_argument("--compare-port", type=Path, default=None, help="Compare port building log JSON against fixture")
    args = parser.parse_args()

    if args.compare_port is not None:
        oracle = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        port = json.loads(args.compare_port.read_text(encoding="utf-8"))
        diffs = compare_port_log(oracle, port)
        if not diffs:
            print("OK: port building log matches x86 oracle on all (map, participant) pairs")
            return 0
        for d in diffs:
            print(
                f"DIFF map={d['map']} participant={d['participant']} idx={d['index']} "
                f"{d['kind']} field={d['field']} orig={d['original']} port={d['port']}"
            )
        return 1

    if args.write:
        game = resolve_game_dir(args.game)
        if game is None:
            print("ERROR: --write requires NORTHWIND_GAME or --game", file=sys.stderr)
            return 2
        fixture = build_fixture(game, maps=args.maps, updates=args.updates, workers=args.workers)
        doc = render_doc(fixture)
        col_errs = check_no_constant_columns(doc)
        if col_errs:
            for e in col_errs:
                print(f"ERROR: {e}", file=sys.stderr)
            return 1
        FIXTURE_PATH.write_text(json.dumps(fixture, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        DOC_PATH.write_text(doc, encoding="utf-8")
        total = sum(len(r["buildings"]) for r in fixture["maps"])
        print(f"Wrote {FIXTURE_PATH} and {DOC_PATH} ({len(fixture['maps'])} maps, {total} buildings)")
        return 0

    if args.check:
        if not FIXTURE_PATH.exists() or not DOC_PATH.exists():
            print("ERROR: fixture or doc missing", file=sys.stderr)
            return 1
        saved = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        expected_doc = render_doc(saved)
        if DOC_PATH.read_text(encoding="utf-8") != expected_doc:
            print("ERROR: docs/ai-buildings.md does not match fixture", file=sys.stderr)
            return 1
        col_errs = check_no_constant_columns(expected_doc)
        if col_errs:
            for e in col_errs:
                print(f"ERROR: {e}", file=sys.stderr)
            return 1
        game = resolve_game_dir(args.game)
        if game is not None:
            check_maps = sorted(args.maps) if args.maps else [r["map"] for r in saved["maps"]]
            live = build_fixture(game, maps=check_maps, updates=saved["updates"], workers=args.workers)
            saved_by_map = {r["map"]: r for r in saved["maps"]}
            for r in live["maps"]:
                if r != saved_by_map.get(r["map"]):
                    print(f"ERROR: live Unicorn result differs on map {r['map']}", file=sys.stderr)
                    return 1
            print(f"OK: ai-buildings live Unicorn check passed ({len(live['maps'])} maps)")
        else:
            print("OK: ai-buildings offline doc/fixture check passed (NORTHWIND_GAME unset)")
        return 0

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
