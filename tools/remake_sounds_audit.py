#!/usr/bin/env python3
"""G168 audit: remake events' current sounds and candidate picks from original *.FX banks.

Reads durations, variant counts, and levels live from ``assets/imported/sound/manifest.json``
(exported lossless from the 9 original ``*.FX`` banks; no audio binaries are added or modified),
verifies current C# sound calls in ``scripts/`` and ``remake/``, and writes/checks
``docs/remake-sounds.md``.
"""
from __future__ import annotations

import argparse
import dataclasses
import difflib
import json
import pathlib
import re
import sys


REPO = pathlib.Path(__file__).resolve().parent.parent
DOC_PATH = REPO / "docs" / "remake-sounds.md"
MANIFEST_PATH = REPO / "assets" / "imported" / "sound" / "manifest.json"
TEMPLATES_PATH = REPO / "assets" / "imported" / "templates.json"
AI_PATH = REPO / "data" / "original_ai.json"


@dataclasses.dataclass(frozen=True)
class SoundInfo:
    bank: str
    sound: int
    variants: int
    min_dur: float
    max_dur: float
    max_level: int
    pcm_hashes: tuple[str, ...]

    @property
    def dur_label(self) -> str:
        if self.variants == 1 or abs(self.max_dur - self.min_dur) < 0.005:
            return f"{self.min_dur:.2f} с"
        return f"{self.min_dur:.2f}–{self.max_dur:.2f} с ({self.variants} вар.)"


@dataclasses.dataclass(frozen=True)
class AuditResult:
    catalog: dict[tuple[str, int], SoundInfo]
    unused_slots: tuple[tuple[str, int, str], ...]
    symbols: dict[str, tuple[str, int]]
    referenced_candidates: tuple[tuple[str, int], ...]
    field_repair_uses_army_bank: bool


def _find_symbol(repo: pathlib.Path, rel_path: str, pattern: str) -> tuple[str, int]:
    lines = (repo / rel_path).read_text(encoding="utf-8").splitlines()
    rx = re.compile(pattern)
    for idx, line in enumerate(lines, 1):
        if rx.search(line):
            return (rel_path, idx)
    raise ValueError(f"Pattern {pattern!r} not found in {rel_path}")


def load_catalog(manifest_path: pathlib.Path) -> dict[tuple[str, int], SoundInfo]:
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    out: dict[tuple[str, int], SoundInfo] = {}
    for bank in data["banks"]:
        bname = bank["source"]
        for s in bank["sounds"]:
            durs = [v["duration_seconds"] for v in s["variants"]]
            lvls = [int(v["mean_level"] or 0) for v in s["variants"]]
            hashes = tuple(v["pcm_sha256"] for v in s["variants"])
            out[(bname, int(s["sound"]))] = SoundInfo(
                bank=bname,
                sound=int(s["sound"]),
                variants=len(s["variants"]),
                min_dur=min(durs),
                max_dur=max(durs),
                max_level=max(lvls),
                pcm_hashes=hashes,
            )
    return out


