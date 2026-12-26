#!/usr/bin/env python3
"""G77 (rework): propose partial / оставить ported / диапазона нет / не доказано
for every adapter without a 'partial' annotation in docs/adapter-registry.md.

Rules (per Claude's review of aa5bdb3e):
- NEVER match blindly by implementation file name.
- Strip bracketed data references ([1F10], [1EC6], [1CA9], etc.) before extracting code addresses.
- Match ONLY explicit code addresses inside 'code' regions of data/reverse_engineering/annotations.json.
- Every 'partial' item must cite its exact code address, port file:line, and unique behavioral difference
  from its own source comment. No justification may repeat more than 3 times.
- If no code region is proved, mark as 'не доказано' (or 'диапазона нет' if no code address is cited).
- Never modify data/reverse_engineering/annotations.json.
"""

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

BRACKET_RE = re.compile(r"\[[^\]]*\]")
ADDR_RE = re.compile(r"(?<![A-Za-z0-9_])(?:0x)?([0-9A-Fa-f]{4,5})h?(?![A-Za-z0-9_])")
STOP_WORDS = {
    "DEAD", "BEEF", "CAFE", "CODE", "DATA", "HEAD", "BASE", "FFFF", "0000", "1000",
    "2000", "4000", "8000", "0100", "0200", "0400", "0800", "2020", "2026", "F000",
    "00FF", "FFFFF",
}
INFRA_FILES = {
    "scripts/StubActionWorld.cs",
    "scripts/StubObjectScriptWorld.cs",
    "scripts/OriginalWorldStep.cs",
}
DECISIONS = ("partial", "оставить ported", "не доказано", "диапазона нет")


def _parse_no_partial_rows(text: str | None = None) -> list[dict[str, str]]:
    src = text if text is not None else REGISTRY_MD.read_text(encoding="utf-8")
    rows: list[dict[str, str]] = []
    for line in src.splitlines():
        if not line.startswith("| `scripts/"):
            continue
        parts = [p.strip() for p in line.strip("|").split("|")]
        if len(parts) < 6 or parts[4] != "нет":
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


def _extract_comment_context(file_rel: str, lineno: int) -> tuple[str, str]:
    """Return (full_comment_block, code_line) around lineno."""
    p = ROOT / file_rel
    if not p.exists():
        return "", ""
    lines = p.read_text(encoding="utf-8").splitlines()
    code_line = lines[lineno - 1].strip() if 1 <= lineno <= len(lines) else ""
    lo = max(0, lineno - 3)
    comment_lines: list[str] = []
    for i in range(lo, min(len(lines), lineno + 1)):
        s = lines[i].strip()
        if s.startswith("///") or s.startswith("//") or i == lineno - 1:
            comment_lines.append(s)
    return " ".join(comment_lines), code_line


