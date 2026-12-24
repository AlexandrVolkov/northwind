#!/usr/bin/env python3
"""G83: audit MESSAGES.TXT entries against LE:1 call 0x15501 sites and the C# port."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT_DOC = ROOT / "docs" / "first-map-messages.md"
MESSAGES_JSON = ROOT / "data" / "original_messages.json"
SKIRMISH_MAIN = ROOT / "scripts" / "SkirmishMain.cs"
SKIRMISH_MESSAGES = ROOT / "scripts" / "SkirmishMessages.cs"
ORIGINAL_TEXTS = ROOT / "scripts" / "OriginalTexts.cs"

# Verified LE:1 call sites of 0x15501 (and error-exit code loaders) for MESSAGES.TXT codes
# during startup, map entry, map crossing, save/load, and the first 20 minutes of maps 1, 7, 9.
MAP_FLOW_SITES: list[dict[str, str]] = [
    {
        "code": "16",
        "phase": "Загрузка карты (старт / переход)",
        "le1": "2DA5 (`mov al, 0x16` ← `2DA3`, после `36A2`)",
        "port": "`OriginalMessageCatalog.Load()` (`scripts/OriginalTexts.cs`), в `SkirmishMain.LoadingMessage` не передаётся",
        "check": "`--check` + `data/original_messages.json`",
        "wired": "нет",
    },
    {
        "code": "30",
        "phase": "Загрузка карты (старт / переход)",
        "le1": "2DB3 (`mov al, 0x30` ← `2DB1`, после `2DF8`)",
        "port": "нет вызова `LoadingMessage(0x30)` в `SkirmishMain`",
        "check": "`--check` + `data/original_messages.json`",
        "wired": "нет",
    },
    {
        "code": "31",
        "phase": "Загрузка спрайтов и звуков",
        "le1": "2DC8 (`mov al, 0x31` ← `2DC6`, после `14771`)",
        "port": "нет вызова `LoadingMessage(0x31)` в `SkirmishMain`",
        "check": "`--check` + `data/original_messages.json`",
        "wired": "нет",
    },
    {
        "code": "32",
        "phase": "Подготовка теневой/скрытой карты",
        "le1": "2DD6 (`mov al, 0x32` ← `2DD4`, после `3B23`)",
        "port": "нет вызова `LoadingMessage(0x32)` в `SkirmishMain`",
        "check": "`--check` + `data/original_messages.json`",
        "wired": "нет",
    },
    {
        "code": "33",
        "phase": "Выделение памяти под ИИ",
        "le1": "2DE4 (`mov al, 0x33` ← `2DE2`, после `420D`)",
        "port": "нет вызова `LoadingMessage(0x33)` в `SkirmishMain`",
        "check": "`--check` + `data/original_messages.json`",
        "wired": "нет",
    },
    {
        "code": "35",
        "phase": "Загрузка эпизода (`GAME.EPI`)",
        "le1": "30A4 (`30A2`), 311D (`311B`)",
        "port": "нет вызова `LoadingMessage(0x35)` в `SkirmishMain`",
        "check": "`--check` + `data/original_messages.json`",
        "wired": "нет",
    },
    {
        "code": "4B",
        "phase": "Переход на новую карту (уход / прибытие)",
        "le1": "3278 (`mov al, 0x4b` ← `3276`, после `3C61`)",
        "port": "`SkirmishMain.CrossingMessages` → `FadeOut(Arrive, CrossingMessages)` → `LoadingMessage(0x4b)` (`scripts/SkirmishMain.cs`)",
        "check": "`CampaignEpisode` / `FadeOut` / G75 (`docs/campaign-transition.md`)",
        "wired": "да",
    },
    {
        "code": "4D",
        "phase": "Догоняющие шаги при возврате на карту",
        "le1": "336A (`mov al, 0x4d` ← `3368`, если `[3E83] > 0`)",
        "port": "`SkirmishMain.CrossingMessages = simulated ? [0x4b, 0x4d] : [0x4b]` → `LoadingMessage(0x4d)` (`scripts/SkirmishMain.cs`)",
        "check": "`CampaignEpisode` / `FadeOut` / G75 (`docs/campaign-transition.md`)",
        "wired": "да",
    },
    {
        "code": "4C",
        "phase": "Восстановление сценария из сохранения",
        "le1": "FC88 (`mov al, 0x4c` ← `FC86`, после `F8E1`)",
        "port": "`OriginalBlockSave.cs` (`Call(0x15501)` с `AL=0x4C`); в `SkirmishMain.LoadingMessage` не вызывается",
        "check": "`OriginalBlockSave` (C# перевод); UI: нет",
        "wired": "только в X86-блоке",
    },
    {
        "code": "47",
        "phase": "Загрузка сохранённой игры",
        "le1": "FF61 (`mov al, 0x47` ← `FF5F`, после `F8E1`)",
        "port": "`OriginalBlockSave.cs` (`Call(0x15501)` с `AL=0x47`); в `SkirmishMain.LoadingMessage` не вызывается",
        "check": "`OriginalBlockSave` (C# перевод); UI: нет",
        "wired": "только в X86-блоке",
    },
]

# Verified non-map-gameplay / startup / error call sites in LE:1
OTHER_KNOWN_LE1: dict[str, str] = {
    "14": "2D14 ← `153E5` (конфиг загружен)",
    "06": "2D14 ← `153E5` (конфиг не найден, создан новый)",
    "07": "2D14 ← `153E5` (конфиг испорчен, создан новый)",
    "15": "2D65 (`mov al, 0x15` ← `2D63`, палитра)",
    "4F": "2D85 ← `2D35` (нехватка памяти < 20 МБ)",
    "48": "FC7B / FF54 (файл сохранения не найден)",
    "60": "12E71 (`mov eax, 0x60` ← `12E6C`, детект звука)",
    "68": "12FA1 (`mov al, 0x68` ← `12F9F`, эффекты включены)",
    "69": "12EFA (`mov al, 0x69` ← `12EF8`, эффекты отключены)",
    "80": "131D9 (`mov eax, 0x80` ← `131D4`, SB16)",
    "81": "13227 (`mov eax, 0x81` ← `13222`, SB Pro)",
    "82": "13272 (`mov eax, 0x82` ← `1326D`, SB)",
    "83": "12E7B (`mov eax, 0x83` ← `12E76`, настройки в конфиге)",
    "85": "12E95 (`mov eax, 0x85` ← `12E90`, переменные окружения)",
    "88": "12EAB (`mov eax, 0x88` ← `12EA6`, поиск вручную)",
    "8A": "12F8E (`mov eax, 0x8a` ← `12F89`, конфигурирование драйвера)",
    "FE": "330A (`mov al, 0xfe` ← `3308`, программа прервана)",
    "FF": "2D8C (`2D8A`), 1891C (`1891A`) (загрузка прервана)",
}

# Codes passed to 15501 in LE:1 that are absent from MESSAGES.TXT
MISSING_CODES: list[tuple[str, str]] = [
    ("0E", "2D4A (`mov al, 0x0e` ← `2D48`, после `37CC`): в `MESSAGES.TXT` нет секции `[0E]`, `155FF` возвращает `CF=1` и `15501` молча пропускает вывод."),
    ("6B", "14798 (`mov eax, 0x6b` ← `14793`, если `[9092] != 0`): в `MESSAGES.TXT` нет `[6B]`, вывод пропускается."),
]


def _load_messages() -> dict[str, Any]:
    return json.loads(MESSAGES_JSON.read_text(encoding="utf-8"))


def _cs_has(path: Path, needle: str) -> bool:
    return path.exists() and needle in path.read_text(encoding="utf-8")


def _clean_text(text: str) -> str:
    return text.strip().replace("|", "\\|")


def render_report() -> str:
    data = _load_messages()
    messages: list[dict[str, Any]] = data["messages"]
    by_code = {str(m["code_hex"]).upper(): m for m in messages}

    has_crossing = _cs_has(SKIRMISH_MAIN, "CrossingMessages = simulated ? [0x4b, 0x4d] : [0x4b]")
    has_loading_msg = _cs_has(SKIRMISH_MAIN, "LoadingMessage(byte code)")
    has_diplomacy_0e = _cs_has(SKIRMISH_MESSAGES, "_diplomacyRules.Send(Diplomacy, 0x0e")
    has_catalog = _cs_has(ORIGINAL_TEXTS, "class OriginalMessageCatalog")

    wired_codes = {"4B", "4D"}
    x86_only_codes = {"4C", "47"}
    unwired_msgs = [m for m in messages if str(m["code_hex"]).upper() not in wired_codes]

    lines = [
        "# Сообщения `MESSAGES.TXT` и подсказки на картах 1, 7 и 9 (G83)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/first_map_messages_audit.py --write`.",
        "Источник сообщений: `data/original_messages.json` (разобранный `MESSAGES.TXT`, CP866,",
        f"**{len(messages)}** записей в **{len(data['sections'])}** секциях).",
        "",
        "## Главный вывод",
        "",
        "- **Обучающих или сюжетных подсказок в `MESSAGES.TXT` нет.** Все 82 строки относятся к пяти техническим секциям:",
        "  " + ", ".join(f"`[{s['name']}]`" for s in data["sections"]) + ".",
        "- Функция оригинала `LE:1 15501` проверяет флаг `[908D] != 0`, форматирует ключ `[XX]` через `155FF`, ищет его в буфере `[9116]` через `15194`, рисует строку в нижней полосе экрана `(0, 0x1D0)` (`LE:1 6C66`) и обновляет экран (`3DF2`).",
        "- В **первые 20 минут на картах 1, 7 и 9** игрок не получает из `MESSAGES.TXT` ни одного игрового сообщения — только строки загрузки/перехода (`[16], [30]..[33], [35], [4B], [4D]`) и, при загрузке сохранения, `[4C], [47]`.",
        "- Настоящие сюжетные тексты и подсказки на картах 1 (Олег), 7 (Игорь) и 9 (Эйрик) приходят **не из `MESSAGES.TXT`**, а из:",
        f"  - дипломатических сообщений (`scripts/SkirmishMessages.cs`, `SendMessage` / `0x0e`: {'найдено' if has_diplomacy_0e else 'не найдено'});",
        "  - реплик магов (Руфин на карте 1, Ирвил на карте 7, Онис на карте 9 — `scripts/SkirmishRufin.cs`, `Say(...)`);",
        "  - текстов Рукописей 1/2/3 (`scripts/SkirmishInventory.cs`, `DrawManuscript`).",
        "  - Полная таблица сюжетных строк (`data/strings.json`) собрана в [campaign-texts.md](campaign-texts.md) (G64).",
        "",
        "## Состояние каталога в порте",
        "",
        f"- `OriginalMessageCatalog` (`scripts/OriginalTexts.cs`): {'есть' if has_catalog else 'нет'}.",
        f"- `LoadingMessage(byte code)` (`scripts/SkirmishMain.cs`): {'есть' if has_loading_msg else 'нет'}.",
        f"- `CrossingMessages = simulated ? [0x4b, 0x4d] : [0x4b]` (`scripts/SkirmishMain.cs`): {'есть' if has_crossing else 'нет'}.",
        "",
        "## Сообщения, достижимые при старте / входе / переходе / сохранении на картах 1, 7, 9",
        "",
        "| Код | Секция | Текст `MESSAGES.TXT` | Этап | Адрес `LE:1` | Место в порте | Проверка |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]

    for row in MAP_FLOW_SITES:
        m = by_code[row["code"]]
        lines.append(
            f"| `{row['code']}` | `{m['section']}` | {_clean_text(m['text'])} | {row['phase']} | {row['le1']} | {row['port']} | {row['check']} |"
        )

    lines.extend(
        [
            "",
            "## Коды, передаваемые в `LE:1 15501`, но отсутствующие в `MESSAGES.TXT`",
            "",
        ]
    )
    for code, desc in MISSING_CODES:
        lines.append(f"- **`{code}`** — {desc}")

    lines.extend(
        [
            "",
            "## Все сообщения `MESSAGES.TXT` без игрового места в `SkirmishMain.LoadingMessage`",
            "",
            f"Из **{len(messages)}** записей `MESSAGES.TXT` через `SkirmishMain.LoadingMessage` на экранах перехода выводятся только **2** (`[4B]`, `[4D]`). Остальные **{len(unwired_msgs)}** записей (включая `[47]` и `[4C]`, существующие только в дословных X86-блоках `OriginalBlockSave.cs`) ниже перечислены полностью:",
            "",
            "| Код | Секция | Текст `MESSAGES.TXT` | Адрес / роль в оригинале | Статус в порте |",
            "| --- | --- | --- | --- | --- |",
        ]
    )

    for m in unwired_msgs:
        code = str(m["code_hex"]).upper()
        le1_note = OTHER_KNOWN_LE1.get(code)
        if not le1_note:
            if code in {"16", "30", "31", "32", "33", "35", "47", "4C"}:
                le1_note = next(r["le1"] for r in MAP_FLOW_SITES if r["code"] == code)
            elif m["section"] == "MAIN_MENU":
                le1_note = "ошибка инициализации меню (нет в 35 прямых вызовах `15501` — передаётся по цепочке меню)"
            elif m["section"] == "ERRORS":
                le1_note = "путь ошибки загрузки/DPMI (`2DF7` / `2D85` / `F8E1`)"
            else:
                le1_note = "системная/диагностическая строка запуска DOS"
        status = "только в X86-блоке `OriginalBlockSave.cs`" if code in x86_only_codes else "нет вызова в UI порта"
        lines.append(
            f"| `{code}` | `{m['section']}` | {_clean_text(m['text'])} | {le1_note} | {status} |"
        )

    lines.extend(
        [
            "",
            "## Что сделать Claude",
            "",
            "1. Поддерживать вывод `[4B]`/`[4D]` в `SkirmishMain.FadeOut` (`CrossingMessages`); остальные 80 строк `MESSAGES.TXT` не требуют срочного переноса для геймплея, так как это технические сообщения DOS/загрузчика (решения по экранам загрузки `[16]`, `[30]..[33]`, `[35]` и сохранений `[47]`, `[4C]` — по желанию).",
            "2. Для проверки первых 20 минут карт 1, 7 и 9 опираться на сюжетные строки из [campaign-texts.md](campaign-texts.md) (`SkirmishMessages.cs`, `SkirmishRufin.cs`, `SkirmishInventory.cs`), а не на `MESSAGES.TXT`.",
            "3. Раздел «не доказано» в [campaign-guide.md](campaign-guide.md) обновлён (пункт о текстах `MESSAGES.TXT` закрыт ссылкой на этот отчёт).",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate/check G83 docs/first-map-messages.md.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    rendered = render_report()
    if args.write:
        OUT_DOC.write_text(rendered, encoding="utf-8")
        print(f"wrote {OUT_DOC.relative_to(ROOT)} ({len(rendered)} chars)")
        return 0
    if not OUT_DOC.exists() or OUT_DOC.read_text(encoding="utf-8") != rendered:
        print(f"{OUT_DOC.relative_to(ROOT)} is stale", file=sys.stderr)
        return 1
    print("G83 docs/first-map-messages.md is up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