# All original slots confirmed unused in LE:1 / WRK / DAT[A3,A7] / F02E
_UNUSED_REASONS: tuple[tuple[str, int, str], ...] = (
    ("WORK.FX", 0, "Отсекается в `A4A9(0)` при открытии панелей (`595A`, `5AF0`, `12670`) — никогда не звучит"),
    ("WORK.FX", 3, "Нет вызовов в `LE:1` и `WRK`"),
    ("WORK.FX", 7, "Загружался в `4D50`/`50F4`/`53D3` (приказы юнитам), но перезаписывается на `4` до вызова `A4A9`"),
    ("WORK.FX", 8, "Загружался в `4E40`/`5679` (атака/подарок), но перезаписывается на `4` до вызова `A4A9`"),
    ("WORK.FX", 9, "Загружался в `52A6` (захват/заклинание), но перезаписывается на `4` до вызова `A4A9`"),
    ("WORK.FX", 10, "Нет вызовов в `LE:1`/`WRK`; PCM совпадает с `MENU.FX #02`"),
    ("MENU.FX", 2, "`1CC1B..1CC31` готовит параметры №2, но не вызывает плеер; PCM совпадает с `WORK.FX #10`"),
    ("ARMY__00.FX", 14, "Нет вызовов в `ARMY__00.WRK` и `LE:1`"),
    ("ARMY__00.FX", 20, "Нет вызовов в `ARMY__00.WRK`; PCM совпадает с `ARMY__03.FX #00` и `ARMY__04.FX #03`"),
    ("ARMY__00.FX", 21, "Нет вызовов в `ARMY__00.WRK`; PCM совпадает с `ARMY__05.FX #04` (медведь)"),
    ("ARMY__00.FX", 22, "Нет вызовов в `ARMY__00.WRK`; PCM совпадает с `ARMY__05.FX #03` (волк)"),
    ("ARMY__01.FX", 0, "`ARMY__01.WRK 920` зовёт `A444(0)`, но `A416` отсекает 0; PCM совпадает с `ARMY__02.FX #10`"),
    ("ARMY__02.FX", 0, "Нет в `DAT[A3/A7]`, а `A416` отсекает номер 0"),
    ("ARMY__02.FX", 7, "Нет в `DAT[A3/A7]` и `ARMY__02.WRK`; PCM совпадает с `ARMY__00.FX #18` (падение камня)"),
    ("ARMY__02.FX", 8, "Нет в `DAT[A3/A7]` и `ARMY__02.WRK`"),
    ("ARMY__03.FX", 1, "Нет в `DAT[A3/A7]` и `ARMY__03.WRK`; PCM совпадает с `ARMY__04.FX #01`"),
    ("ARMY__03.FX", 2, "Нет в `DAT[A3/A7]` и `ARMY__03.WRK`; PCM совпадает с `ARMY__04.FX #02`"),
    ("ARMY__04.FX", 0, "Банк `ARMY__04` (вулкан) не грузится `GAME.EPI`; PCM = `ARMY__03.FX #03`"),
    ("ARMY__04.FX", 1, "Банк `ARMY__04` не грузится `GAME.EPI`; PCM = `ARMY__03.FX #01`"),
    ("ARMY__04.FX", 2, "Банк `ARMY__04` не грузится `GAME.EPI`; PCM = `ARMY__03.FX #02`"),
    ("ARMY__04.FX", 3, "Банк `ARMY__04` не грузится `GAME.EPI`; PCM = `ARMY__03.FX #00`"),
    ("ARMY__05.FX", 0, "`ARMY__05.WRK 31` зовёт `A444(0)`, но `A416` отсекает 0; PCM = `ARMY__00.FX #23`"),
    ("ARMY__05.FX", 2, "Нет в `DAT[A3/A7]` и `ARMY__05.WRK`"),
)


# Every (bank, sound) proposed in the recommendations table; validated against manifest.json
_PROPOSED_REFS: tuple[tuple[str, int], ...] = (
    ("WORK.FX", 0),
    ("WORK.FX", 1),
    ("WORK.FX", 2),
    ("WORK.FX", 3),
    ("WORK.FX", 5),
    ("WORK.FX", 6),
    ("WORK.FX", 7),
    ("WORK.FX", 8),
    ("WORK.FX", 9),
    ("WORK.FX", 10),
    ("WORK.FX", 15),
    ("WORK.FX", 19),
    ("ARMY__00.FX", 0),
    ("ARMY__00.FX", 1),
    ("ARMY__00.FX", 2),
    ("ARMY__00.FX", 4),
    ("ARMY__00.FX", 5),
    ("ARMY__00.FX", 6),
    ("ARMY__00.FX", 7),
    ("ARMY__00.FX", 8),
    ("ARMY__00.FX", 9),
    ("ARMY__00.FX", 12),
    ("ARMY__00.FX", 13),
    ("ARMY__00.FX", 14),
    ("ARMY__00.FX", 16),
    ("ARMY__00.FX", 18),
    ("ARMY__02.FX", 0),
    ("ARMY__02.FX", 4),
    ("ARMY__02.FX", 5),
    ("ARMY__02.FX", 8),
    ("ARMY__02.FX", 12),
    ("ARMY__03.FX", 0),
    ("ARMY__03.FX", 1),
    ("ARMY__03.FX", 2),
    ("ARMY__03.FX", 6),
    ("ARMY__03.FX", 10),
)


