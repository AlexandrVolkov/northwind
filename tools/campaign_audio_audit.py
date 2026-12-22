#!/usr/bin/env python3
"""G65: audit campaign music, ambient, and SFX by window and by map (1-10, 21, 22)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT_DOC = ROOT / "docs" / "campaign-audio-by-map.md"
SOUND_DIR = ROOT / "assets" / "imported" / "sound"

MAP_DATA: list[tuple[int, Path, Path]] = [
    (1, ROOT / "assets" / "imported" / "map.json", ROOT / "assets" / "imported" / "scenario.json"),
    *[
        (n, ROOT / "assets" / "imported" / "maps" / f"{n:02d}" / "map.json", ROOT / "assets" / "imported" / "maps" / f"{n:02d}" / "scenario.json")
        for n in (2, 3, 4, 5, 6, 7, 8, 9, 10, 21, 22)
    ],
]

# Ambient sound order in SkirmishAmbient.cs and LE:1 148ED..14956
AMBIENT_SOUNDS = [3, 1, 0, 4, 5, 2]


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _read_text(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _parse_menu_music_tracks() -> dict[str, int]:
    src = _read_text("scripts/OriginalMenuMusic.cs")
    return {m.group(1): int(m.group(2)) for m in re.finditer(r"OriginalMenus\.Screen\.(\w+)\s*=>\s*(\d+)", src)}


def _ambient_switches_hardcoded() -> bool:
    src = _read_text("scripts/SkirmishAmbient.cs")
    return ".Update(camera.X, camera.Y, true, true)" in src


def _mixer_connected() -> bool:
    return "OriginalStereoMixer" in _read_text("scripts/SkirmishAmbient.cs") or "OriginalStereoMixer" in _read_text("scripts/OriginalMenuMusic.cs")


def _sound_bank_wav_counts() -> dict[str, int]:
    counts: dict[str, int] = {}
    if not SOUND_DIR.exists():
        return counts
    for sub in sorted(SOUND_DIR.iterdir()):
        if sub.is_dir():
            counts[sub.name.upper() + ".FX"] = len(list(sub.glob("*.wav")))
    return counts


def _map_audio_rows(bank_counts: dict[str, int]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for map_num, map_path, scen_path in MAP_DATA:
        scen = _load_json(scen_path)
        mdata = _load_json(map_path)
        armies = sorted(
            {
                o.get("template_file", "").replace(".DAT", ".FX")
                for s in scen.get("slots", [])
                for o in s.get("objects", [])
                if o.get("template_file")
            }
        )
        terrain_classes: dict[int, int] = {}
        props = bytes.fromhex(mdata["segment_properties_hex"])
        for cell in mdata["cells"]:
            cls = props[(int(cell) & 0xFFFF) * 8] & 7
            terrain_classes[cls] = terrain_classes.get(cls, 0) + 1
        wavs = sum(bank_counts.get(a, 0) for a in armies) + bank_counts.get("MAP_1.FX", 0)
        missing_banks = [a for a in armies if bank_counts.get(a, 0) == 0]
        rows.append(
            {
                "map": map_num,
                "armies": armies,
                "missing_banks": missing_banks,
                "terrain_classes": dict(sorted(terrain_classes.items())),
                "wavs": wavs,
                "has_exit": any(
                    o.get("template_file") == "ARMY__00.DAT" and int(o.get("template_index", -1)) == 24
                    for s in scen.get("slots", [])
                    for o in s.get("objects", [])
                ),
            }
        )
    return rows


def _window_audio_rows(tracks: dict[str, int], scenes: dict[str, Any]) -> list[dict[str, str]]:
    videos = {v["source"]: v for v in scenes.get("videos", [])}
    intro_tracks = len(videos.get("INTRO.SMK", {}).get("audio_tracks", []))
    from_tracks = len(videos.get("FROM.SMK", {}).get("audio_tracks", []))
    return [
        {
            "event": "Вступительный фильм (`INTRO.SMK`)",
            "orig": f"дорожек аудио: {intro_tracks} (22050 Гц, стерео, 8 бит; `15713`, `1576A`)",
            "port": "видео не подключено в `OriginalMenus.cs`",
            "diff": "**расхождение** (нет видео/дорожки)",
        },
        {
            "event": "Прокрутка истории (`SCREENS 7`)",
            "orig": "`MENU.FX 0`, цикл (`18780 → 19D06 → 1CBF7`)",
            "port": f"`OriginalMenuMusic.Screen.History` → `{tracks.get('History')}`",
            "diff": "совпадает" if tracks.get("History") == 0 else "**расхождение**",
        },
        {
            "event": "Главное меню (`SCREENS 4`)",
            "orig": "`MENU.FX 5`, цикл (`1879C → 1CBF7`)",
            "port": f"`OriginalMenuMusic.Screen.Main` → `{tracks.get('Main')}`",
            "diff": "совпадает" if tracks.get("Main") == 5 else "**расхождение**",
        },
        {
            "event": "Кнопки «Игра», «От авторов»",
            "orig": "`MENU.FX 1`, один раз (`19284`, `193F4 → 1CC32`)",
            "port": "`OriginalMenus.Click()` (`OriginalMenuMusic.Click = 1`)",
            "diff": "совпадает",
        },
        {
            "event": "Песочные часы, выход",
            "orig": "нет запроса к микшеру (`19231`, `19430 → 1CC1B`)",
            "port": "нет запроса",
            "diff": "совпадает",
        },
        {
            "event": "Сохранения / выбор героя (`SCREENS 5`)",
            "orig": "новый трек не запускается (`19258 → 1B588`)",
            "port": "`Track(Slots)` → `null` (идёт прошлый трек)",
            "diff": "совпадает",
        },
        {
            "event": "Карта похода (`SCREENS 6`)",
            "orig": "новый трек не запускается (`18882 → 19877`)",
            "port": "`Track(Campaign)` → `null` (идёт прошлый трек)",
            "diff": "совпадает",
        },
        {
            "event": "«Ваш ход» (`SCREENS 8`)",
            "orig": "`MENU.FX 5` продолжается (`187A1 → 1CBF7`)",
            "port": f"`OriginalMenuMusic.Screen.Loading` → `{tracks.get('Loading')}`",
            "diff": "совпадает" if tracks.get("Loading") == 5 else "**расхождение**",
        },
        {
            "event": "Экран поражения (`[1EC6]=2`)",
            "orig": "`MENU.FX 3`, цикл (`19C6E → 19CBD → 1CBF7`)",
            "port": f"`OriginalMenuMusic.Screen.Defeat` → `{tracks.get('Defeat')}`",
            "diff": "совпадает (в `campaign-audio.md` L53 устаревшая пометка!)" if tracks.get("Defeat") == 3 else "**расхождение**",
        },
        {
            "event": "Экран победы (`[1EC6]=3`, `SCREENS 13`)",
            "orig": "`MENU.FX 4`, цикл (`1CE9A → 1CF45 → 1CBF7`)",
            "port": f"`OriginalMenuMusic.Screen.Victory` → `{tracks.get('Victory')}`",
            "diff": "совпадает (в `campaign-audio.md` L53 устаревшая пометка!)" if tracks.get("Victory") == 4 else "**расхождение**",
        },
        {
            "event": "Экран авторов, вкладки, `FROM.SMK`",
            "orig": "`MENU.FX 1` разово (`1C7F8..1CA44`); у `FROM.SMK` аудиодорожек: " + str(from_tracks),
            "port": "кнопки авторов частично, видео нет",
            "diff": "частично",
        },
        {
            "event": "Переход между картами / выход (`14201`)",
            "orig": "остановка каналов `14201` (`327D`, `3296`, `32C0`, `32E5`, `18C68`)",
            "port": "`StopAmbient()` только в `_ExitTree()`; микшер `14201` не вызывается при переходе",
            "diff": "**расхождение**",
        },
        {
            "event": "Событие гибели предводителя (`EDD5(0Eh)`)",
            "orig": "всплывающее сообщение и общий звук WORK.FX 1 (`44C0`, `F629` → `A4A9`)",
            "port": "`Skirmish.CheckLeader`, `SkirmishMain.PlayMessageSounds` (22.12)",
            "diff": "совпадает",
        },
        {
            "event": "Переключатели `[9091]` / `[9092]` и микшер",
            "orig": "`1495C` с флагами звука/фона и `OriginalStereoMixer` (`140DB/144DA`)",
            "port": "в `SkirmishAmbient.cs` жёстко `true, true`, игроки Godot `AmbientLeft`/`AmbientRight`",
            "diff": "**расхождение** (адаптер)",
        },
    ]


def render_report() -> str:
    scenes = _load_json(ROOT / "data" / "original_audio_scenes.json")
    tracks = _parse_menu_music_tracks()
    bank_counts = _sound_bank_wav_counts()
    win_rows = _window_audio_rows(tracks, scenes)
    map_rows = _map_audio_rows(bank_counts)
    hardcoded_switches = _ambient_switches_hardcoded()
    mixer_on = _mixer_connected()
    amb_sounds = [int(c["sound"]) for c in scenes.get("ambient_channels", [])]

    lines = [
        "# Музыка и звук кампании по картам и окнам (G65)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/campaign_audio_audit.py --write`.",
        "",
        "Источники: `data/original_audio_scenes.json`, [campaign-audio.md](campaign-audio.md),",
        "`scripts/OriginalMenuMusic.cs`, `scripts/SkirmishAmbient.cs`, `assets/imported/sound/` и все 12 пар `map.json`/`scenario.json`.",
        "",
        "## Итог",
        "",
        f"- Каналы окружения миссии (`MAP_1.FX`, режим 3): `{amb_sounds}` (в `SkirmishAmbient.cs`: `{AMBIENT_SOUNDS}`).",
        f"- Банки WAV в `assets/imported/sound/`: " + ", ".join(f"`{k}` ({v})" for k, v in sorted(bank_counts.items())) + ".",
        f"- Переключатели `[9091]/[9092]` в `SkirmishAmbient.cs`: **{'жёстко включены (true, true)' if hardcoded_switches else 'читают настройки'}**.",
        f"- `OriginalStereoMixer` на пути вывода Godot: **{'подключён' if mixer_on else 'не подключён (адаптер шин AmbientLeft/AmbientRight)'}**.",
        f"- Банков на всех 12 картах без импортированных WAV: **{sum(len(r['missing_banks']) for r in map_rows)}**.",
        "",
        "## Окна похода и переходы: оригинал против порта",
        "",
        "| Событие / окно | Оригинал | Порт | Расхождение |",
        "| --- | --- | --- | --- |",
    ]
    for w in win_rows:
        lines.append(f"| {w['event']} | {w['orig']} | {w['port']} | {w['diff']} |")

    lines.extend(
        [
            "",
            "## Карты кампании (1–10, 21, 22): банки звуков и окружение",
            "",
            "> В оригинале все миссии используют единый фоновый банк `MAP_1.FX` (6 зацикленных каналов, веса считает `14838`/`1495C` от классов местности) и звуковые банки тех армий, чьи объекты присутствуют на карте.",
            "",
            "| Карта | Активные банки армий | Нет WAV | Классы местности (`desc & 7`: кол-во клеток) | Доступно WAV (с `MAP_1.FX`) | Особенности событий |",
            "| ---: | --- | --- | --- | ---: | --- |",
        ]
    )
    for r in map_rows:
        armies_s = ", ".join(f"`{a}`" for a in r["armies"])
        miss_s = ", ".join(f"`{a}`" for a in r["missing_banks"]) if r["missing_banks"] else "—"
        cls_s = ", ".join(f"{k}:{v}" for k, v in r["terrain_classes"].items())
        note = "есть `ARMY__00 24` («Выход»), нет `MAP_1.FX` отдельных пещерных треков в EXE" if r["has_exit"] else "общий `MAP_1.FX` + `SkirmishAmbient`"
        if r["map"] in (21, 22):
            note = "демо-карта (`DEMO.EPI`/`DEMO2.EPI`)"
        lines.append(
            f"| {r['map']:02d} | {armies_s} | {miss_s} | `{cls_s}` | {r['wavs']} | {note} |"
        )

    lines.extend(
        [
            "",
            "## Что сделать Claude",
            "",
            "1. **Обновить устаревшую строку в `docs/campaign-audio.md`** (строка 53): `OriginalMenuMusic.Track` уже подключает `Defeat → 3` и `Victory → 4`, но абзац 12.12 по-прежнему пишет «концовки состояния 2/3 не подключены». Проверить: тест `menus`.",
            "2. **Остановка музыки `14201` при переходе между картами** — `scripts/SkirmishMain.cs` (`Travel`): вызывать сброс/перезапуск каналов `StopAmbient()` и меню-музыки перед затуханием, как `14201` на `327D/3296/32C0/32E5`. Проверить: `BorderCrossingSceneChecks`.",
            "3. **Переключатели `[9091]` / `[9092]`** — `scripts/SkirmishAmbient.cs` (`UpdateAmbient`): заменить жёсткие `true, true` на флаги настроек звука/фона игрока. Проверить: тест выключения звука окружения.",
            "4. **Сигнал гибели предводителя `EDD5(0Eh)`** — сделано 22.12 ([diplomacy-ui.md](diplomacy-ui.md)).",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit campaign music and sound by map (G65).")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true", help="Write docs/campaign-audio-by-map.md")
    group.add_argument("--check", action="store_true", help="Verify docs/campaign-audio-by-map.md is fresh")
    args = parser.parse_args(argv)

    rendered = render_report()
    if args.write:
        OUT_DOC.write_text(rendered, encoding="utf-8")
        print(f"wrote {OUT_DOC.relative_to(ROOT)} ({len(rendered)} chars)")
        return 0

    if not OUT_DOC.exists():
        print(f"missing {OUT_DOC.relative_to(ROOT)}", file=sys.stderr)
        return 1
    if OUT_DOC.read_text(encoding="utf-8") != rendered:
        print(f"{OUT_DOC.relative_to(ROOT)} is stale; run python3 tools/campaign_audio_audit.py --write", file=sys.stderr)
        return 1
    print(f"{OUT_DOC.relative_to(ROOT)} is up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
