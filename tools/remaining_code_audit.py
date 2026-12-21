#!/usr/bin/env python3
"""G32: Registry of all remaining non-ported/non-verified code regions in LE:1 and *.WRK.

Reads docs/assembly-coverage.json, data/reverse_engineering/annotations.json,
assets/imported/templates.json, tests/fixtures/fs-initialization-audit.json, and
NORWIND.EXE (via tools/call_graph.py) to classify every remaining code region by:
  - module, address range, size, status, claims (distinguishing true remaining logic vs
    partial-over-ported overlays vs tiny cx-c75/cx-c76 indirect-call overlays),
  - enclosing function/procedure and direct callers (via call_graph.py),
  - reachability from Skirmish (42BB/A10B/1E7EA/FS services) and Campaign (0x78/307F/3396/2D9E/FAB4/FC63),
  - ROI priority rank for reaching 100% game logic.

Usage:
    python3 tools/remaining_code_audit.py --game "$NORTHWIND_GAME" --write
    python3 tools/remaining_code_audit.py --game "$NORTHWIND_GAME" --check
"""
from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import os
import struct
import sys
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import call_graph as cg  # noqa: E402

COVERAGE_PATH = ROOT / "docs" / "assembly-coverage.json"
ANNOTATIONS_PATH = ROOT / "data" / "reverse_engineering" / "annotations.json"
TEMPLATES_PATH = ROOT / "assets" / "imported" / "templates.json"
FS_FIXTURE_PATH = ROOT / "tests" / "fixtures" / "fs-initialization-audit.json"
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "remaining-code.json"
DOC_PATH = ROOT / "docs" / "remaining-code.md"

SKIRMISH_ROOTS = [
    0x042BB,  # main simulation tick
    0x0A10B,  # frame/speed loop
    0x1E7EA,  # AI turn
    0x08227,  # unit action dispatcher
    0x09210,  # unit motion state machine
    0x072FE,  # route search
    0x1D3A4,  # sprite renderer
]
CAMPAIGN_ROOTS = [
    0x00078,  # main
    0x00010,  # startup
    0x0307F,  # load episode / map / save
    0x03396,  # LoadEpisode
    0x02D9E,  # LoadScenario
    0x0FAB4,  # save writer
    0x0FC63,  # save reader
    0x18741,  # main menu
]


def _build_le1_call_graph(game: Path, fs_targets: list[int]) -> tuple[dict[int, set[int]], dict[int, set[int]], set[int], set[int], dict[int, int]]:
    code, le3 = cg.load(game)
    all_roots = sorted(set(SKIRMISH_ROOTS + CAMPAIGN_ROOTS + fs_targets))
    funcs = cg.discover(code, le3, all_roots, 0, len(code))
    callees: dict[int, set[int]] = defaultdict(set)
    callers: dict[int, set[int]] = defaultdict(set)
    addr_to_fn: dict[int, int] = {}
    for fn, info in funcs.items():
        for t in info.get("calls", ()):
            callees[fn].add(t)
            callers[t].add(fn)
        for a in info.get("addresses", ()):
            addr_to_fn.setdefault(a, fn)

    def bfs(starts: list[int]) -> set[int]:
        seen = set(starts)
        q = deque(starts)
        while q:
            u = q.popleft()
            for v in callees.get(u, ()):
                if v not in seen:
                    seen.add(v)
                    q.append(v)
        return seen

    skirmish_reach = bfs(SKIRMISH_ROOTS + fs_targets)
    campaign_reach = bfs(CAMPAIGN_ROOTS)
    return callees, callers, skirmish_reach, campaign_reach, addr_to_fn