def run_audit(repo: pathlib.Path = REPO) -> AuditResult:
    catalog = load_catalog(repo / "assets" / "imported" / "sound" / "manifest.json")
    for bank, sid in _PROPOSED_REFS:
        if (bank, sid) not in catalog:
            raise ValueError(f"Proposed sound {bank} #{sid} missing from manifest.json")
    for bank, sid, _ in _UNUSED_REASONS:
        if (bank, sid) not in catalog:
            raise ValueError(f"Unused sound {bank} #{sid} missing from manifest.json")

    symbols = {
        "ForgePress": _find_symbol(repo, "remake/RemakeCommands.cs", r"game\.Battle\.Forge\(forge, upgrade\)"),
        "CancelForge": _find_symbol(repo, "scripts/SkirmishSmithy.cs", r"public bool CancelForge\("),
        "StepSmithies": _find_symbol(repo, "scripts/SkirmishSmithy.cs", r"Кузница: \{UpgradeName"),
        "BuildSmithy": _find_symbol(repo, "scripts/SkirmishSmithy.cs", r"public SkirmishActor\? BuildSmithy\("),
        "LearnPress": _find_symbol(repo, "remake/SkillCommands.cs", r"private bool PressLesson\("),
        "StepLessons": _find_symbol(repo, "scripts/SkirmishSkills.cs", r"Изучено умение"),
        "UseSkillPress": _find_symbol(repo, "remake/SkillCommands.cs", r"game\.Battle\.UseSkill\("),
        "StepVolley": _find_symbol(repo, "scripts/SkirmishSkills.cs", r"private void StepVolley\("),
        "StepFlame": _find_symbol(repo, "scripts/SkirmishSkills.cs", r"private bool StepFlame\("),
        "ThrowFire": _find_symbol(repo, "scripts/SkirmishSkills.cs", r"private void ThrowFire\("),
        "StepMending": _find_symbol(repo, "scripts/SkirmishSkills.cs", r"Raise\(ArmyBank\(a\.Record\[0\]\), 1, machine\.Position\)"),
        "BribePress": _find_symbol(repo, "remake/BribePage.cs", r"Подкуплено бойцов"),
        "StepTurncoats": _find_symbol(repo, "scripts/SkirmishBribe.cs", r"Оборотни пришли к вам открыто"),
        "TributePress": _find_symbol(repo, "remake/TributePanel.cs", r"Дань собрана"),
        "TowerShot": _find_symbol(repo, "scripts/SkirmishTowerKinds.cs", r"EffectSound\(shot, 6\)"),
        "StepTowerKind": _find_symbol(repo, "scripts/SkirmishTowerKinds.cs", r"private bool StepTowerKind\("),
        "RetreatFormPress": _find_symbol(repo, "remake/RemakeOverlay.cs", r"game\.Battle\.Retreat\(game\.Selection"),
        "TogetherPress": _find_symbol(repo, "remake/RemakeCommands.cs", r"game\.Battle\.WalkTogether\("),
        "CarefulHero": _find_symbol(repo, "remake/CarefulHero.cs", r"b\.Retreat\(\[hero\.Id\]"),
    }

    skills_text = (repo / "scripts" / "SkirmishSkills.cs").read_text(encoding="utf-8")
    field_repair_bug = "Raise(ArmyBank(a.Record[0]), 1, machine.Position)" in skills_text

    return AuditResult(
        catalog=catalog,
        unused_slots=_UNUSED_REASONS,
        symbols=symbols,
        referenced_candidates=_PROPOSED_REFS,
        field_repair_uses_army_bank=field_repair_bug,
    )


def _fmt(catalog: dict[tuple[str, int], SoundInfo], bank: str, sid: int) -> str:
    info = catalog[(bank, sid)]
    return f"`{bank} #{sid:02d}` ({info.dur_label})"


