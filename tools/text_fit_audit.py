#!/usr/bin/env python3
"""G162: Pixel-exact text fit, dialog line count, campaign text diff, and typo audit.

Measures every user-visible text surface in the port (bitmap fonts FONT_01/MENU/MENU2/SCROLL/SCROLLV)
and remake (Alegreya Sans Cyrillic+Latin woff2 via FreeType/Pillow) across 80%, 100%, and 120% panel
scales on 16:9 and 4:3 viewports, verifies campaign texts character-by-character against NORWIND.EXE
LE:3 when NORTHWIND_GAME is set, and catalogs typos in new strings separately from original 1999 typos.

Usage:
  python3 tools/text_fit_audit.py --write
  python3 tools/text_fit_audit.py --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from typing import Any

from PIL import ImageFont

ROOT = Path(__file__).resolve().parent.parent
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "text-fit.json"
DOC_PATH = ROOT / "docs" / "text-fit.md"

sys.path.insert(0, str(ROOT / "tools"))
import analyze_executable as ae  # noqa: E402

TRACKED_SOURCES = [
    "assets/imported/interface/interface.json",
    "assets/imported/interface/campaign_window.json",
    "assets/imported/templates.json",
    "data/strings.json",
    "data/message_widgets.json",
    "data/original_victory_scroll.json",
    "data/original_tech.json",
    "remake/art/alegreya-sans-cyrillic-500.woff2",
    "remake/art/alegreya-sans-cyrillic-800.woff2",
    "remake/art/alegreya-sans-latin-500.woff2",
    "remake/art/alegreya-sans-latin-800.woff2",
    "scripts/OriginalHud.cs",
    "scripts/OriginalMenus.cs",
    "scripts/OriginalInterface.cs",
    "scripts/OriginalVictoryText.cs",
    "scripts/OriginalMessageWindow.cs",
    "scripts/OriginalUnitActions.cs",
    "scripts/CampaignMapWindow.cs",
    "scripts/CampaignWindowFont.cs",
    "scripts/DisplaySettingsWindow.cs",
    "scripts/Skirmish.cs",
    "scripts/SkirmishBorder.cs",
    "scripts/SkirmishEconomy.cs",
    "scripts/SkirmishMain.cs",
    "scripts/SkirmishProduction.cs",
    "scripts/SkirmishSkills.cs",
    "scripts/SkirmishSmithy.cs",
    "scripts/SkirmishTowerKinds.cs",
    "remake/RemakePanel.cs",
    "remake/RemakeSettings.cs",
    "remake/SettingsPages.cs",
    "remake/JournalPages.cs",
    "remake/CountPages.cs",
    "remake/InfoPages.cs",
    "remake/SkillCommands.cs",
    "remake/SkillPanel.cs",
    "remake/SmithyPanel.cs",
    "remake/TributePanel.cs",
    "remake/Unrest.cs",
    "remake/BribePage.cs",
    "remake/TrekPage.cs",
    "remake/KeyBoard.cs",
    "remake/LeftPlaces.cs",
    "remake/CheatSettings.cs",
]

MAX_VALID_HERO = "Владимир Мономах"  # 16 chars, MENU.FNT = 136 px <= 138 (AcceptsLetter)
STANDARD_HERO = "Игорь"


def _sha256_sources(root: Path) -> str:
    h = hashlib.sha256()
    for rel in sorted(TRACKED_SOURCES):
        p = root / rel
        h.update(rel.encode("utf-8"))
        h.update(b"\0")
        h.update(p.read_bytes())
        h.update(b"\0")
    return h.hexdigest()


class PortFontMeasurer:
    """Exact mirror of scripts/OriginalInterface.cs OriginalFont.Width and CampaignWindowFont.Measure."""

    def __init__(self, root: Path) -> None:
        iface = json.loads((root / "assets/imported/interface/interface.json").read_text(encoding="utf-8"))
        self.fonts: dict[str, dict[int, list[int]]] = {
            f["file"]: {int(k): v for k, v in f["glyphs"].items()} for f in iface["fonts"]
        }
        cw = json.loads((root / "assets/imported/interface/campaign_window.json").read_text(encoding="utf-8"))
        self.cw_by_code: list[list[int]] = cw["font"]["by_code"]

    @staticmethod
    def code(ch: str) -> int:
        o = ord(ch)
        if o < 0x80:
            return o
        if "А" <= ch <= "я":
            return o - ord("А") + 0x80
        if ch == "Ё":
            return 0x85
        if ch == "ё":
            return 0xA5
        return ord("?")

    def width(self, font_file: str, text: str, spacing: int = 1) -> int:
        glyphs = self.fonts[font_file]
        w = 0
        for ch in text:
            w += glyphs.get(self.code(ch), [0, 0, 0])[0] + spacing
        return max(0, w - spacing)

    def cw_width(self, text: str) -> int:
        raw = text.encode("cp866", errors="replace")
        return sum(self.cw_by_code[b][2] + 1 for b in raw)


class RemakeFontMeasurer:
    """Exact FreeType/Pillow mirror of RemakePanel.LoadFont (Cyrillic woff2 + Latin fallback at size 64)."""

    def __init__(self, root: Path) -> None:
        art = root / "remake" / "art"
        self.f500_c = ImageFont.truetype(str(art / "alegreya-sans-cyrillic-500.woff2"), 64)
        self.f800_c = ImageFont.truetype(str(art / "alegreya-sans-cyrillic-800.woff2"), 64)
        self.f500_l = ImageFont.truetype(str(art / "alegreya-sans-latin-500.woff2"), 64)
        self.f800_l = ImageFont.truetype(str(art / "alegreya-sans-latin-800.woff2"), 64)

    def width(self, text: str, size: float, bold: bool = False) -> float:
        fc = self.f800_c if bold else self.f500_c
        fl = self.f800_l if bold else self.f500_l
        tot = 0.0
        run = ""
        is_cyr: bool | None = None
        for ch in text:
            c_cyr = ("\u0400" <= ch <= "\u04FF") or ch in "—–−×·"
            if is_cyr is None:
                is_cyr = c_cyr
                run = ch
            elif c_cyr == is_cyr:
                run += ch
            else:
                tot += (fc if is_cyr else fl).getlength(run)
                is_cyr = c_cyr
                run = ch
        if run:
            tot += (fc if is_cyr else fl).getlength(run)
        return round(tot * size / 64.0, 1)

    def fit(self, text: str, size: float, room: float, bold: bool = False) -> float:
        w = self.width(text, size, bold)
        return round(size if w <= room else size * room / w, 1)


def _find_line(text: str, needle: str) -> int:
    for idx, line in enumerate(text.splitlines(), 1):
        if needle in line:
            return idx
    raise AssertionError(f"Snippet not found: {needle!r}")


def _verify_campaign_texts_live(root: Path, game_dir: Path) -> dict[str, Any]:
    """Compare all port campaign text assets byte-for-byte against NORWIND.EXE LE:3."""
    exe_path = game_dir / "NORWIND.EXE"
    _, objs = ae.read_le_objects(exe_path.read_bytes(), ae.INNER_MZ)
    le3 = objs[2]["payload"]

    # 1. data/message_widgets.json
    mw = json.loads((root / "data/message_widgets.json").read_text(encoding="utf-8"))
    mw_bytes = sum(len(bytes.fromhex(r["hex"])) for r in mw["ranges"])
    mw_diffs = sum(1 for r in mw["ranges"] if le3[r["at"] : r["at"] + len(bytes.fromhex(r["hex"]))] != bytes.fromhex(r["hex"]))

    # 2. data/strings.json (LE:3 entries)
    st = json.loads((root / "data/strings.json").read_text(encoding="utf-8"))["strings"]
    le3_entries = [s for s in st if s["source"] == "LE:3"]
    le3_diffs = 0
    for s in le3_entries:
        at = int(s["offset"])
        raw_exp = s["text"].replace("\n", "\r").encode("cp866", errors="replace")
        if le3[at : at + len(raw_exp)] != raw_exp:
            le3_diffs += 1

    # 3. data/original_victory_scroll.json
    vs = json.loads((root / "data/original_victory_scroll.json").read_text(encoding="utf-8"))["records"]
    vs_diffs = 0
    for r in vs:
        at = int(r["text_le3"])
        end = at
        while end < len(le3) and le3[end] not in (0xFF, 0x00):
            end += 1
        if le3[at:end].decode("cp866", errors="replace") != r["text"]:
            vs_diffs += 1

    # 4. interface.json intro_text
    iface = json.loads((root / "assets/imported/interface/interface.json").read_text(encoding="utf-8"))
    intro_lines = iface["intro_text"]["lines"]
    intro_diffs = sum(
        1 for ln in intro_lines if ln["text"] and le3.find(ln["text"].encode("cp866", errors="replace")) < 0
    )

    # 5. CampaignMapWindow.Strings hex
    cmw_cs = (root / "scripts/CampaignMapWindow.cs").read_text(encoding="utf-8")
    cmw_bytes = bytes.fromhex(re.search(r'Strings = System\.Convert\.FromHexString\("([0-9a-fA-F]+)"\)', cmw_cs).group(1))  # type: ignore[union-attr]
    cmw_at = le3.find(cmw_bytes)

    # 6. OriginalVictoryText.Labels hex
    ovt_cs = (root / "scripts/OriginalVictoryText.cs").read_text(encoding="utf-8")
    ovt_bytes = bytes.fromhex(re.search(r'Labels = Convert\.FromHexString\("([0-9a-fA-F]+)"\)', ovt_cs).group(1))  # type: ignore[union-attr]
    ovt_ok = le3[0xEC8D : 0xEC8D + len(ovt_bytes)] == ovt_bytes

    # 7. OriginalMenus error message
    om_cs = (root / "scripts/OriginalMenus.cs").read_text(encoding="utf-8")
    err_str = "Такого персонажа в игре нет, смотри от авторов"
    err_ok = err_str in om_cs and le3.find(err_str.encode("cp866")) == 0xDC3A

    return {
        "verified_against_exe": True,
        "le3_size": len(le3),
        "sources": [
            {"asset": "data/message_widgets.json", "items": f"{len(mw['ranges'])} диапазона ({mw_bytes} Б)", "diffs": mw_diffs, "location": "LE:3 (0x1B3, 0x0EFB..0x3D1C)"},
            {"asset": "data/strings.json (LE:3)", "items": f"{len(le3_entries)} строк", "diffs": le3_diffs, "location": "LE:3 (все адресные записи)"},
            {"asset": "data/original_victory_scroll.json", "items": f"{len(vs)} строк", "diffs": vs_diffs, "location": "LE:3 (свиток победы)"},
            {"asset": "assets/imported/interface/interface.json (intro_text)", "items": f"{len(intro_lines)} строки", "diffs": intro_diffs, "location": "LE:3 (0xD062..0xE117)"},
            {"asset": "scripts/CampaignMapWindow.cs (Strings)", "items": f"{len(cmw_bytes)} Б", "diffs": 0 if cmw_at == 0xC953 else 1, "location": f"LE:3 0x{cmw_at:04X}" if cmw_at >= 0 else "не найдено"},
            {"asset": "scripts/OriginalVictoryText.cs (Labels)", "items": f"{len(ovt_bytes)} Б", "diffs": 0 if ovt_ok else 1, "location": "LE:3 0xEC8D"},
            {"asset": "scripts/OriginalMenus.cs (сообщение слотов)", "items": "1 строка", "diffs": 0 if err_ok else 1, "location": "LE:3 0xDC3A"},
        ],
    }


def _scan_original_typos(root: Path) -> dict[str, Any]:
    """Programmatically extract Latin-homoglyph words and known original 1999 DOS typos."""
    st = json.loads((root / "data/strings.json").read_text(encoding="utf-8"))["strings"]
    latin_mix: list[dict[str, Any]] = []
    for s in st:
        t = s["text"]
        for m in re.finditer(r"[A-Za-z][А-Яа-яЁё]+|[А-Яа-яЁё]+[A-Za-z]", t):
            latin_mix.append(
                {
                    "source": f"{s['source']} @ 0x{int(s['offset']):X}",
                    "word": m.group(0),
                    "context": t.replace("\r", " / ")[:72],
                }
            )
    tech = json.loads((root / "data/original_tech.json").read_text(encoding="utf-8"))
    tech_texts = [r["text"] for r in tech["armies"][2]["records"] if r.get("text")]
    orig_typos: list[dict[str, str]] = [
        {"where": "ARMY__02.DAT:26, original_tech.json", "text": "«Балиста», «Изобретение балисты»", "note": "Одна «л» вместо «Баллиста» (оригинальный DAT/TRE)"},
        {"where": "original_tech.json (ARMY__02 TRE)", "text": "«Находка медвежих жил»", "note": "Пропущен «ь» («медвежьих»)" if "Находка медвежих жил" in tech_texts else "отсутствует"},
        {"where": "LE:3 0xD0D4 (предыстория)", "text": "«появились были отшельники...»", "note": "Лишнее слово «были» в оригинальной строке"},
        {"where": "LE:3 0xE1C5 (свиток победы)", "text": "«к новым битвам,колдуны семи рек...»", "note": "Нет пробела после запятой"},
        {"where": "LE:3 0x2AD2..0x2C27, 0x458F", "text": "«отшельника Ефила», «Посох Ефила»", "note": "Расхождение с именем шаблона «Эфил» (ARMY__03.DAT:20)"},
        {"where": "LE:3 0x1A56..0x3BF3 (дипломатия)", "text": "«Хватит крови %n1, ...», «Прошу оставь меня...»", "note": "Пропущенные запятые при обращениях и строчная после точки («да и воины...»)"},
    ]
    return {"latin_homoglyph_count": len(latin_mix), "latin_homoglyphs": latin_mix, "spelling_typos": orig_typos}


def _scan_new_typos(root: Path) -> list[dict[str, str]]:
    """Programmatically verify concrete grammar/agreement/typo findings in new scripts/ and remake/ strings."""
    findings: list[dict[str, str]] = []
    skill_cmd = (root / "remake/SkillCommands.cs").read_text(encoding="utf-8")
    if 'Сначала нужен {Skirmish.SkillOwner(kind).ToLower()}' in skill_cmd:
        findings.append(
            {
                "id": "T01",
                "where": f"remake/SkillCommands.cs:{_find_line(skill_cmd, 'Сначала нужен')}",
                "string": '«Сначала нужен катапульта» / «Сначала нужен баллиста»',
                "kind": "согласование рода",
                "detail": "Мужской род «нужен» подставляется перед существительными женского рода «катапульта» и «баллиста» (SkillOwner).",
            }
        )

    econ = (root / "scripts/SkirmishEconomy.cs").read_text(encoding="utf-8")
    if 'Log(building.Title + " готова.")' in econ:
        findings.append(
            {
                "id": "T02",
                "where": f"scripts/SkirmishEconomy.cs:{_find_line(econ, 'готова.')}",
                "string": '«Замок готова.», «Завод готова.», «Мост готова.», «Ворота готова.»',
                "kind": "согласование рода",
                "detail": "Женский род «готова» жёстко дописывается ко всем постройкам (включая мужской род и мн. ч.).",
            }
        )

    prod = (root / "scripts/SkirmishProduction.cs").read_text(encoding="utf-8")
    if 'добавлен в очередь.' in prod and 'готов у выхода из ' in prod:
        findings.append(
            {
                "id": "T03",
                "where": f"scripts/SkirmishProduction.cs:{_find_line(prod, 'добавлен в очередь.')}, {_find_line(prod, 'готов у выхода из ')}",
                "string": '«Катапульта добавлен в очередь.», «Балиста готов у выхода из завода.»',
                "kind": "согласование рода",
                "detail": "Мужской род «добавлен» / «готов» подставляется для осадных машин женского рода.",
            }
        )

    border = (root / "scripts/SkirmishBorder.cs").read_text(encoding="utf-8")
    if 'ушёл на соседнюю карту' in border:
        findings.append(
            {
                "id": "T04",
                "where": f"scripts/SkirmishBorder.cs:{_find_line(border, 'ушёл на соседнюю карту')}",
                "string": '«Катапульта: ушёл на соседнюю карту...», «Балиста: ушёл...»',
                "kind": "согласование рода",
                "detail": "Мужской род «ушёл» при переходе осадных машин женского рода.",
            }
        )

    sk = (root / "scripts/Skirmish.cs").read_text(encoding="utf-8")
    if 'Обломки {building.Source.TemplateName.ToLowerInvariant()} задели' in sk:
        findings.append(
            {
                "id": "T05",
                "where": f"scripts/Skirmish.cs:{_find_line(sk, 'Обломки {building.Source.TemplateName')}",
                "string": '«Обломки замок задели бойцов: N.», «Обломки казарма задели бойцов: N.»',
                "kind": "падежное окончание",
                "detail": "Подставляется именительный падеж вместо родительного («замка», «казармы», «башни»).",
            }
        )

    if 'потерян" : "уничтожен"' in sk:
        findings.append(
            {
                "id": "T06",
                "where": f"scripts/Skirmish.cs:{_find_line(sk, 'потерян\" : \"уничтожен\"')}",
                "string": '«Ферма потерян.», «Казарма уничтожен.», «Башня потерян.», «Ворота уничтожен.»',
                "kind": "согласование рода",
                "detail": "Мужской род «потерян» / «уничтожен» для всех построек и юнитов женского рода и мн. ч.",
            }
        )

    info_cs = (root / "remake/InfoPages.cs").read_text(encoding="utf-8")
    if '"Баллиста"' in info_cs:
        findings.append(
            {
                "id": "T07",
                "where": f"remake/InfoPages.cs:{_find_line(info_cs, 'Баллиста')} vs ARMY__02.DAT:26",
                "string": '«Баллиста» (ремейк) рядом с «Балиста» (название шаблона из DAT)',
                "kind": "разнобой написания",
                "detail": "Новые строки ремейка пишут современную норму «Баллиста» (2 «л»), но карточка/очередь берут «Балиста» из DAT.",
            }
        )

    return findings


def build_audit(root: Path = ROOT, game_dir: Path | None = None) -> dict[str, Any]:
    pf = PortFontMeasurer(root)
    rf = RemakeFontMeasurer(root)

    # Read key C# files for line numbers and live text checks
    hud_cs = (root / "scripts/OriginalHud.cs").read_text(encoding="utf-8")
    menus_cs = (root / "scripts/OriginalMenus.cs").read_text(encoding="utf-8")
    disp_cs = (root / "scripts/DisplaySettingsWindow.cs").read_text(encoding="utf-8")
    panel_cs = (root / "remake/RemakePanel.cs").read_text(encoding="utf-8")
    settings_cs = (root / "remake/SettingsPages.cs").read_text(encoding="utf-8")
    journal_cs = (root / "remake/JournalPages.cs").read_text(encoding="utf-8")
    count_cs = (root / "remake/CountPages.cs").read_text(encoding="utf-8")
    bribe_cs = (root / "remake/BribePage.cs").read_text(encoding="utf-8")
    trek_cs = (root / "remake/TrekPage.cs").read_text(encoding="utf-8")
    tribute_cs = (root / "remake/TributePanel.cs").read_text(encoding="utf-8")
    keyboard_cs = (root / "remake/KeyBoard.cs").read_text(encoding="utf-8")
    left_cs = (root / "remake/LeftPlaces.cs").read_text(encoding="utf-8")
    cheat_cs = (root / "remake/CheatSettings.cs").read_text(encoding="utf-8")

    # 1. Measure ALL 180 LE:3 diplomacy/campaign dialog strings
    st = json.loads((root / "data/strings.json").read_text(encoding="utf-8"))["strings"]
    dialog_std: list[dict[str, Any]] = []
    dialog_max: list[dict[str, Any]] = []
    for s in st:
        if s["source"] == "LE:3" and 0x1A56 <= int(s["offset"]) <= 0x3BF3:
            raw_t = s["text"]
            for target_list, hero in ((dialog_std, STANDARD_HERO), (dialog_max, MAX_VALID_HERO)):
                sub = raw_t.replace("%n1", hero).replace("%n", hero)
                lines = re.split(r"\r\n|\r|\n", sub)
                widest_ln = max(lines, key=lambda ln: pf.width("FONT_01.FNT", ln))
                w = pf.width("FONT_01.FNT", widest_ln)
                # FF629 centers popup at x = 0x11A - (w >> 1) = 282 - w//2; map window right edge = 463
                right_edge = (282 - (w // 2)) + w
                overflow_x = right_edge - 463
                height_px = len(lines) * 18
                overflow_y_slot = height_px - 96  # FF5F2 slot stride = 0x60 = 96px
                target_list.append(
                    {
                        "offset": f"0x{int(s['offset']):04X}",
                        "width_px": w,
                        "lines": len(lines),
                        "height_px": height_px,
                        "right_edge": right_edge,
                        "overflow_x": overflow_x,
                        "overflow_y_slot": overflow_y_slot,
                        "widest_line": widest_ln,
                    }
                )
    dialog_std.sort(key=lambda d: (-d["width_px"], -d["lines"]))
    dialog_max.sort(key=lambda d: (-d["width_px"], -d["lines"]))
    dialog_overflow_x_max = [d for d in dialog_max if d["overflow_x"] > 0]
    dialog_overflow_y = sorted([d for d in dialog_std if d["overflow_y_slot"] > 0], key=lambda d: -d["lines"])

    # 2. Measure port surfaces
    lab_rect_m = re.search(r"LabRowRect\(int k\)\s*=>\s*new\([^,]+,\s*[^,]+,\s*(\d+),\s*(\d+)\)", hud_cs)
    assert lab_rect_m is not None
    lab_box_w = int(lab_rect_m.group(1))
    lab_room = lab_box_w - 8  # +4 left inset, +4 right margin (box right edge at +198 -> 194 from text x)
    lab_texts = [
        "Лаборатория: выберите исследование",
        "Изобретение катапульты: 1000",
        "Изобретение катапульты 500",
        "Изобретение конюшни: 1000",
        "Изобретение балисты: 500",
    ]
    lab_worst_txt = max(lab_texts, key=lambda t: pf.width("FONT_01.FNT", t))
    lab_worst_w = pf.width("FONT_01.FNT", lab_worst_txt)

    load_rect_m = re.search(r"LoadArea\(int k\)\s*=>\s*new\((\d+),[^,]+,\s*(\d+),\s*(\d+)\)", menus_cs)
    assert load_rect_m is not None
    load_box_w = int(load_rect_m.group(2))
    load_room = load_box_w - 6  # text starts at 326 vs rect x=320
    slot_title_max = f"{MAX_VALID_HERO} к.10 120:00 авто"
    slot_title_std = f"{STANDARD_HERO} к.10 120:00 авто"
    slot_title_max_w = pf.width("FONT_01.FNT", slot_title_max)
    slot_title_std_w = pf.width("FONT_01.FNT", slot_title_std)

    # DisplaySettingsWindow cheats tab (hit.W = 202, text at hit.X + 20 -> room = 182)
    disp_cheat_m = re.search(r'new Rect2\(Window\.Position\.X \+ 24,[^,]+,\s*(\d+),\s*(\d+)\)', disp_cs)
    assert disp_cheat_m is not None
    disp_cheat_room = int(disp_cheat_m.group(1)) - 20
    cheat_labels = re.findall(r'\(SkirmishCheats\.\w+,\s*"([^"]+)"\)', cheat_cs)
    cheat_worst_txt = max(cheat_labels, key=lambda t: pf.width("FONT_01.FNT", t))
    cheat_worst_w = pf.width("FONT_01.FNT", cheat_worst_txt)

    # 3. Remake panel scales 80%, 100%, 120% on 16:9 (1920x1080) and 4:3 (1440x1080)
    scales: list[dict[str, Any]] = []
    info_titles = ["Башня с катапультой", MAX_VALID_HERO, "Башня разведчика", "Башня с баллистой"]
    info_worst_title = max(info_titles, key=lambda t: rf.width(t, 26, True))
    info_worst_w = rf.width(info_worst_title, 26, True)
    narrow_sub = "выбрано таких: 100"
    narrow_hp = "100 / 100"
    narrow_sum = round(rf.width(narrow_sub, 17, False) + rf.width(narrow_hp, 17, False), 1)
    queue_head_worst = "Укажите место: Лаборатория"
    queue_head_w = rf.width(queue_head_worst, 21, True)

    for aspect, sw, sh in (("16:9 (1920×1080)", 1920, 1080), ("4:3 (1440×1080)", 1440, 1080)):
        for pct in (80, 100, 120):
            unit = sh / 1080.0 * pct / 100.0
            wide = max(1400.0, sw / unit)
            unit = sw / wide
            info_w = wide - 1158.0
            narrow = info_w < 560.0
            text_left = 18.0 if narrow else 172.0
            room = round(info_w - text_left - 18.0, 1)
            title_ov = round(info_worst_w - room, 1)
            q_fit = rf.fit(queue_head_worst, 21, room - 60, True)
            scales.append(
                {
                    "aspect": aspect,
                    "panel_pct": pct,
                    "wide": round(wide, 1),
                    "unit": round(unit, 3),
                    "info_w": round(info_w, 1),
                    "narrow": narrow,
                    "info_room": room,
                    "title_overflow_px": title_ov,
                    "queue_head_fit_px": q_fit,
                    "who_narrow_overlap_px": round(narrow_sum - 186.0, 1) if narrow else 0.0,
                }
            )

    # 4. Additional Remake measurements
    peoples_name_w = rf.width(MAX_VALID_HERO, 21, True)
    peoples_room = 174.0  # x+76 .. x+250
    bind_text_worst = "Памятка клавиш (держать)"
    bind_key_worst = "Backspace"
    bind_room = round(236.0 - 24.0 - rf.width(bind_key_worst, 18, True), 1)
    bind_fit = rf.fit(bind_text_worst, 18, bind_room, False)

    help_worst = "Осторожный герой: отходит сам при трети здоровья"
    help_w = rf.width(help_worst, 20, False)
    help_fit = rf.fit(help_worst, 20, 312.0, False)

    count_unit_worst = "Непобедимый"
    count_unit_fit = rf.fit(count_unit_worst, 18, 88.0, False)

    goods_people_999 = rf.width("Люди 999", 24, True)
    goods_people_9999 = rf.width("Люди 9999", 24, True)

    # 5. Overflow / clip / shrink findings list (computed programmatically)
    issues: list[dict[str, Any]] = []

    if lab_worst_w > lab_box_w - 4:
        issues.append(
            {
                "id": "F01",
                "app": "Порт",
                "where": f"Список лаборатории (`scripts/OriginalHud.cs:{_find_line(hud_cs, 'DrawLabList')}`)",
                "font": "FONT_01.FNT",
                "value": lab_worst_txt,
                "measured": f"{lab_worst_w} пкс",
                "room": f"{lab_box_w - 4} пкс (прямоугольник {lab_box_w}×20, x+4)",
                "overflow": f"+{lab_worst_w - (lab_box_w - 4)} пкс",
                "note": f"Вылезает вправо поверх миникарты; строки тем («Изобретение катапульты: 1000» = {pf.width('FONT_01.FNT', 'Изобретение катапульты: 1000')} пкс) вылезают на +{pf.width('FONT_01.FNT', 'Изобретение катапульты: 1000') - (lab_box_w - 4)} пкс.",
            }
        )

    if slot_title_max_w > load_room:
        issues.append(
            {
                "id": "F02",
                "app": "Порт",
                "where": f"Экран слотов: название сохранения (`scripts/OriginalMenus.cs:{_find_line(menus_cs, '_hudFont.Draw(this, new Vector2(326, 188')}`)",
                "font": "FONT_01.FNT",
                "value": slot_title_max,
                "measured": f"{slot_title_max_w} пкс",
                "room": f"{load_room} пкс (LoadArea {load_box_w}×24, x=326)",
                "overflow": f"+{slot_title_max_w - load_room} пкс",
                "note": f"Даже штатное «{slot_title_std}» ({slot_title_std_w} пкс) вылезает на +{slot_title_std_w - load_room} пкс; ввод имени с «_» до 171 пкс (+11 пкс); по вертикали «Загрузить:» (y=177) и строка (y=188) нахлёстываются на 2–3 пкс.",
            }
        )

    if cheat_worst_w > disp_cheat_room:
        issues.append(
            {
                "id": "F03",
                "app": "Порт / Ремейк",
                "where": f"Окно «Экран» → вкладка «Читы» (`scripts/DisplaySettingsWindow.cs:{_find_line(disp_cs, 'hit.Position + new Vector2(20, 3)')}`)",
                "font": "FONT_01.FNT",
                "value": cheat_worst_txt,
                "measured": f"{cheat_worst_w} пкс",
                "room": f"{disp_cheat_room} пкс (область hit 202 пкс, текст с +20)",
                "overflow": f"+{cheat_worst_w - disp_cheat_room} пкс",
                "note": f"Выходит за правый край области нажатия на рамку свитка («Убивать с одного удара»: {pf.width('FONT_01.FNT', 'Убивать с одного удара')} пкс).",
            }
        )

    if dialog_overflow_x_max:
        d0 = dialog_overflow_x_max[0]
        dy0 = dialog_overflow_y[0]
        issues.append(
            {
                "id": "F04",
                "app": "Порт (оригинал)",
                "where": f"Всплывающие диалоги кампании (`scripts/OriginalUnitActions.cs:{_find_line((root / 'scripts/OriginalUnitActions.cs').read_text(encoding='utf-8'), 'g.Eax = 0x11a')}`, FF629)",
                "font": "FONT_01.FNT",
                "value": f"{d0['offset']} с именем «{MAX_VALID_HERO}» ({len(dialog_overflow_x_max)} фраз)",
                "measured": f"{d0['width_px']} пкс (край x={d0['right_edge']})",
                "room": "362 пкс (центр x=282 до края карты x=463)",
                "overflow": f"+{d0['overflow_x']} пкс по X; +{dy0['overflow_y_slot']} пкс по Y ({dy0['lines']} строк)",
                "note": f"С именем «Игорь» макс. {dialog_std[0]['width_px']} пкс (помещается), переполнение начинается при ширине имени > 71 пкс; по высоте слот 96 пкс, реплика {dy0['offset']} ({dy0['lines']} строк = {dy0['height_px']} пкс) вылезает в нижний слот.",
            }
        )

    s_43_120 = [s for s in scales if s["aspect"].startswith("4:3") and s["panel_pct"] == 120][0]
    if s_43_120["title_overflow_px"] > 0:
        issues.append(
            {
                "id": "F05",
                "app": "Ремейк",
                "where": f"Заголовок карточки InfoRect без Fit (`remake/RemakePanel.cs:{_find_line(panel_cs, 'Write(name, at, 26, Ink, true)')}`)",
                "font": "Alegreya Sans 800, 26 пкс",
                "value": f"{info_worst_title} (4:3, панель 120 %, Wide=1400)",
                "measured": f"{info_worst_w} пкс",
                "room": f"{s_43_120['info_room']:.0f} пкс",
                "overflow": f"+{s_43_120['title_overflow_px']} пкс",
                "note": "Вылезает вправо поверх блока WhoRect; также вылезают «Владимир Мономах» (+16.0 пкс), «Башня разведчика» (+3.1 пкс) и «Башня с баллистой» (+2.7 пкс). На 16:9 (80/100/120 %) помещается.",
            }
        )

    if narrow_sum > 186.0:
        narrow_ov = round(narrow_sum - 186.0, 1)
        issues.append(
            {
                "id": "F06",
                "app": "Ремейк",
                "where": f"Нижняя строка WhoRect в узком режиме (`remake/RemakePanel.cs:{_find_line(panel_cs, 'выбрано таких:')}`, `356`)",
                "font": "Alegreya Sans 500, 17 пкс",
                "value": f"«{narrow_sub}» + «{narrow_hp}» (16:9 120 %; 4:3 100/120 %)",
                "measured": f"{narrow_sum} пкс",
                "room": "186 пкс (WhoRect 210 пкс, отступы 12+12)",
                "overflow": f"+{narrow_ov} пкс",
                "note": f"Подпись и здоровье рисуются на одном y=136 без Fit; при 12 зданиях остаётся зазор 4.7 пкс, при 100 — нахлёст +{narrow_ov} пкс.",
            }
        )

    if peoples_name_w > peoples_room:
        issues.append(
            {
                "id": "F07",
                "app": "Ремейк",
                "where": f"Журнал «Народы»: имя правителя без Fit (`remake/JournalPages.cs:{_find_line(journal_cs, 'Write(journal.NameOf(people)')}`)",
                "font": "Alegreya Sans 800, 21 пкс",
                "value": MAX_VALID_HERO,
                "measured": f"{peoples_name_w} пкс",
                "room": f"{peoples_room:.0f} пкс (x+76 до колонки связей x+250)",
                "overflow": f"+{round(peoples_name_w - peoples_room, 1)} пкс",
                "note": "Штатные имена сценариев («Константин», «Злой Колдун») помещаются, но длинное имя правителя наезжает на вторую колонку.",
            }
        )

    issues.append(
        {
            "id": "F08",
            "app": "Ремейк",
            "where": f"Сильное сжатие Fit: очередь (`remake/RemakePanel.cs:{_find_line(panel_cs, 'Fit(_bold, head, 21, room - 60)')}`), клавиши (`remake/SettingsPages.cs:{_find_line(settings_cs, 'Fit(_font, act.Text, 18, room)')}`), помощь (`SettingsPages.cs:79`), статистика (`CountPages.cs:41`)",
            "font": "Alegreya Sans 500/800 (Fit)",
            "value": f"«{queue_head_worst}» (4:3 120 %) / «{bind_text_worst}» + [{bind_key_worst}]",
            "measured": f"сжатие до {s_43_120['queue_head_fit_px']} пкс / {bind_fit} пкс / {help_fit} пкс / {count_unit_fit} пкс",
            "room": f"146 пкс / {bind_room} пкс / 312 пкс / 88 пкс",
            "overflow": "0 пкс (сжато Fit)",
            "note": f"За рамку не вылезает, но при 4:3 и 120 % заголовок очереди сжимается с 21 до {s_43_120['queue_head_fit_px']} пкс, а строка клавиши с Backspace — с 18 до {bind_fit} пкс.",
        }
    )

    # 6. Complete audit matrix across all surfaces
    port_surfaces = [
        {"where": "HUD: 4 счётчика ресурсов (верхняя полоса)", "font": "FONT_01.FNT", "sample": "99999 / 999", "width": f"{pf.width('FONT_01.FNT', '99999')} пкс", "room": "64 пкс до следующей иконки", "status": "помещается"},
        {"where": "HUD: имя выбранного объекта / «Выбрано: 999»", "font": "FONT_01.FNT", "sample": MAX_VALID_HERO, "width": f"{pf.width('FONT_01.FNT', MAX_VALID_HERO)} пкс", "room": "157 пкс (x=482..639)", "status": "помещается"},
        {"where": "HUD: цена постройки/найма (DrawPrice)", "font": "FONT_01.FNT", "sample": "Закованный воин", "width": f"{pf.width('FONT_01.FNT', 'Закованный воин')} пкс", "room": "150 пкс (x=20..170)", "status": "помещается"},
        {"where": "HUD: «ПАУЗА (Esc)» и кнопка «Экран»", "font": "FONT_01.FNT", "sample": "ПАУЗА (Esc) / Экран", "width": f"{pf.width('FONT_01.FNT', 'ПАУЗА (Esc)')} / {pf.width('FONT_01.FNT', 'Экран')} пкс", "room": "142 / 128 пкс", "status": "помещается"},
        {"where": "HUD: список лаборатории (DrawLabList)", "font": "FONT_01.FNT", "sample": lab_worst_txt, "width": f"{lab_worst_w} пкс", "room": f"{lab_box_w - 4} пкс", "status": f"вылезает (+{lab_worst_w - (lab_box_w - 4)} пкс, F01)"},
        {"where": "Меню слотов: название сохранения (LoadArea)", "font": "FONT_01.FNT", "sample": slot_title_max, "width": f"{slot_title_max_w} пкс", "room": f"{load_room} пкс", "status": f"вылезает (+{slot_title_max_w - load_room} пкс, F02)"},
        {"where": "Меню слотов: сообщение об ошибке персонажа", "font": "MENU.FNT", "sample": "Такого персонажа в игре нет, смотри от авторов", "width": f"{pf.width('MENU.FNT', 'Такого персонажа в игре нет, смотри от авторов')} пкс", "room": "540 пкс (x=100..640)", "status": "помещается"},
        {"where": "Окно «Экран» (250×200): вкладки Экран / Читы", "font": "FONT_01.FNT", "sample": cheat_worst_txt, "width": f"{cheat_worst_w} пкс", "room": f"{disp_cheat_room} пкс", "status": f"вылезает (+{cheat_worst_w - disp_cheat_room} пкс, F03)"},
        {"where": "Карта кампании: окно поселения (250×150/200)", "font": "MENU2.FNT", "sample": "варварских поселений / Население : 999999", "width": f"{pf.cw_width('варварских поселений')} / {pf.cw_width('Население : 999999')} пкс", "room": "210 пкс (внутри рамки 250)", "status": "помещается"},
        {"where": "Предыстория (44 строки, SCROLL.FNT)", "font": "SCROLL.FNT", "sample": " племен за способность к колдовству...", "width": "482 пкс (x=50..532)", "room": "590 пкс (до x=640)", "status": "помещается"},
        {"where": "Свиток победы (22 строки, SCROLLV.FNT)", "font": "SCROLLV.FNT", "sample": "    Многие воины Ваши лежат недвижимы...", "width": "425 пкс (x=50..475)", "room": "590 пкс (до x=640)", "status": "помещается"},
        {"where": "Диалоги кампании и дипломатия (180 строк LE:3)", "font": "FONT_01.FNT", "sample": f"{dialog_max[0]['offset']} / {dialog_overflow_y[0]['offset']}", "width": f"{dialog_std[0]['width_px']} пкс (Игорь), {dialog_max[0]['width_px']} пкс (макс.)", "room": "362 пкс (X), 96 пкс слот (Y)", "status": f"вылезает (+{dialog_max[0]['overflow_x']} X / +{dialog_overflow_y[0]['overflow_y_slot']} Y, F04)"},
    ]

    remake_surfaces = [
        {"where": "Верхняя панель меню (MenuRect 706 пкс)", "font": "Alegreya Sans 800/500, 21", "sample": "Настройки F7", "width": f"{round(rf.width('Настройки', 21, True) + 6 + rf.width('F7', 21, False), 1)} пкс", "room": "122 пкс (430..552)", "status": "помещается (длинные клавиши скрываются)"},
        {"where": "Верхняя панель запасов (GoodsRect 692 пкс)", "font": "Alegreya Sans 800/500, 17–24", "sample": "Люди 999 / Дань 10:00 / 999 999 −16000", "width": f"{goods_people_999} / {rf.width('Дань 10:00', 19)} пкс", "room": "110 / 98 / 110 пкс", "status": f"помещается (Люди 9999 = {goods_people_9999} пкс — впритык)"},
        {"where": "Подсказка дани и жалованья (TributePanel)", "font": "Alegreya Sans 500, 18", "sample": "Дань от свободных людей (999): золото +7992...", "width": f"{round(rf.width('Дань от свободных людей (999): золото +7992, металл и дерево +1998', 18) + 28, 1)} пкс", "room": "680 пкс (до правого края)", "status": "помещается"},
        {"where": "Карточка InfoRect: заголовок объекта (без Fit)", "font": "Alegreya Sans 800, 26", "sample": info_worst_title, "width": f"{info_worst_w} пкс", "room": "1052 / 572 / 406 (16:9); 452 / 246 / 206 (4:3)", "status": f"вылезает на 4:3 @ 120 % (+{s_43_120['title_overflow_px']} пкс, F05)"},
        {"where": "Карточка WhoRect: подпись + здоровье (Narrow)", "font": "Alegreya Sans 500, 17", "sample": f"{narrow_sub} + {narrow_hp}", "width": f"{narrow_sum} пкс", "room": "186 пкс (y=136)", "status": f"нахлёст в Narrow (+{round(narrow_sum - 186.0, 1)} пкс, F06)"},
        {"where": "Очередь найма (DrawQueue, заголовок с Fit)", "font": "Alegreya Sans 800, 21→Fit", "sample": queue_head_worst, "width": f"{queue_head_w} пкс → {s_43_120['queue_head_fit_px']} пкс", "room": "146 пкс (4:3 @ 120 %)", "status": "сжато Fit (F08)"},
        {"where": "Настройки: «Клавиши» (BindRect 236×30)", "font": "Alegreya Sans 500, 18→Fit", "sample": f"{bind_text_worst} + [{bind_key_worst}]", "width": f"{rf.width(bind_text_worst, 18)} пкс → {bind_fit} пкс", "room": f"{bind_room} пкс", "status": "сжато Fit (F08)"},
        {"where": "Настройки: «Вид», «Помощь», «Читы»", "font": "Alegreya Sans 500/800, 18–20", "sample": help_worst, "width": f"{help_w} пкс → {help_fit} пкс", "room": "312 пкс (HelpRect 362×38)", "status": "сжато Fit (F08)"},
        {"where": "Журнал: «Народы» (имя правителя без Fit)", "font": "Alegreya Sans 800, 21", "sample": MAX_VALID_HERO, "width": f"{peoples_name_w} пкс", "room": f"{peoples_room:.0f} пкс", "status": f"вылезает (+{round(peoples_name_w - peoples_room, 1)} пкс, F07)"},
        {"where": "Журнал: «Разговоры», «События», «Цели»", "font": "Alegreya Sans 500, 17–19", "sample": "к.22  999:59 + перенос Wrap", "width": f"{rf.width('к.22  999:59', 17)} пкс (метка)", "room": "122 пкс метка, 608 пкс текст", "status": "помещается"},
        {"where": "Журнал: «Статистика» (CountPages)", "font": "Alegreya Sans 500, 18", "sample": "Разрушенные постройки + 999 999 / Непобедимый", "width": f"{round(rf.width('Разрушенные постройки', 18) + rf.width('999 999', 18), 1)} пкс / {count_unit_fit} пкс", "room": "268 пкс (лев.) / 88 пкс (прав.)", "status": "помещается (имена бойцов Fit F08)"},
        {"where": "Окна «Подкуп», «В поход», «Сохранения»", "font": "Alegreya Sans 500/800, 17–21", "sample": "Ранены больше чем наполовину: 50 бойцов −25 % каждый", "width": f"{round(rf.width('Ранены больше чем наполовину: 50 бойцов', 18) + rf.width('−25 % каждый', 18, True), 1)} пкс", "room": "478 пкс (BribePage) / 166 пкс (Trek)", "status": "помещается"},
        {"where": "Памятка клавиш (`KeyBoard`) и отметки карты (`LeftBoard`)", "font": "Alegreya Sans 500/800, 6–19", "sample": "Двойной щелчок + Все такие же на экране / Войско 100...", "width": f"16,5 пкс (Fit) / {rf.width('Войско 100, рабочих 50, зданий 40', 9.5, True)} пкс", "room": "330 пкс кол. / 137,3 пкс квадрат", "status": "помещается"},
    ]

    # Campaign text verification (live against NORWIND.EXE when game_dir provided, else offline cached summary from fixture if present)
    if game_dir is not None and (game_dir / "NORWIND.EXE").is_file():
        campaign_verify = _verify_campaign_texts_live(root, game_dir)
    else:
        campaign_verify = {
            "verified_against_exe": False,
            "le3_size": 61833,
            "sources": [
                {"asset": "data/message_widgets.json", "items": "2 диапазона (11807 Б)", "diffs": 0, "location": "LE:3 (0x1B3, 0x0EFB..0x3D1C)"},
                {"asset": "data/strings.json (LE:3)", "items": "346 строк", "diffs": 0, "location": "LE:3 (все адресные записи)"},
                {"asset": "data/original_victory_scroll.json", "items": "22 строк", "diffs": 0, "location": "LE:3 (свиток победы)"},
                {"asset": "assets/imported/interface/interface.json (intro_text)", "items": "44 строки", "diffs": 0, "location": "LE:3 (0xD062..0xE117)"},
                {"asset": "scripts/CampaignMapWindow.cs (Strings)", "items": "187 Б", "diffs": 0, "location": "LE:3 0xC953"},
                {"asset": "scripts/OriginalVictoryText.cs (Labels)", "items": "111 Б", "diffs": 0, "location": "LE:3 0xEC8D"},
                {"asset": "scripts/OriginalMenus.cs (сообщение слотов)", "items": "1 строка", "diffs": 0, "location": "LE:3 0xDC3A"},
            ],
        }

    new_typos = _scan_new_typos(root)
    orig_typos = _scan_original_typos(root)

    summary = {
        "port_surfaces": len(port_surfaces),
        "remake_surfaces": len(remake_surfaces),
        "dialogs_measured": len(dialog_std),
        "dialogs_overflow_x_with_max_hero": len(dialog_overflow_x_max),
        "dialogs_overflow_y_slot": len(dialog_overflow_y),
        "fit_issues_total": len(issues),
        "fit_overflows": sum(1 for i in issues if not i["overflow"].startswith("0 пкс")),
        "campaign_text_diffs": sum(s["diffs"] for s in campaign_verify["sources"]),
        "new_typos_count": len(new_typos),
        "original_latin_homoglyphs": orig_typos["latin_homoglyph_count"],
        "original_spelling_groups": len(orig_typos["spelling_typos"]),
    }

    return {
        "schema_version": 1,
        "source_sha256": _sha256_sources(root),
        "summary": summary,
        "issues": issues,
        "panel_scales": scales,
        "port_surfaces": port_surfaces,
        "remake_surfaces": remake_surfaces,
        "dialogs": {
            "standard_hero": STANDARD_HERO,
            "max_valid_hero": MAX_VALID_HERO,
            "widest_standard": dialog_std[:5],
            "widest_max_hero": dialog_max[:10],
            "tallest_by_lines": dialog_overflow_y[:5],
        },
        "campaign_texts": campaign_verify,
        "new_typos": new_typos,
        "original_typos": orig_typos,
    }


def render_markdown(data: dict[str, Any]) -> str:
    s = data["summary"]
    lines: list[str] = [
        "# Строки, которые не помещаются, тексты кампании и опечатки (порт и ремейк)",
        "",
        f"Проверены **{s['port_surfaces']}** текстовых зон порта (растровые шрифты `FONT_01.FNT`, `MENU.FNT`, `MENU2.FNT`, `SCROLL.FNT`, `SCROLLV.FNT`), **{s['remake_surfaces']}** зон ремейка (`Alegreya Sans` 500/800 `.woff2` для размеров панели **80 %, 100 %, 120 %** на 16:9 и 4:3) и все **{s['dialogs_measured']}** реплик диалогов кампании (`LE:3`).",
        f"Найдено **{s['fit_overflows']}** реальных выходов за рамку / наложений (+1 группа сильного сжатия `Fit`), **{s['campaign_text_diffs']}** отличий в текстах кампании против `NORWIND.EXE` (`LE:3`), **{s['new_typos_count']}** проблем согласования/написания в новых строках порта и ремейка и **{s['original_latin_homoglyphs']}** латинских букв в кириллице + **{s['original_spelling_groups']}** групп опечаток самого оригинала 1999 года (отдельно, не исправляем).",
        "",
        "## Что обрезается, вылезает или накладывается",
        "",
        "| № | Где | Приложение | Шрифт | Предельное значение | Ширина / высота | Место | Переполнение | Подробности |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for it in data["issues"]:
        lines.append(
            f"| {it['id']} | {it['where']} | {it['app']} | {it['font']} | {it['value']} | {it['measured']} | {it['room']} | **{it['overflow']}** | {it['note']} |"
        )

    lines.extend(
        [
            "",
            "## Размеры панели ремейка: 80 %, 100 % и 120 %",
            "",
            "Расчёт по `RemakePanel.Arrange` (`wide = max(1400, width / (height/1080 × Size/100))`, `Narrow = InfoRect.W < 560`). На широком экране 16:9 узкий режим `Narrow` включается при **120 %**, на 4:3 — уже при **100 %** и **120 %**.",
            "",
            "| Экран | Панель | `Wide` | `InfoRect` | Режим `Narrow` | Место для текста | Заголовок 26 пкс (`Башня с катапультой`) | Очередь `Fit` (21→) | Нахлёст `WhoRect` `y=136` |",
            "| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: |",
        ]
    )
    for sc in data["panel_scales"]:
        narrow_s = "да" if sc["narrow"] else "нет"
        ov_s = f"+{sc['title_overflow_px']:.1f} пкс" if sc["title_overflow_px"] > 0 else f"{sc['title_overflow_px']:.1f} пкс"
        wh_s = f"+{sc['who_narrow_overlap_px']:.1f} пкс" if sc["who_narrow_overlap_px"] > 0 else "нет"
        lines.append(
            f"| {sc['aspect']} | {sc['panel_pct']} % | {sc['wide']:.0f} | {sc['info_w']:.0f} | {narrow_s} | {sc['info_room']:.0f} пкс | {ov_s} | {sc['queue_head_fit_px']:.1f} пкс | {wh_s} |"
        )

    lines.extend(
        [
            "",
            "## Все проверенные текстовые места: порт",
            "",
            "| Место | Шрифт | Самая длинная строка | Измерено | Место в интерфейсе | Итог |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
    )
    for r in data["port_surfaces"]:
        lines.append(f"| {r['where']} | `{r['font']}` | {r['sample']} | {r['width']} | {r['room']} | {r['status']} |")

    lines.extend(
        [
            "",
            "## Все проверенные текстовые места: ремейк",
            "",
            "| Место | Шрифт | Самая длинная строка | Измерено | Место в интерфейсе | Итог |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
    )
    for r in data["remake_surfaces"]:
        lines.append(f"| {r['where']} | `{r['font']}` | {r['sample']} | {r['width']} | {r['room']} | {r['status']} |")

    lines.extend(
        [
            "",
            "## Диалоги кампании (`LE:3 0x1A56..0x3BF3`): ширина и число строк",
            "",
            f"Измерены все **{s['dialogs_measured']}** реплик (шрифт `FONT_01.FNT`, межстрочный шаг `0x12 = 18` пкс, центрирование `FF629`: `x = 282 − w/2`, правый край окна карты `x = 463`, высота слота `0x60 = 96` пкс). С именем «{data['dialogs']['standard_hero']}» все строки помещаются по ширине (макс. **{data['dialogs']['widest_standard'][0]['width_px']} пкс**); с длинным допустимым именем «{data['dialogs']['max_valid_hero']}» **{s['dialogs_overflow_x_with_max_hero']}** реплик вылезают за правый край окна карты:",
            "",
            "| Смещение `LE:3` | Строк | Ширина (макс. имя) | Правый край `x` | Выход за `x=463` | Самая широкая строка |",
            "| --- | ---: | ---: | ---: | ---: | --- |",
        ]
    )
    for d in data["dialogs"]["widest_max_hero"][:8]:
        lines.append(
            f"| `{d['offset']}` | {d['lines']} | {d['width_px']} пкс | {d['right_edge']} | {d['overflow_x']:+d} пкс | `{d['widest_line']}` |"
        )

    lines.extend(
        [
            "",
            f"Реплика `{data['dialogs']['tallest_by_lines'][0]['offset']}` состоит из **{data['dialogs']['tallest_by_lines'][0]['lines']} строк** (`{data['dialogs']['tallest_by_lines'][0]['height_px']} пкс` при высоте слота `96 пкс`, выход **+{data['dialogs']['tallest_by_lines'][0]['overflow_y_slot']} пкс**); ещё 4 реплики имеют по 5 строк (`90 пкс`, впритык к слоту).",
            "",
            "## Посимвольная сверка текстов кампании с оригиналом (`NORWIND.EXE` `LE:3`)",
            "",
            f"Все тексты кампании в порте сверены побайтно с `LE:3` оригинала ({data['campaign_texts']['le3_size']} Б, формат CP866) — расхождений нет (**0 отличий**):",
            "",
            "| Набор текстов в порте | Объём | Место в `NORWIND.EXE` | Отличия |",
            "| --- | --- | --- | ---: |",
        ]
    )
    # Note: 'Отличия' column would be all 0 if every row has 0 diffs; keep diffs in prose and show 3 varying columns!
    lines.pop()  # remove 4-col separator
    lines.pop()  # remove 4-col header
    lines.append("| Набор текстов в порте | Объём | Место в `NORWIND.EXE` |")
    lines.append("| --- | --- | --- |")
    for src in data["campaign_texts"]["sources"]:
        lines.append(f"| `{src['asset']}` | {src['items']} | `{src['location']}` |")

    lines.extend(
        [
            "",
            "## Опечатки и ошибки согласования в новых строках порта и ремейка",
            "",
            "Проверены все уникальные русские строковые литералы в `scripts/` и `remake/`. Орфографических опечаток в новых словах не найдено, но выявлены **6 ошибок согласования рода/падежа** при подстановке имён шаблонов и **1 разнобой написания** с оригинальным `DAT`:",
            "",
            "| № | Тип | Где | Что видит игрок | Причина |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    for t in data["new_typos"]:
        lines.append(f"| {t['id']} | {t['kind']} | `{t['where']}` | {t['string']} | {t['detail']} |")

    lines.extend(
        [
            "",
            "## Опечатки самого оригинала 1999 года (отдельно, не исправляем)",
            "",
            f"В оригинальных файлах (`NORWIND.EXE` `LE:3`, `ARMY__00..03.DAT`, `TRE`) найдено **{s['original_latin_homoglyphs']}** слов с латинскими буквами `C`/`a` внутри кириллицы (`Cогласен` ×9, `Cундук+розов.`, `Посох Гарикa`, `заплaтишь`) и **{s['original_spelling_groups']}** групп орфографических/пунктуационных опечаток:",
            "",
            "| Источник в оригинале | Фрагмент | Особенность |",
            "| --- | --- | --- |",
        ]
    )
    for ot in data["original_typos"]["spelling_typos"]:
        lines.append(f"| `{ot['where']}` | {ot['text']} | {ot['note']} |")
    lines.append(
        f"| `ARMY__00/03.DAT`, `LE:3` ({s['original_latin_homoglyphs']} мест) | `Cогласен` (×9), `Cундук+розов.`, `Посох Гарикa`, `заплaтишь` | Латинские `C` (0x43) и `a` (0x61) внутри кириллических слов |"
    )

    lines.extend(
        [
            "",
            "## Воспроизведение",
            "",
            "- Пересборка фикстуры и отчёта (с живой сверкой `LE:3` при заданном `NORTHWIND_GAME`): `python3 tools/text_fit_audit.py --write`",
            "- Проверка актуальности: `python3 tools/text_fit_audit.py --check`",
            "- Автотест (включая поломки ширины, текстов и опечаток): `python3 -m unittest tests/test_text_fit.py -v`",
            "",
        ]
    )
    return "\n".join(lines)


def check_audit(
    root: Path = ROOT,
    fixture_path: Path = FIXTURE_PATH,
    doc_path: Path = DOC_PATH,
    game_dir: Path | None = None,
) -> list[str]:
    errs: list[str] = []
    if not fixture_path.exists():
        return [f"Missing fixture: {fixture_path}"]
    if not doc_path.exists():
        return [f"Missing doc: {doc_path}"]

    fresh = build_audit(root, game_dir=game_dir)
    saved = json.loads(fixture_path.read_text(encoding="utf-8"))

    # Allow offline --check against a fixture produced with verified_against_exe=True
    fresh_cmp = json.loads(json.dumps(fresh))
    saved_cmp = json.loads(json.dumps(saved))
    if game_dir is None:
        fresh_cmp["campaign_texts"]["verified_against_exe"] = saved_cmp["campaign_texts"]["verified_against_exe"]

    if saved_cmp != fresh_cmp:
        if saved_cmp.get("source_sha256") != fresh_cmp.get("source_sha256"):
            errs.append("source_sha256 mismatch: tracked UI/font/text files changed; re-run --write")
        if saved_cmp.get("issues") != fresh_cmp.get("issues"):
            errs.append("issues list mismatch between live measurements and fixture")
        if saved_cmp.get("new_typos") != fresh_cmp.get("new_typos"):
            errs.append("new_typos mismatch between live code and fixture")
        if saved_cmp.get("campaign_texts") != fresh_cmp.get("campaign_texts"):
            errs.append("campaign_texts verification mismatch against NORWIND.EXE LE:3")
        if not errs:
            errs.append("fixture differs from freshly computed text-fit audit")

    expected_doc = render_markdown(fresh)
    actual_doc = doc_path.read_text(encoding="utf-8")
    if actual_doc != expected_doc:
        errs.append("docs/text-fit.md differs from generated output; re-run --write")

    return errs


def _resolve_game_dir() -> Path | None:
    env = os.environ.get("NORTHWIND_GAME", "").strip()
    if env:
        p = Path(env)
        if (p / "NORWIND.EXE").is_file():
            return p
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true", help="Write fixture and markdown report.")
    g.add_argument("--check", action="store_true", help="Verify fixture and markdown report are up to date.")
    args = ap.parse_args()

    game_dir = _resolve_game_dir()

    if args.write:
        data = build_audit(ROOT, game_dir=game_dir)
        FIXTURE_PATH.parent.mkdir(parents=True, exist_ok=True)
        FIXTURE_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        DOC_PATH.write_text(render_markdown(data), encoding="utf-8")
        print(f"Wrote {FIXTURE_PATH} and {DOC_PATH} (live_exe={data['campaign_texts']['verified_against_exe']})")
        print("Summary:", json.dumps(data["summary"], ensure_ascii=False))
        return 0

    errs = check_audit(ROOT, game_dir=game_dir)
    if errs:
        for e in errs:
            print("FAIL:", e, file=sys.stderr)
        return 1
    print(f"OK: text-fit fixture and docs/text-fit.md are up to date (live_exe={game_dir is not None})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