def _classify_region(module: str, start: int, end: int, claims: list[str], ann_by_id: dict[str, dict]) -> tuple[str, str, list[str]]:
    claim_recs = [ann_by_id[c] for c in claims if c in ann_by_id]
    has_ported_claim = any(r["status"] == "ported" for r in claim_recs)
    has_verified_claim = any(r["status"] == "verified" for r in claim_recs)
    partial_ids = [r["id"] for r in claim_recs if r["status"] == "partial"]
    all_c75_c76 = bool(partial_ids) and all(pid.startswith(("cx-c75-", "cx-c76-")) for pid in partial_ids)
    impls = sorted({p for r in claim_recs for p in r.get("implementation", [])})

    if all_c75_c76:
        cat = "indirect_call_overlay_c75_c76"
        reason = "Точечная 2–7-байтная пометка косвенного вызова (C75/C76) поверх перенесённой функции"
    elif has_ported_claim or has_verified_claim:
        cat = "partial_over_ported_overlay"
        reason = "Устаревшая/пересекающаяся пометка partial поверх уже перенесённого (ported) участка"
    else:
        cat = "genuine_remaining_code"
        reason = "Незавершённый/частично перенесённый код без полного ported-покрытия"
    return cat, reason, impls


def _wrk_template_map() -> dict[tuple[str, int], str]:
    tmpls = json.loads(TEMPLATES_PATH.read_text(encoding="utf-8"))["armies"]
    out: dict[tuple[str, int], str] = {}
    for dat_name, army_data in tmpls.items():
        wrk_name = dat_name.replace(".DAT", ".WRK")
        for idx, t in enumerate(army_data["templates"]):
            raw = bytes.fromhex(t["raw_record_hex"])
            off = struct.unpack_from("<I", raw, 0x3B)[0]
            out.setdefault((wrk_name, off), f"{dat_name}[{idx}] {t['name']}")
    return out