def _loc(symbols: dict[str, tuple[str, int]], key: str) -> str:
    rel, line = symbols[key]
    return f"`{rel}:{line}`"


def render_doc(result: AuditResult) -> str:
    cat = result.catalog
    s = result.symbols

    lines: list[str] = []
    lines.append("# Звуки для нового в ремейке (G168)")
    lines.append("")
    lines.append(
        "Аудит текущего озвучивания всех новых механик ремейка (кузница, умения, подкуп, внеплановая дань, новые башни, отступление и построение) "
        "и подбор 1–3 кандидатов из уже выгруженных оригинальных банков `*.FX` (`assets/imported/sound/manifest.json`: 100 номеров, 166 вариантов, 11025 Гц). "
        "Новых звуковых файлов в ветку не добавляется; окончательный выбор на слух делает Claude (в `tests/SoundPreview.tscn`). "
        "Документ генерируется и проверяется скриптом `tools/remake_sounds_audit.py`."
    )
    lines.append("")
    lines.append("## Главные находки")
    lines.append("")
    lines.append(
        f"- **Чужой звук по ошибке (`FieldRepair`, {_loc(s, 'StepMending')}):** полевая починка катапульты/баллисты вызывает "
        f"`Raise(ArmyBank(a.Record[0]), 1, ...)` = **`ARMY__02.FX #01`** ({cat[('ARMY__02.FX', 1)].dur_label}, голос ранения человека `DAT[A3]`), "
        f"а не удар по металлу `ARMY__00.FX #01` ({cat[('ARMY__00.FX', 1)].dur_label})! При каждом шаге ремонта машина вскрикивает раненым бойцом."
    )
    lines.append(
        "- **Полностью молчат 9 важных событий:** завершение улучшения в кузнице (`StepSmithies`), отмена ковки (`CancelForge`), "
        "завершение изучения умения (`StepLessons`), включение «Щитов» (`Shields`), «Ярость мавра» (`Rage`), раскрытие оборотня (`ComeOver`), "
        "автоотход «Осторожного героя» (`CarefulHero`), работа башни разведчика (`TowerKind.Scout`), горение клеток «Горящей земли» (`StepFlame`)."
    )
    lines.append(
        f"- **Только щелчок 0.01 с (`WORK.FX #04`):** заказ ковки, изучение умения, оплата подкупа, сбор внеплановой дани, отступление, построение и «Идти вместе» — все играют одинаковый 10-миллисекундный клик `OrderSound`."
    )
    lines.append(
        f"- **Свободный резерв оригинала:** во всех 9 банках найдено **{len(result.unused_slots)}** слотов, которые в оригинале вообще не звучат "
        f"(включая 6 слотов в `WORK.FX`: `#00`, `#03`, `#07`, `#08`, `#09`, `#10`, а также `ARMY__00 #14`, `ARMY__02 #00/#08`, `ARMY__03 #01/#02`). "
        f"Слоты `WORK.FX #07` (0.88 с), `#08` (1.35 с) и `#09` (0.55 с) изначально задумывались авторами как сигналы приказов, но в `LE:1` были перезаписаны четвёркой (`docs/sound-events.md`)."
    )
    lines.append("")
    lines.append("## События ремейка → сейчас → предложения из `*.FX`")
    lines.append("")
    lines.append("| Категория и событие | Место в коде | Что играет сейчас | 1–3 предложения из `*.FX` и почему подходят |")
    lines.append("| --- | --- | --- | --- |")

    rows = [
        # --- Кузница ---
        (
            "Кузница: закладка здания (`BuildSmithy`)",
            _loc(s, "BuildSmithy"),
            f"`WORK.FX #06` ({cat[('WORK.FX', 6)].dur_label}, закладка любой постройки)",
            f"1) Оставить {_fmt(cat, 'WORK.FX', 6)} (единообразно со всеми постройками). 2) Для короткого отклика — {_fmt(cat, 'ARMY__02.FX', 8)} (**не звучит в оригинале**, глухой удар 0.25 с).",
        ),
        (
            "Кузница: заказ улучшения (`Forge`)",
            _loc(s, "ForgePress"),
            f"`WORK.FX #04` ({cat[('WORK.FX', 4)].dur_label}, общий клик `OrderSound`)",
            f"1) {_fmt(cat, 'ARMY__00.FX', 1)} (в оригинале: удар по зданию/броне `WRK00 535`) — короткий металлический удар молота, 2 варианта. 2) {_fmt(cat, 'ARMY__00.FX', 12)} (`WRK00 7C4`, резкий звон 0.16 с). 3) {_fmt(cat, 'WORK.FX', 3)} (**не звучит в оригинале**, короткий щелчок 0.14 с).",
        ),
        (
            "Кузница: отмена заказа (`CancelForge`)",
            _loc(s, "CancelForge"),
            "Молчит",
            f"1) {_fmt(cat, 'WORK.FX', 2)} (в оригинале: закрытие окна Выбора/инвентаря `5CD3`) — понятный отбой/возврат. 2) {_fmt(cat, 'WORK.FX', 3)} (**не звучит в оригинале**, мягкий короткий отклик 0.14 с).",
        ),
        (
            "Кузница: улучшение выковано (`StepSmithies`)",
            _loc(s, "StepSmithies"),
            "Молчит (только строка в журнале)",
            f"1) {_fmt(cat, 'WORK.FX', 10)} (**не звучит в оригинале**, = `MENU.FX #02`, яркий сигнал 0.78 с). 2) {_fmt(cat, 'WORK.FX', 19)} (в оригинале: подбор предмета героем `1249B`, торжественный акцент 1.35 с). 3) {_fmt(cat, 'ARMY__00.FX', 1)} (двойной/одиночный удар по металлу).",
        ),
        (
            "Кузница: фоновый звук при работе",
            "`scripts/SkirmishSmithy.cs:148`",
            "Молчит (или играет лабораторию `ARMY__02 #14`, если шаблон 12 не отсечён)",
            f"1) {_fmt(cat, 'ARMY__02.FX', 12)} (в оригинале: завод `WRK02 F0D`, 3 вар., рабочий шум мастерской). 2) {_fmt(cat, 'ARMY__00.FX', 1)} раз в несколько секунд ковки (стук молота).",
        ),
        # --- Умения ---
        (
            "Умения: заказ / отмена изучения (`Learn`/`CancelLesson`)",
            _loc(s, "LearnPress"),
            f"`WORK.FX #04` ({cat[('WORK.FX', 4)].dur_label}, клик `OrderSound`)",
            f"1) На заказ: {_fmt(cat, 'WORK.FX', 0)} (**не звучит в оригинале**, тёплый сигнал 0.61 с) или {_fmt(cat, 'WORK.FX', 9)} (**не звучит в оригинале**, заклинание/умение 0.55 с). 2) На отмену: {_fmt(cat, 'WORK.FX', 2)} (закрытие/отбой).",
        ),
        (
            "Умения: изучение завершено (`StepLessons`)",
            _loc(s, "StepLessons"),
            "Молчит (только строка в журнале)",
            f"1) {_fmt(cat, 'WORK.FX', 10)} (**не звучит в оригинале**, чёткий сигнал 0.78 с). 2) {_fmt(cat, 'ARMY__03.FX', 2)} (**не звучит в оригинале**, высокий звон 0.90 с). 3) {_fmt(cat, 'WORK.FX', 19)} (в оригинале: находка предмета `1249B`).",
        ),
        (
            "Умение «Щиты» (`Shields` — активация и блок)",
            _loc(s, "UseSkillPress"),
            "При клике `WORK.FX #04`; при автосрабатывании и блоке — **молчит**",
            f"1) {_fmt(cat, 'ARMY__00.FX', 1)} (удар по броне/щиту `WRK00 535`, 2 вар.). 2) {_fmt(cat, 'ARMY__00.FX', 13)} (отскок `WRK00 7EB`, 0.10 с — идеален на срабатывание блока 50%). 3) {_fmt(cat, 'ARMY__02.FX', 8)} (**не звучит в оригинале**, 0.25 с).",
        ),
        (
            "Умение «Мощный удар» (`HeavyBlow`)",
            "`scripts/SkirmishSkills.cs:252`",
            f"Обычный удар `ARMY__00.FX #00/#01` ({cat[('ARMY__00.FX', 0)].dur_label})",
            f"1) {_fmt(cat, 'ARMY__00.FX', 14)} (**не звучит в оригинале**, тяжёлый громкий удар 1.46–1.63 с, 2 вар.). 2) {_fmt(cat, 'ARMY__00.FX', 12)} (`WRK00 7C4`, резкий акцент 0.16 с). 3) {_fmt(cat, 'ARMY__00.FX', 16)} (`WRK00 575`, мощный замах 0.54 с).",
        ),
        (
            "Умение «Залп» (`Volley`) и «Засада» (`Ambush`)",
            _loc(s, "StepVolley"),
            f"Обычный выстрел стрелы `ARMY__00.FX #02` ({cat[('ARMY__00.FX', 2)].dur_label})",
            f"1) Для «Залпа» оставить серию {_fmt(cat, 'ARMY__00.FX', 2)} + стартовый акцент {_fmt(cat, 'WORK.FX', 9)} (**не звучит в оригинале**, 0.55 с). 2) Для «Засады» — {_fmt(cat, 'ARMY__00.FX', 12)} (резкий первый выстрел 0.16 с) или {_fmt(cat, 'ARMY__00.FX', 16)} (свист 0.54 с).",
        ),
        (
            "Умение «Натиск» (`Charge`, кавалерия)",
            "`scripts/SkirmishSkills.cs:253`",
            "Обычный ближний удар `ARMY__00.FX #00`",
            f"1) {_fmt(cat, 'ARMY__02.FX', 4)} (в оригинале: конюшня `WRK02 1366`, 1.07 с — конский топот/ржание). 2) {_fmt(cat, 'ARMY__02.FX', 5)} (всадник `DAT[A3]`, 1.48–2.04 с). 3) {_fmt(cat, 'ARMY__00.FX', 14)} (**не звучит в оригинале**, тяжёлый таран).",
        ),
        (
            "Умение «Ярость мавра» (`Rage`)",
            "`scripts/SkirmishSkills.cs:215`",
            "Молчит",
            f"1) {_fmt(cat, 'WORK.FX', 8)} (**не звучит в оригинале**, бывший сигнал атаки `4E40`, 1.35 с). 2) {_fmt(cat, 'ARMY__02.FX', 0)} (**не звучит в оригинале**, 1.60 с). 3) {_fmt(cat, 'ARMY__00.FX', 14)} (**не звучит в оригинале**, рык/удар).",
        ),
        (
            "Умения «Дробь» (`Grapeshot`) и «Сквозной болт» (`PiercingBolt`)",
            "`scripts/SkirmishSkills.cs:318,329`",
            f"Обычный бросок `ARMY__00.FX #06` + взрыв `#07`/`#09`",
            f"1) «Дробь»: {_fmt(cat, 'ARMY__00.FX', 18)} (падение камней/осыпи `WRK00 955`, 1.64 с) или {_fmt(cat, 'ARMY__00.FX', 14)} (**не звучит в оригинале**, 1.5 с). 2) «Сквозной болт»: {_fmt(cat, 'ARMY__00.FX', 9)} (большой взрыв `WRK00 A65`) + {_fmt(cat, 'ARMY__00.FX', 12)} на каждое пробитие.",
        ),
        (
            "Умение «Горящая земля» (`BurningGround`)",
            f"{_loc(s, 'ThrowFire')}, {_loc(s, 'StepFlame')}",
            f"При броске: `ARMY__00.FX #04` (огонь); само пламя `StepFlame` **молчит**",
            f"1) При возгорании 3×3: {_fmt(cat, 'ARMY__00.FX', 5)} (загорание `WRK00 C76`, 0.47 с). 2) Пока горит земля: периодический {_fmt(cat, 'ARMY__00.FX', 8)} (треск пожара `WRK00 D5E`, 2.59 с).",
        ),
        (
            "Умение «Полевая починка» (`FieldRepair`)",
            _loc(s, "StepMending"),
            f"**ОШИБКА:** `ARMY__02.FX #01` ({cat[('ARMY__02.FX', 1)].dur_label}, крик раненого человека!)",
            f"1) Заменить банк на {_fmt(cat, 'ARMY__00.FX', 1)} (удар по дереву/броне `WRK00 535`, 0.22–0.25 с — вероятно, именно его автор и имел в виду под номером `1`!). 2) {_fmt(cat, 'ARMY__02.FX', 8)} (**не звучит в оригинале**, короткий стук 0.25 с). 3) {_fmt(cat, 'ARMY__00.FX', 13)} (0.10 с).",
        ),
        # --- Подкуп ---
        (
            "Подкуп: оплата в окне дипломатии (`Bribe`)",
            _loc(s, "BribePress"),
            f"`WORK.FX #04` ({cat[('WORK.FX', 4)].dur_label}, клик `OrderSound`)",
            f"1) {_fmt(cat, 'WORK.FX', 19)} (в оригинале: получение предмета `1249B`, 1.35 с — звон награды/сделки). 2) {_fmt(cat, 'WORK.FX', 3)} (**не звучит в оригинале**, тихий шорох/сделка 0.14 с). 3) {_fmt(cat, 'ARMY__03.FX', 2)} (**не звучит в оригинале**, тайный акцент 0.90 с).",
        ),
        (
            "Подкуп: раскрытие оборотней (`ComeOver` / `StepTurncoats`)",
            _loc(s, "StepTurncoats"),
            "Молчит (только строка в журнале)",
            f"1) {_fmt(cat, 'WORK.FX', 9)} (**не звучит в оригинале**, бывший сигнал `52A6`, 0.55 с). 2) {_fmt(cat, 'WORK.FX', 5)} (в оригинале: сбор отряда `4C40`, 0.23 с — переход под флаг игрока). 3) {_fmt(cat, 'WORK.FX', 1)} (сообщение дипломатии `F75D`, 0.71 с).",
        ),
        # --- Внеплановая дань ---
        (
            "Внеплановая дань: сбор (`CollectTribute`)",
            _loc(s, "TributePress"),
            f"`WORK.FX #04` ({cat[('WORK.FX', 4)].dur_label}, клик `OrderSound`)",
            f"1) {_fmt(cat, 'WORK.FX', 19)} (в оригинале: подбор предмета `1249B`, 1.35 с — яркий звон пополнения казны). 2) {_fmt(cat, 'WORK.FX', 10)} (**не звучит в оригинале**, звонкий сигнал 0.78 с). 3) {_fmt(cat, 'WORK.FX', 0)} (**не звучит в оригинале**, 0.61 с).",
        ),
        # --- Новые башни ---
        (
            "Новые башни: выстрел катапульты и баллисты (`TowerShot`)",
            _loc(s, "TowerShot"),
            f"`ARMY__00.FX #06` ({cat[('ARMY__00.FX', 6)].dur_label}) одинаково на обе",
            f"1) Для башни с катапультой оставить {_fmt(cat, 'ARMY__00.FX', 6)} (бросок камня) + взрыв {_fmt(cat, 'ARMY__00.FX', 7)}. 2) Для башни с баллистой отличить выстрел через {_fmt(cat, 'ARMY__00.FX', 2)} (резкий спуск тетивы `0.29–0.37 с`) или {_fmt(cat, 'ARMY__00.FX', 16)} (0.54 с) вместо длинного скрипа катапульты (1.76 с).",
        ),
        (
            "Новые башни: башня разведчика (`TowerKind.Scout`)",
            _loc(s, "StepTowerKind"),
            "Молчит (только `WORK.FX #06` при закладке)",
            f"1) При постройке/раскрытии засады в лесу: {_fmt(cat, 'ARMY__03.FX', 10)} (в оригинале: Говорящее лицо `DAT[A3]`, короткий резкий пинг 0.16 с) или {_fmt(cat, 'WORK.FX', 3)} (**не звучит в оригинале**, 0.14 с). 2) Тихое сканирование оставить без звука, чтобы не шуметь каждые 32 тика.",
        ),
        # --- Отступление ---
        (
            "Отступление: ручной приказ (`Retreat`) и «Осторожный герой» (`CarefulHero`)",
            f"{_loc(s, 'RetreatFormPress')}, {_loc(s, 'CarefulHero')}",
            f"Ручной: `WORK.FX #04` ({cat[('WORK.FX', 4)].dur_label}); автоотход героя: **молчит**",
            f"1) {_fmt(cat, 'WORK.FX', 7)} (**не звучит в оригинале**, бывший сигнал движения `4D50`, 0.88 с — чёткий горн/отход). 2) {_fmt(cat, 'WORK.FX', 2)} (отбой `5CD3`, 0.45 с). 3) Для «Осторожного героя» — {_fmt(cat, 'WORK.FX', 1)} (тревожный сигнал сообщения 0.71 с) или {_fmt(cat, 'WORK.FX', 15)} (короткий сигнал отряда 1.58 с).",
        ),
        # --- Построение и Идти вместе ---
        (
            "Построение (`Formation`) и «Идти вместе» (`WalkTogether`)",
            f"{_loc(s, 'RetreatFormPress')}, {_loc(s, 'TogetherPress')}",
            f"`WORK.FX #04` ({cat[('WORK.FX', 4)].dur_label}, общий клик `OrderSound`)",
            f"1) {_fmt(cat, 'WORK.FX', 5)} (в оригинале: сбор отряда `4C40`, 0.23 с — идеально совпадает со смыслом построения и общего шага!). 2) {_fmt(cat, 'WORK.FX', 7)} (**не звучит в оригинале**, 0.88 с). 3) {_fmt(cat, 'WORK.FX', 0)} (**не звучит в оригинале**, 0.61 с).",
        ),
    ]

    for c0, c1, c2, c3 in rows:
        lines.append(f"| {c0} | {c1} | {c2} | {c3} |")

    lines.append("")
    lines.append("## Все неиспользуемые в оригинале слоты `*.FX` (резерв для выбора)")
    lines.append("")
    lines.append(
        f"Ниже перечислены все **{len(result.unused_slots)}** слотов из 100 номеров оригинальных банков, "
        f"которые в оригинальной игре 1999 года никогда не достигают микшера (можно сразу прослушать в `tests/SoundPreview.tscn`):"
    )
    lines.append("")
    lines.append("| Банк | Номер | Длительность | Уровень (`mean_level`) | Почему не звучит в оригинале |")
    lines.append("| --- | ---: | --- | ---: | --- |")
    for bank, sid, reason in result.unused_slots:
        info = cat[(bank, sid)]
        lines.append(f"| `{bank}` | `#{sid:02d}` | {info.dur_label} | {info.max_level} | {reason} |")

    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit G168 remake sound candidates from original FX banks.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true", help="Write docs/remake-sounds.md")
    group.add_argument("--check", action="store_true", help="Check docs/remake-sounds.md against manifest and code")
    args = parser.parse_args(argv)

    result = run_audit(REPO)
    doc = render_doc(result)

    if args.write:
        DOC_PATH.write_text(doc, encoding="utf-8")
        print(
            f"Wrote {DOC_PATH.relative_to(REPO)}: {len(result.catalog)} FX slots inspected, "
            f"{len(result.unused_slots)} unused slots cataloged, {len(result.referenced_candidates)} candidates verified."
        )
        return 0

    if not DOC_PATH.exists():
        print(f"Missing {DOC_PATH.relative_to(REPO)}; run with --write", file=sys.stderr)
        return 1
    current = DOC_PATH.read_text(encoding="utf-8")
    if current != doc:
        diff = "".join(
            difflib.unified_diff(
                current.splitlines(keepends=True),
                doc.splitlines(keepends=True),
                fromfile="docs/remake-sounds.md (actual)",
                tofile="docs/remake-sounds.md (expected)",
            )
        )
        print(diff, file=sys.stderr)
        return 1
    print(
        f"OK: {DOC_PATH.relative_to(REPO)} matches live manifest & source "
        f"({len(result.catalog)} FX slots, {len(result.unused_slots)} unused)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