def _clean_comment_diff(raw_comment: str, symbol: str, line_no: int, file_rel: str) -> str:
    txt = re.sub(r"///\s*<[^>]+>", " ", raw_comment)
    txt = re.sub(r"///\s*|//\s*", " ", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    if len(txt) > 150:
        txt = txt[:147].rstrip() + "…"
    if not txt:
        txt = f"{symbol} ({file_rel}:{line_no})"
    return txt


def extract_code_addresses(text: str) -> list[int]:
    """Extract hex code addresses while ignoring ALL bracketed data references like [1F10] or [1EC6]."""
    without_brackets = BRACKET_RE.sub(" ", text)
    # Also strip C# hex byte literals prefixed with Record[...], FS:... data slots, and DAT[...] offsets
    without_fs = re.sub(r"FS:[0-9A-Fa-f]+", " ", without_brackets)
    addrs: list[int] = []
    for m in ADDR_RE.finditer(without_fs):
        tok = m.group(1).upper()
        full = m.group(0)
        if tok in STOP_WORDS:
            continue
        # Must look like a code offset (explicit 0x / h suffix, or contains A-F hex letter)
        if not (full.lower().startswith("0x") or full.lower().endswith("h") or re.search(r"[A-F]", tok)):
            continue
        val = int(tok, 16)
        if 0x0100 <= val <= 0x25000:
            addrs.append(val)
    return sorted(set(addrs))


def build_proposal(
    rows: list[dict[str, str]] | None = None,
    regions: list[dict[str, Any]] | None = None,
    root: Path = ROOT,
) -> dict[str, Any]:
    adapters = rows if rows is not None else _parse_no_partial_rows()
    anns = regions if regions is not None else json.loads(ANNOTATIONS.read_text(encoding="utf-8"))["regions"]

    # Index ONLY LE:1 code regions (never data/unknown/padding)
    le1_code = [
        r for r in anns
        if r.get("module") == "LE:1" and r.get("classification") == "code"
    ]

    items: list[dict[str, Any]] = []
    for ad in adapters:
        line_no = int(ad["line"])
        comment, code_line = _extract_comment_context(ad["file"], line_no) if root == ROOT else (ad["summary"], "")
        addrs = extract_code_addresses(ad["summary"] + " " + comment)

        # Match strictly by explicit code address inside LE:1 code regions
        addr_hits: list[tuple[int, dict[str, Any]]] = []
        for a in addrs:
            for r in le1_code:
                if int(r["start"]) <= a < int(r["end"]):
                    addr_hits.append((a, r))
                    break

        diff_text = _clean_comment_diff(comment, ad["symbol"], line_no, ad["file"])
        port_loc = f"{ad['file']}:{line_no}"

        if ad["kind"] == "исключение пользователя":
            decision = "оставить ported"
            matched_ids: list[str] = []
            cited_hex: list[str] = []
            reason = f"{port_loc} (`{ad['symbol']}`): исключение пользователя — {diff_text}"
        elif ad["file"] in INFRA_FILES:
            decision = "оставить ported"
            matched_ids = []
            cited_hex = []
            reason = f"{port_loc} (`{ad['symbol']}`): тестовая/сервисная заглушка проверок — {diff_text}"
        elif not addrs:
            decision = "диапазона нет"
            matched_ids = []
            cited_hex = []
            reason = f"{port_loc} (`{ad['symbol']}`): в комментарии нет явного адреса кода (скобочные `[..]` исключены как данные) — {diff_text}"
        elif not addr_hits:
            decision = "не доказано"
            matched_ids = []
            cited_hex = [f"0x{a:X}" for a in addrs[:5]]
            reason = f"{port_loc} (`{ad['symbol']}`): адреса {', '.join(cited_hex)} не попали в `code`-диапазон `LE:1` (возможно WRK/LE:3 или вне разметки) — {diff_text}"
        else:
            # Prefer a ported region over an already-partial one
            best_addr, best_reg = next(((a, r) for a, r in addr_hits if r.get("status") == "ported"), addr_hits[0])
            matched_ids = []
            seen: set[str] = set()
            for _, r in addr_hits:
                if r["id"] not in seen:
                    seen.add(r["id"])
                    matched_ids.append(r["id"])
            cited_hex = [f"0x{a:X}" for a, _ in addr_hits[:4]]
            if best_reg.get("status") == "partial":
                decision = "оставить ported"
                reason = f"{port_loc} (`{ad['symbol']}`): код `0x{best_addr:X}` уже внутри `partial`-участка `{best_reg['id']}` — {diff_text}"
            else:
                decision = "partial"
                reason = (
                    f"{port_loc} (`{ad['symbol']}`) подменяет/ограничивает `LE:1 0x{best_addr:X}` "
                    f"(`{best_reg['id']}`, `0x{int(best_reg['start']):X}..0x{int(best_reg['end']):X}`): {diff_text}"
                )

        items.append(
            {
                "file": ad["file"],
                "line": line_no,
                "symbol": ad["symbol"],
                "kind": ad["kind"],
                "decision": decision,
                "matched_regions": matched_ids[:3],
                "cited_addresses": cited_hex,
                "difference": diff_text,
                "reason": reason,
            }
        )

    counts = Counter(i["decision"] for i in items)
    return {
        "format_version": 2,
        "total": len(items),
        "counts": {k: counts.get(k, 0) for k in DECISIONS},
        "items": items,
    }


def render_doc(payload: dict[str, Any]) -> str:
    c = payload["counts"]
    lines = [
        "# Предложения пометок `partial` для адаптеров без пометки (G77, переработка)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/adapter_partial_proposal.py --write`.",
        "Машиночитаемые данные: [adapter-partial-proposal.json](../tests/fixtures/adapter-partial-proposal.json).",
        "`data/reverse_engineering/annotations.json` **не изменялся** — решения принимает Claude.",
        "",
        "## Методика (исправление замечаний к `aa5bdb3e`)",
        "",
        "- Слепое сопоставление по имени файла `implementation` **удалено**.",
        "- Все адреса данных в квадратных скобках (`[1F10]`, `[1EC6]`, `[1CA9]`, `[1972]` и т. п.) и слоты `FS:` **вырезаются** перед поиском адресов кода.",
        "- Сопоставляются **только явные адреса кода** из комментария/метода адаптера с `code`-участками `LE:1`.",
        "- Если адрес кода не указан → **`диапазона нет`**; если адрес не попал в `code`-диапазон `LE:1` (например, смещение WRK или вне разметки) → **`не доказано`**.",
        "- У каждого предложения `partial` указаны конкретный адрес кода, строка порта и собственное отличие поведения (без шаблонных повторов).",
        "",
        "## Итог",
        "",
        f"- Всего адаптеров без `partial` в живом [adapter-registry.md](adapter-registry.md): **{payload['total']}**.",
        f"- `partial`: **{c['partial']}**.",
        f"- `оставить ported` (исключения пользователя / тестовые обёртки / уже внутри `partial`): **{c['оставить ported']}**.",
        f"- `не доказано` (адрес не найден в `LE:1 code` — вероятно WRK/LE:3 или вне разметки): **{c['не доказано']}**.",
        f"- `диапазона нет` (нет явного адреса кода в комментарии): **{c['диапазона нет']}**.",
        "",
        "## Таблица предложений",
        "",
        "| `файл:строка` | Символ | Вид | Предложение | Адрес(а) кода | Участок `LE:1` | Обоснование и отличие |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for it in payload["items"]:
        addrs = ", ".join(f"`{a}`" for a in it["cited_addresses"]) or "—"
        regs = ", ".join(f"`{r}`" for r in it["matched_regions"]) or "—"
        reason = it["reason"].replace("|", "\\|")
        lines.append(
            f"| `{it['file']}:{it['line']}` | `{it['symbol']}` | {it['kind']} | **{it['decision']}** | {addrs} | {regs} | {reason} |"
        )

    lines.extend(
        [
            "",
            "## Что сделать Claude",
            "",
            "1. Проверить строки **`partial`** (все привязаны к явному адресу кода, без слепого file-matching) и разметить нужные участки в `annotations.json`.",
            "2. Для строк **`не доказано`** уточнить адреса в WRK/LE:3, если требуется сужение `ported`.",
            "3. После правок прогнать `python3 tools/audit_annotations.py --check` и `python3 tools/adapter_registry.py --check`.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build/check G77 reworked adapter partial proposal.")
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
        print(f"G77 reworked proposal JSON and doc are up to date ({payload['total']} items)")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