def collect(game: Path | None = None) -> dict[str, Any]:
    cov = json.loads(COVERAGE_PATH.read_text(encoding="utf-8"))
    ann_data = json.loads(ANNOTATIONS_PATH.read_text(encoding="utf-8"))
    ann_by_id = {r["id"]: r for r in ann_data["regions"]}
    fs_fix = json.loads(FS_FIXTURE_PATH.read_text(encoding="utf-8"))
    fs_targets = sorted({int(r["target_offset"], 16) for r in fs_fix["service_table"]})
    wrk_tmpls = _wrk_template_map()

    if game is not None and (game / "NORWIND.EXE").is_file():
        callees, callers, skirmish_reach, campaign_reach, addr_to_fn = _build_le1_call_graph(game, fs_targets)
        fn_starts = sorted(set(callees.keys()) | set(callers.keys()) | skirmish_reach | campaign_reach)
        graph_source = "call_graph.py (NORWIND.EXE)"
    else:
        callees, callers, skirmish_reach, campaign_reach, addr_to_fn = defaultdict(set), defaultdict(set), set(), set(), {}
        fn_starts = []
        graph_source = "offline (no NORWIND.EXE)"

    def enclosing_fn(addr: int) -> int | None:
        if addr in addr_to_fn:
            return addr_to_fn[addr]
        if not fn_starts:
            return None
        i = bisect.bisect_right(fn_starts, addr) - 1
        return fn_starts[i] if i >= 0 else None

    entries: list[dict[str, Any]] = []
    module_totals: dict[str, dict[str, int]] = {}
    extra_unknown_wrk: list[dict[str, Any]] = []

    for mod in cov["modules"]:
        mname = mod["module"]
        if mname != "LE:1" and not mname.endswith(".WRK"):
            continue
        module_totals[mname] = {
            "total_bytes": mod["size"],
            "ported_bytes": mod["byte_status"].get("ported", 0),
            "verified_bytes": mod["byte_status"].get("verified", 0),
            "partial_bytes": mod["byte_status"].get("partial", 0),
            "unreviewed_bytes": mod["byte_status"].get("unreviewed", 0),
        }
        for reg in mod["regions"]:
            if reg["status"] in ("ported", "verified"):
                continue
            if reg["classification"] != "code":
                if mname.endswith(".WRK"):
                    extra_unknown_wrk.append(
                        {
                            "module": mname,
                            "start": f"0x{reg['start']:05X}",
                            "end": f"0x{reg['end']:05X}",
                            "size": reg["end"] - reg["start"],
                            "classification": reg["classification"],
                            "status": reg["status"],
                            "claims": reg.get("claims", []),
                        }
                    )
                continue

            start, end = reg["start"], reg["end"]
            size = end - start
            claims = reg.get("claims", [])
            cat, reason, impls = _classify_region(mname, start, end, claims, ann_by_id)

            # Find human-readable function name from annotations
            best_ann = None
            for cid in claims:
                r = ann_by_id.get(cid)
                if r and (best_ann is None or (r["end"] - r["start"]) > (best_ann["end"] - best_ann["start"])):
                    best_ann = r
            fn_label = best_ann.get("name", best_ann["id"]) if best_ann else f"0x{start:05X}"

            if mname == "LE:1":
                enc = enclosing_fn(start)
                in_skirmish = enc in skirmish_reach if enc is not None else False
                in_campaign = enc in campaign_reach if enc is not None else False
                fn_callers = sorted(callers.get(enc, set()))[:6] if enc is not None else []
                callers_fmt = [f"0x{c:05X}" for c in fn_callers]
                enc_fmt = f"0x{enc:05X}" if enc is not None else "—"
            else:
                # WRK scripts are dispatched via DAT[0x3B] during skirmish & campaign
                wrk_starts = sorted(off for (w, off) in wrk_tmpls if w == mname and off <= start)
                enc_off = wrk_starts[-1] if wrk_starts else None
                enc_fmt = f"0x{enc_off:04X}" if enc_off is not None else "—"
                callers_fmt = [wrk_tmpls[(mname, enc_off)]] if enc_off is not None else ["WRK dispatch"]
                in_skirmish = True
                in_campaign = True

            # Priority tier:
            # 1: genuine remaining code reachable from game (sorted by size desc)
            # 2: partial-over-ported overlay reachable from game (sorted by size desc)
            # 3: tiny cx-c75/cx-c76 indirect-call overlays (sorted by size desc)
            # 4: unreachable / DOS-only
            reachable = in_skirmish or in_campaign
            if cat == "genuine_remaining_code" and reachable:
                prio = 1
            elif cat == "partial_over_ported_overlay" and reachable:
                prio = 2
            elif cat == "indirect_call_overlay_c75_c76":
                prio = 3
            else:
                prio = 4

            entries.append(
                {
                    "module": mname,
                    "start": start,
                    "end": end,
                    "start_hex": f"0x{start:05X}",
                    "end_hex": f"0x{end:05X}",
                    "size": size,
                    "status": reg["status"],
                    "category": cat,
                    "reason": reason,
                    "priority": prio,
                    "enclosing_func": enc_fmt,
                    "function_name": fn_label,
                    "callers": callers_fmt,
                    "reachable_skirmish": in_skirmish,
                    "reachable_campaign": in_campaign,
                    "claims": claims,
                    "implementation": impls,
                }
            )

    entries.sort(key=lambda e: (e["priority"], -e["size"], e["module"], e["start"]))
    by_cat: dict[str, dict[str, int]] = defaultdict(lambda: {"count": 0, "bytes": 0})
    for e in entries:
        by_cat[e["category"]]["count"] += 1
        by_cat[e["category"]]["bytes"] += e["size"]

    return {
        "format_version": 1,
        "task": "G32",
        "graph_source": graph_source,
        "coverage_annotation_sha256": cov.get("annotation_sha256"),
        "summary": {
            "total_remaining_code_regions": len(entries),
            "total_remaining_code_bytes": sum(e["size"] for e in entries),
            "by_category": dict(by_cat),
            "extra_unknown_wrk_regions": extra_unknown_wrk,
        },
        "module_totals": module_totals,
        "regions": entries,
    }


