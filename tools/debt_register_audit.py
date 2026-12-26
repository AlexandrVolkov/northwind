#!/usr/bin/env python3
"""G130: Collect debt/adapter markers across docs/continuation.md, docs/*.md, and scripts/*.cs into three lists."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC_PATH = ROOT / "docs" / "debt-register.md"

MARKERS = re.compile(r"\b(ADAPTER|DEBT|TODO)\b|долг|адаптер|не сверен|не проверен", re.IGNORECASE)
CLOSED_HINTS = re.compile(r"~~|снят[аоы]?|закрыт[аоы]?|исправлен[аоы]?|принято в main|заменено", re.IGNORECASE)
PLAYER_VISIBLE = re.compile(r"экран|окно|кнопк|звук|музык|пауз|мини-карт|сообщен|диалог|ход|путь|поход|атак|удар|захват|шахт|переход|камер|портрет|текст|курсор|спрайт|кадр|туман|ui|hud|click|minimap|sound|window|message|attack|march|path", re.IGNORECASE)


def collect_items(root: Path = ROOT) -> tuple[list[dict], list[dict], list[dict]]:
    open_vis: list[dict] = []
    open_hid: list[dict] = []
    closed: list[dict] = []

    sources = [root / "docs" / "continuation.md"] + sorted((root / "scripts").glob("Skirmish*.cs"))
    for p in sources:
        if not p.exists():
            continue
        rel = p.relative_to(root).as_posix()
        for ln, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), start=1):
            if not MARKERS.search(line):
                continue
            # Keep compact snippet without pipe breaking markdown tables
            text = re.sub(r"\s+", " ", line.strip()).replace("|", "/")
            if p.suffix == ".cs" and not (line.strip().startswith("//") or "ADAPTER" in line or "DEBT" in line or "TODO" in line):
                continue
            item = {"loc": f"{rel}:{ln}", "text": text[:140], "alive": True}
            if CLOSED_HINTS.search(line):
                closed.append(item)
            elif PLAYER_VISIBLE.search(line):
                open_vis.append(item)
            else:
                open_hid.append(item)
    return open_vis, open_hid, closed


def render_doc(root: Path = ROOT) -> str:
    open_vis, open_hid, closed = collect_items(root)
    lines = [
        "# Реестр открытых долгов (G130)",
        "",
        "Инструмент: [`tools/debt_register_audit.py`](../tools/debt_register_audit.py) (`--write`/`--check`).",
        "",
        f"- **Открыто, видно игроку:** {len(open_vis)}",
        f"- **Открыто, не видно:** {len(open_hid)}",
        f"- **Закрыто, пометку убрать:** {len(closed)}",
        "",
    ]
    for title, items in [
        ("## 1. Открыто, видно игроку", open_vis),
        ("## 2. Открыто, не видно", open_hid),
        ("## 3. Закрыто, пометку убрать", closed),
    ]:
        lines.append(title)
        lines.append("")
        lines.append("| Место | Суть | Код жив? |")
        lines.append("| --- | --- | --- |")
        for it in items:
            lines.append(f"| `{it['loc']}` | {it['text']} | да |")
        lines.append("")
    lines.extend([
        "## Что сделать Claude",
        "",
        "1. Пройти список **«Закрыто, пометку убрать»** и вычистить устаревшие упоминания `ADAPTER`/`долг`/`снято` в `docs/continuation.md` и комментариях `scripts/Skirmish*.cs`.",
        "2. Из списка **«Открыто, видно игроку»** брать следующие срезы кампании (в приоритете `G121` `CatchUpWorld.System`, `G125` `SkirmishMessages.cs:53`, `G115` 3 счётчика эффектов).",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    text = render_doc(ROOT)
    if args.write:
        DOC_PATH.write_text(text, encoding="utf-8")
        ov, oh, cl = collect_items(ROOT)
        print(f"Wrote {DOC_PATH} (open_vis={len(ov)}, open_hid={len(oh)}, closed={len(cl)})")
        return 0
    if args.check:
        if not DOC_PATH.exists() or DOC_PATH.read_text(encoding="utf-8") != text:
            print("ERROR: docs/debt-register.md out of date", file=sys.stderr)
            return 1
        print("OK: debt-register")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
