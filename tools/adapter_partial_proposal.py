#!/usr/bin/env python3
"""G77: propose partial / keep-ported / no-range decisions for every adapter without a 'partial'
annotation in docs/adapter-registry.md, without modifying data/reverse_engineering/annotations.json."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REGISTRY_MD = ROOT / "docs" / "adapter-registry.md"
ANNOTATIONS = ROOT / "data" / "reverse_engineering" / "annotations.json"
OUT_JSON = ROOT / "tests" / "fixtures" / "adapter-partial-proposal.json"
OUT_DOC = ROOT / "docs" / "adapter-partial-proposal.md"

ADDR_RE = re.compile(r"\b(?:0x)?([0-9A-Fa-f]{4,5})h?\b")
STOP_WORDS = {"DEAD", "BEEF", "CAFE", "CODE", "DATA", "HEAD", "BASE", "FFFF", "0000", "1000", "2000", "4000", "8000", "0100", "0200", "0400", "0800", "2020", "2026"}
INFRA_FILES = {"scripts/StubActionWorld.cs", "scripts/StubObjectScriptWorld.cs", "scripts/OriginalWorldStep.cs"}


def _parse_no_partial_rows(text: str | None = None) -> list[dict[str, str]]:
    src = text if text is not None else REGISTRY_MD.read_text(encoding="utf-8")
    rows: list[dict[str, str]] = []
    for line in src.splitlines():
        if not line.startswith("| `scripts/"):
            continue
        parts = [p.strip() for p in line.strip("|").split("|")]
        if len(parts) < 6:
            continue
        if parts[4] != "нет":
            continue
        m = re.match(r"`(scripts/[^`:]+):(\d+)`", parts[0])
        if not m:
            continue
        rows.append(
            {
                "file": m.group(1),
                "line": m.group(2),
                "symbol": parts[1].strip("`"),
                "summary": parts[2],
                "continuation": parts[3],
                "kind": parts[5],
            }
        )
    return rows


def _extract_comment_context(file_rel: str, lineno: int) -> str:
    p = ROOT / file_rel
    if not p.exists():
        return ""
    lines = p.read_text(encoding="utf-8").splitlines()
    lo = max(0, lineno - 4)
    hi = min(len(lines), lineno + 2)
    return "\n".join(lines[lo:hi])


def _extract_addresses(text: str) -> list[int]:
    addrs: list[int] = []
    for m in ADDR_RE.finditer(text):
        tok = m.group(1).upper()
        if tok in STOP_WORDS:
            continue
        # Require at least one hex digit letter OR explicit 0x/h marker to avoid decimal years/numbers
        full = m.group(0)
        if not (full.startswith("0x") or full.endswith("h") or re.search(r"[A-F]", tok)):
            continue
        val = int(tok, 16)
        if 0x100 <= val <= 0x25000:
            addrs.append(val)
    return sorted(set(addrs))


def build_proposal(rows: list[dict[str, str]] | None = None, regions: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    adapters = rows if rows is not None else _parse_no_partial_rows()
    anns = regions if regions is not None else json.loads(ANNOTATIONS.read_text(encoding="utf-8"))["regions"]

    # Index regions by implementation file and module
    by_impl: dict[str, list[dict[str, Any]]] = {}
    le1_regions: list[dict[str, Any]] = []
    for r in anns:
        for impl in r.get("implementation", []) or []:
            by_impl.setdefault(impl, []).append(r)
        if r.get("module") == "LE:1":
            le1_regions.append(r)

    items: list[dict[str, Any]] = []
    for ad in adapters:
        ctx = _extract_comment_context(ad["file"], int(ad["line"]))
        addrs = _extract_addresses(ad["summary"] + "\n" + ctx)
        impl_hits = by_impl.get(ad["file"], [])
        addr_hits: list[dict[str, Any]] = []
        if not impl_hits:
            for a in addrs:
                for r in le1_regions:
                    if int(r["start"]) <= a < int(r["end"]):
                        addr_hits.append(r)
                        break

        matched = impl_hits or addr_hits
        match_kind = "implementation" if impl_hits else ("le1_address" if addr_hits else "none")
        # Deduplicate matched region ids keeping first 3
        uniq_ids: list[str] = []
        seen_id: set[str] = set()
        top_region: dict[str, Any] | None = None
        for r in matched:
            rid = r["id"]
            if rid not in seen_id:
                seen_id.add(rid)
                uniq_ids.append(rid)
                if top_region is None:
                    top_region = r

        if ad["kind"] == "исключение пользователя":
            decision = "оставить ported"
            reason = "Исключение по решению пользователя — не снижает статус перенесённого оригинала."
        elif ad["file"] in INFRA_FILES:
            decision = "оставить ported"
            reason = "Тестовая/сервисная оболочка (заглушка мира проверок), не игровое расхождение."
        elif not top_region:
            decision = "диапазона нет"
            reason = "Ни файл `implementation`, ни адреса из комментария не попали в диапазоны `annotations.json`."
        elif top_region.get("status") == "partial":
            decision = "оставить ported"
            reason = f"Найденный участок `{top_region['id']}` уже имеет статус `partial`."
        else:
            decision = "partial"
            src_note = "совпадение `implementation`" if match_kind == "implementation" else f"адрес из комментария (`{', '.join(f'0x{x:X}' for x in addrs[:3])}`)"
            reason = f"Временный адаптер затрагивает `{top_region['id']}` (`{top_region['module']}` `0x{int(top_region['start']):X}..0x{int(top_region['end']):X}`, статус `{top_region['status']}`); {src_note}."

        items.append(
            {
                "file": ad["file"],
                "line": int(ad["line"]),
                "symbol": ad["symbol"],
                "kind": ad["kind"],
                "match_kind": match_kind,
                "matched_regions": uniq_ids[:3],
                "cited_addresses": [f"0x{a:X}" for a in addrs[:5]],
                "decision": decision,
                "reason": reason,
            }
        )

    counts = dict(Counter(i["decision"] for i in items))
    return {
        "format_version": 1,
        "total": len(items),
        "counts": {
            "partial": counts.get("partial", 0),
            "оставить ported": counts.get("оставить ported", 0),
            "диапазона нет": counts.get("диапазона нет", 0),
        },
        "items": items,
    }


def render_doc(payload: dict[str, Any]) -> str:
    c = payload["counts"]
    lines = [
        "# Предложения пометок `partial` для адаптеров без пометки (G77, B17)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/adapter_partial_proposal.py --write`.",
        "Машиночитаемые данные: [adapter-partial-proposal.json](../tests/fixtures/adapter-partial-proposal.json).",
        "Сам `data/reverse_engineering/annotations.json` **не изменялся** — решения принимает Claude.",
        "",
        "## Итог",
        "",
        f"- Всего адаптеров без `partial` в живом [adapter-registry.md](adapter-registry.md): **{payload['total']}** (в тексте задачи упоминался прошлый срез 81).",
        f"- Предложено `partial`: **{c['partial']}**.",
        f"- Оставить `ported` (исключения пользователя / тестовые обёртки / уже `partial`): **{c['оставить ported']}**.",
        f"- Диапазона в `annotations.json` нет: **{c['диапазона нет']}**.",
        "",
        "## Таблица предложений",
        "",
        "| `файл:строка` | Символ | Вид | Предложение | Участок `annotations.json` | Основание |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for it in payload["items"]:
        regs = ", ".join(f"`{r}`" for r in it["matched_regions"]) or "—"
        lines.append(
            f"| `{it['file']}:{it['line']}` | `{it['symbol']}` | {it['kind']} | **{it['decision']}** | {regs} | {it['reason']} |"
        )

    lines.extend(
        [
            "",
            "## Что сделать Claude",
            "",
            "1. Просмотреть строки **`partial`** и при подтверждении разметить соответствующие участки (предпочтительно сужая диапазон, чтобы не терять `ported`-байты, см. правило G3).",
            "2. Для **`диапазона нет`** — либо оставить как портовый слой UI/адаптации, либо добавить пометки при следующем аудите покрытия.",
            "3. Проверить целостность после правок: `python3 tools/audit_annotations.py --check` и `python3 tools/adapter_registry.py --check`.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build/check G77 adapter partial proposal.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    payload = build_proposal()
    fx = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    doc = render_doc(payload)

    if args.write:
        OUT_JSON.write_text(fx, encoding="utf-8")
        OUT_DOC.write_text(doc, encoding="utf-8")
        print(f"wrote {OUT_JSON.relative_to(ROOT)} and {OUT_DOC.relative_to(ROOT)} ({payload['total']} items: {payload['counts']})")
        return 0
    ok = True
    if not OUT_JSON.exists() or OUT_JSON.read_text(encoding="utf-8") != fx:
        print(f"{OUT_JSON.relative_to(ROOT)} is stale", file=sys.stderr)
        ok = False
    if not OUT_DOC.exists() or OUT_DOC.read_text(encoding="utf-8") != doc:
        print(f"{OUT_DOC.relative_to(ROOT)} is stale", file=sys.stderr)
        ok = False
    if ok:
        print(f"G77 proposal JSON and doc are up to date ({payload['total']} items)")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