def render_doc(data: dict[str, Any]) -> str:
    s = data["summary"]
    bc = s["by_category"]
    lines = [
        "# G32. Реестр оставшегося кода `LE:1` и `*.WRK`",
        "",
        "Инструмент: [`tools/remaining_code_audit.py`](../tools/remaining_code_audit.py), "
        "фикстура: [`tests/fixtures/remaining-code.json`](../tests/fixtures/remaining-code.json), "
        "тест: [`tests/test_remaining_code_audit.py`](../tests/test_remaining_code_audit.py). "
        "Источник покрытия: [`docs/assembly-coverage.json`](assembly-coverage.json), граф вызовов: `"
        + data["graph_source"]
        + "`.",
        "",
        "## 1. Сводка по модулям (`LE:1` + `ARMY__00..05.WRK`)",
        "",
        f"Всего осталось **`{s['total_remaining_code_regions']}`** `code`-участков (`{s['total_remaining_code_bytes']}` Б) без статуса `ported`/`verified` (`unreviewed` = **0 Б**):",
        f"- **Приоритет 1 — реальный недозавершённый код (`genuine_remaining_code`)**: **{bc.get('genuine_remaining_code', {}).get('count', 0)}** участков, **{bc.get('genuine_remaining_code', {}).get('bytes', 0)} Б**.",
        f"- **Приоритет 2 — наложения `partial` поверх уже `ported` кода (`partial_over_ported_overlay`)**: **{bc.get('partial_over_ported_overlay', {}).get('count', 0)}** участков, **{bc.get('partial_over_ported_overlay', {}).get('bytes', 0)} Б** (закрываются чисткой/верификацией пометок после проверки, без переноса нового кода!).",
        f"- **Приоритет 3 — точечные 2–7-байтные пометки косвенных вызовов (`cx-c75-*` / `cx-c76-*`)**: **{bc.get('indirect_call_overlay_c75_c76', {}).get('count', 0)}** участков, **{bc.get('indirect_call_overlay_c75_c76', {}).get('bytes', 0)} Б**.",
        "",
        "| Модуль | Всего Б | `ported` Б | `verified` Б | `partial` Б | `unreviewed` Б | Покрытие (`ported+verified`) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for mname, mt in data["module_totals"].items():
        pct = 100.0 * (mt["ported_bytes"] + mt["verified_bytes"]) / max(mt["total_bytes"], 1)
        lines.append(
            f"| `{mname}` | {mt['total_bytes']} | {mt['ported_bytes']} | {mt['verified_bytes']} | "
            f"{mt['partial_bytes']} | {mt['unreviewed_bytes']} | **{pct:.2f} %** |"
        )

    def emit_table(title: str, rows: list[dict[str, Any]]) -> None:
        lines.extend(["", f"## {title} ({len(rows)} участков, {sum(r['size'] for r in rows)} Б)", ""])
        if not rows:
            lines.append("_Нет участков в этой группе._")
            return
        lines.append("| # | Модуль | Диапазон | Б | Функция / пометка | Вызывающие | Схватка / Кампания | Категория |")
        lines.append("|---:|---|---|---:|---|---|---|---|")
        for i, r in enumerate(rows, 1):
            callers_str = ", ".join(r["callers"][:3]) if r["callers"] else "—"
            reach = f"{'да' if r['reachable_skirmish'] else 'нет'} / {'да' if r['reachable_campaign'] else 'нет'}"
            fname = r["function_name"].replace("|", "/")[:60]
            lines.append(
                f"| {i} | `{r['module']}` | `{r['start_hex']}..{r['end_hex']}` | {r['size']} | "
                f"{fname} (`{r['enclosing_func']}`) | {callers_str} | {reach} | `{r['category']}` |"
            )

    p1 = [r for r in data["regions"] if r["priority"] == 1]
    p2 = [r for r in data["regions"] if r["priority"] == 2]
    p3 = [r for r in data["regions"] if r["priority"] == 3]
    p4 = [r for r in data["regions"] if r["priority"] == 4]

    emit_table("2. Приоритет 1 — Достижимый незавершённый код (главный вклад в 100 % логики)", p1)
    emit_table("3. Приоритет 2 — Наложения `partial` поверх `ported` (быстрый прирост покрытия)", p2)
    emit_table("4. Приоритет 3 — Косвенные вызовы `cx-c75-*` / `cx-c76-*` (2–7 Б каждый)", p3)
    if p4:
        emit_table("5. Приоритет 4 — Недостижимые из игровых корней / DOS-утилиты", p4)

    if s["extra_unknown_wrk_regions"]:
        lines.extend(["", "### Примечание: `unknown` (не-`code`) `partial` участки в `*.WRK`", ""])
        for u in s["extra_unknown_wrk_regions"]:
            lines.append(f"- `{u['module']} {u['start']}..{u['end']}` ({u['size']} Б, `{u['classification']}`): `{', '.join(u['claims'])}` — таблицы производства, не исполняемый код.")

    top_p1 = p1[:5]
    top_p2 = p2[:5]
    lines.extend(
        [
            "",
            "## Что сделать Claude",
            "",
            "1. **Крупнейшие реальные остатки логики (Приоритет 1 — закрывают основной объём `partial` в `LE:1`):**",
        ]
    )
    for r in top_p1:
        impl = ", ".join(f"`{p}`" for p in r["implementation"]) if r["implementation"] else "новый срез"
        lines.append(
            f"   - `{r['module']} {r['start_hex']}..{r['end_hex']}` (**{r['size']} Б**, `{r['function_name']}`, пометки `{', '.join(r['claims'])}`): C# {impl}."
        )
    lines.append("2. **Быстрая очистка наложений `partial` поверх уже `ported` участков (Приоритет 2 — снимает сотни ложных байт `partial` в `data/reverse_engineering/annotations.json`):**")
    for r in top_p2:
        lines.append(
            f"   - `{r['module']} {r['start_hex']}..{r['end_hex']}` (**{r['size']} Б**): пометки `{', '.join(r['claims'])}` — проверить, закрыт ли участок уже перенесённой реализацией, и перевести/удалить устаревшую `partial`-пометку."
        )
    lines.extend(
        [
            "3. **Точечные `cx-c75-*` / `cx-c76-*` (Приоритет 3):** закрывать пакетно по мере завершения диспетчера косвенных вызовов (`docs/indirect-jumps.md`, `C75`/`C76`).",
            "4. **Чем проверить:**",
            "   - Обновить и сверить реестр: `NORTHWIND_GAME=\"$NORTHWIND_GAME\" python3 tools/remaining_code_audit.py --game \"$NORTHWIND_GAME\" --write && python3 tools/remaining_code_audit.py --game \"$NORTHWIND_GAME\" --check`.",
            "   - Тест (нехрупкий по G25): `python3 -m unittest tests/test_remaining_code_audit.py`.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=None, help="Optional game directory with NORWIND.EXE for call_graph.py")
    parser.add_argument("--fixture", type=Path, default=FIXTURE_PATH)
    parser.add_argument("--doc", type=Path, default=DOC_PATH)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    game = args.game
    if game is None and os.environ.get("NORTHWIND_GAME"):
        cand = Path(os.environ["NORTHWIND_GAME"])
        if (cand / "NORWIND.EXE").is_file():
            game = cand

    data = collect(game)
    fixture_text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    doc_text = render_doc(data)

    if args.write:
        args.fixture.write_text(fixture_text, encoding="utf-8")
        args.doc.write_text(doc_text, encoding="utf-8")
        print(f"Wrote {args.fixture} and {args.doc}")
        return 0
    if args.check:
        ok = True
        if not args.fixture.is_file() or args.fixture.read_text(encoding="utf-8") != fixture_text:
            print(f"OUT OF DATE: {args.fixture}", file=sys.stderr)
            ok = False
        if not args.doc.is_file() or args.doc.read_text(encoding="utf-8") != doc_text:
            print(f"OUT OF DATE: {args.doc}", file=sys.stderr)
            ok = False
        if ok:
            s = data["summary"]
            print(f"OK: {args.fixture.relative_to(ROOT)} and {args.doc.relative_to(ROOT)} are up to date ({s['total_remaining_code_regions']} regions, {s['total_remaining_code_bytes']} B)")
        return 0 if ok else 1
    print(doc_text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
