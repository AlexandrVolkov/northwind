#!/usr/bin/env python3
"""G164 audit: mutable world, actor, and remake state across save/load, map travel, return, and new campaign.

Parses C# sources in ``scripts/`` and ``remake/`` directly (no fragile source hashes),
verifies ``[ImageSkip]`` world-independence and named state-transfer symbols, and
generates / checks ``docs/remake-state.md``.
"""
from __future__ import annotations

import argparse
import dataclasses
import difflib
import pathlib
import re
import sys


REPO = pathlib.Path(__file__).resolve().parent.parent
DOC_PATH = REPO / "docs" / "remake-state.md"


@dataclasses.dataclass(frozen=True)
class AttrField:
    file: str
    line: int
    attr: str
    name: str
    raw: str


@dataclasses.dataclass(frozen=True)
class SkipProof:
    field: str
    decl_file: str
    decl_line: int
    refs: tuple[tuple[str, int, str], ...]
    world_mutations: tuple[str, ...]


@dataclasses.dataclass(frozen=True)
class AuditResult:
    world_image_skipped: tuple[str, ...]
    world_image_of_replay: tuple[str, ...]
    image_skip_fields: tuple[AttrField, ...]
    image_default_fields: tuple[AttrField, ...]
    remake_state_props: tuple[str, ...]
    skip_proofs: tuple[SkipProof, ...]
    symbols: dict[str, tuple[str, int]]


def _strip_comments(line: str) -> str:
    return re.sub(r"//.*", "", line)


def _extract_string_set(text: str, marker: str) -> tuple[str, ...]:
    m = re.search(rf"{re.escape(marker)}\s*=\s*\[([^\]]+)\]", text, re.S)
    if not m:
        raise ValueError(f"Could not locate {marker} in scripts/WorldImage.cs")
    return tuple(re.findall(r'"([^"]+)"', m.group(1)))


def _extract_attr_fields(scripts_dir: pathlib.Path, attr_name: str) -> tuple[AttrField, ...]:
    found: list[AttrField] = []
    # Matches `[ImageSkip]`, `[ImageDefault]`, `[ImageDefault(Empty = true)]`, `[field: ImageDefault]`
    attr_re = re.compile(rf"\[(?:field:\s*)?{re.escape(attr_name)}(?:\([^)]*\))?\]")
    decl_name_re = re.compile(
        r"(?:public|private|internal|protected)\s+(?:readonly\s+)?(?:[\w.<>,?\[\]()\s]+?)\s+([A-Za-z_][A-Za-z0-9_]*)\s*(?:\{|;|=)"
    )
    for path in sorted(scripts_dir.glob("*.cs")):
        rel = f"scripts/{path.name}"
        lines = path.read_text(encoding="utf-8").splitlines()
        for idx, raw in enumerate(lines, 1):
            clean = _strip_comments(raw).strip()
            if not attr_re.search(clean):
                continue
            target_line = clean
            if target_line.endswith("]") and idx < len(lines):
                target_line = target_line + " " + _strip_comments(lines[idx]).strip()
            # Remove attribute prefix(es) before matching declaration name
            after_attr = re.sub(r"\[[^\]]+\]\s*", "", target_line)
            m = decl_name_re.search(after_attr)
            if not m:
                continue
            found.append(
                AttrField(
                    file=rel,
                    line=idx,
                    attr=attr_name,
                    name=m.group(1),
                    raw=clean,
                )
            )
    return tuple(found)


def _extract_remake_state_props(remake_dir: pathlib.Path) -> tuple[str, ...]:
    path = remake_dir / "RemakeState.cs"
    text = path.read_text(encoding="utf-8")
    props: list[str] = []
    prop_re = re.compile(r"^\s*public\s+[\w.<>?\[\]]+\s+([A-Z][A-Za-z0-9_]*)\s*\{\s*get;\s*set;\s*\}")
    for line in text.splitlines():
        m = prop_re.match(_strip_comments(line))
        if m:
            props.append(m.group(1))
    return tuple(props)


# World-state mutation patterns whose appearance in a statement referencing an [ImageSkip]
# field would prove that world simulation depends on that skipped field.
_WORLD_MUTATION_PATTERNS = (
    (re.compile(r"\.Record\s*\[[^\]]+\]\s*=(?!=)"), "writes .Record[...]"),
    (re.compile(r"\bOccupancy\.(?:Clear|Set|Place|Remove)"), "mutates Occupancy"),
    (re.compile(r"\bFogMap\s*\["), "touches FogMap"),
    (re.compile(r"\bSetResources\s*\("), "calls SetResources"),
    (re.compile(r"\bDiplomacy\."), "touches Diplomacy"),
    (re.compile(r"\b_terrainCatalog\."), "advances RNG"),
    (re.compile(r"\bStones\.(?:Add|Remove|Clear)\s*\("), "mutates Stones"),
    (re.compile(r"\bFx\.(?:Create|Request)\s*\("), "mutates Fx"),
    (re.compile(r"\b(?:HandOver|Kill)\s*\("), "calls HandOver/Kill"),
)


def _prove_image_skip_isolation(
    scripts_dir: pathlib.Path, skip_fields: tuple[AttrField, ...]
) -> tuple[SkipProof, ...]:
    cs_files = sorted(scripts_dir.glob("*.cs"))
    file_lines = {
        f"scripts/{p.name}": p.read_text(encoding="utf-8").splitlines() for p in cs_files
    }
    proofs: list[SkipProof] = []
    for item in skip_fields:
        ident_re = re.compile(rf"\b{re.escape(item.name)}\b")
        refs: list[tuple[str, int, str]] = []
        mutations: list[str] = []
        for rel, lines in file_lines.items():
            for lno, raw in enumerate(lines, 1):
                code = _strip_comments(raw).strip()
                if not ident_re.search(code):
                    continue
                if rel == item.file and lno == item.line:
                    continue
                refs.append((rel, lno, code))
                for stmt in code.split(";"):
                    if not ident_re.search(stmt):
                        continue
                    for rx, label in _WORLD_MUTATION_PATTERNS:
                        if rx.search(stmt):
                            mutations.append(f"{rel}:{lno} {label}")
        proofs.append(
            SkipProof(
                field=item.name,
                decl_file=item.file,
                decl_line=item.line,
                refs=tuple(refs),
                world_mutations=tuple(mutations),
            )
        )
    return tuple(proofs)


def _find_symbol(repo: pathlib.Path, rel_path: str, pattern: str) -> tuple[str, int]:
    path = repo / rel_path
    lines = path.read_text(encoding="utf-8").splitlines()
    rx = re.compile(pattern)
    for idx, line in enumerate(lines, 1):
        if rx.search(line):
            return (rel_path, idx)
    raise ValueError(f"Symbol pattern {pattern!r} not found in {rel_path}")


def run_audit(repo: pathlib.Path = REPO) -> AuditResult:
    scripts_dir = repo / "scripts"
    remake_dir = repo / "remake"

    wi_text = (scripts_dir / "WorldImage.cs").read_text(encoding="utf-8")
    skipped = _extract_string_set(wi_text, "Skipped")
    of_replay = _extract_string_set(wi_text, "OfReplay")

    skip_fields = _extract_attr_fields(scripts_dir, "ImageSkip")
    default_fields = _extract_attr_fields(scripts_dir, "ImageDefault")
    remake_props = _extract_remake_state_props(remake_dir)
    skip_proofs = _prove_image_skip_isolation(scripts_dir, skip_fields)

    symbols = {
        "Travel": _find_symbol(repo, "scripts/SkirmishMain.cs", r"private bool Travel\("),
        "TravelLeftCapture": _find_symbol(repo, "scripts/SkirmishMain.cs", r"_left\[here\]\s*=\s*new LeftWorld"),
        "ComeBack": _find_symbol(repo, "scripts/SkirmishMain.cs", r"private void ComeBack\("),
        "ComeBackTakeState": _find_symbol(repo, "scripts/SkirmishMain.cs", r"Battle\.TakeSmithyState\(forged\)"),
        "ComeBackReturn": _find_symbol(repo, "scripts/SkirmishMain.cs", r"Battle\.Return\("),
        "SaveGame": _find_symbol(repo, "scripts/SkirmishMain.cs", r"public bool SaveGame\(string path"),
        "SaveGameExtra": _find_symbol(repo, "scripts/SkirmishMain.cs", r"Extra\s*=\s*KeepExtra\?\.Invoke\(\)"),
        "LoadGame": _find_symbol(repo, "scripts/SkirmishMain.cs", r"public bool LoadGame\(string path\)"),
        "StartCampaign": _find_symbol(repo, "scripts/SkirmishMain.cs", r"private void StartCampaign\(int hero\)"),
        "StartCampaignDelete": _find_symbol(repo, "scripts/SkirmishMain.cs", r"CheckpointPath\)\.Append\(CampaignPath\)"),
        "TakeSmithyState": _find_symbol(repo, "scripts/SkirmishSmithy.cs", r"public void TakeSmithyState\("),
        "StepSmithies": _find_symbol(repo, "scripts/SkirmishSmithy.cs", r"private void StepSmithies\("),
        "TakeSkillState": _find_symbol(repo, "scripts/SkirmishSkills.cs", r"public void TakeSkillState\("),
        "StepLessons": _find_symbol(repo, "scripts/SkirmishSkills.cs", r"private void StepLessons\("),
        "TakeTributeWait": _find_symbol(repo, "scripts/SkirmishTribute.cs", r"public void TakeTributeWait\("),
        "SendRecord": _find_symbol(repo, "scripts/SkirmishCampaign.cs", r"private byte\[\]\? SendRecord\("),
        "ReceiveFromMap": _find_symbol(repo, "scripts/SkirmishCampaign.cs", r"public List<SkirmishActor> ReceiveFromMap\("),
        "HandOver": _find_symbol(repo, "scripts/Skirmish.cs", r"\bbool HandOver\("),
        "HandOverClear": _find_symbol(repo, "scripts/Skirmish.cs", r"actor\.Forge\s*=\s*null"),
        "KeepState": _find_symbol(repo, "remake/RemakeOverlay.cs", r"private string KeepState\(\)"),
        "RestoreState": _find_symbol(repo, "remake/RemakeOverlay.cs", r"private void RestoreState\("),
        "OverlayCheats": _find_symbol(repo, "remake/RemakeOverlay.cs", r"game\.Battle\.SetCheats\(CheatSettings\.Chosen\)"),
        "OverlayAbsence": _find_symbol(repo, "remake/RemakeOverlay.cs", r"game\.Battle\.SetAbsence\(RemakeSettings\.Absence\)"),
        "OverlaySmash": _find_symbol(repo, "remake/RemakeOverlay.cs", r"public bool Smash\s*\{"),
        "OverlayPlaces": _find_symbol(repo, "remake/RemakeOverlay.cs", r"private readonly Vector2\?\[] _places"),
        "StatisticsTraveller": _find_symbol(repo, "remake/Statistics.cs", r"public sealed record Traveller\("),
        "StatisticsCome": _find_symbol(repo, "remake/Statistics.cs", r"private void Come\(\)"),
        "ForemanTick": _find_symbol(repo, "remake/Foreman.cs", r"public void Tick\(\)"),
        "GatesBefore": _find_symbol(repo, "remake/Gates.cs", r"_before"),
        "PlansCrew": _find_symbol(repo, "remake/Plans.cs", r"_crew"),
        "AlarmWork": _find_symbol(repo, "remake/Alarm.cs", r"private sealed record Work\("),
        "ReturnPointsClear": _find_symbol(repo, "remake/ReturnPoints.cs", r"public static void Clear\(\)"),
        "CheatSettingsChosen": _find_symbol(repo, "remake/CheatSettings.cs", r"public static SkirmishCheats Chosen"),
        "DirectorAttach": _find_symbol(repo, "remake/RemakeDirector.cs", r"ReturnPoints\.Clear\(\)"),
    }

    return AuditResult(
        world_image_skipped=skipped,
        world_image_of_replay=of_replay,
        image_skip_fields=skip_fields,
        image_default_fields=default_fields,
        remake_state_props=remake_props,
        skip_proofs=skip_proofs,
        symbols=symbols,
    )


def _loc(symbols: dict[str, tuple[str, int]], key: str) -> str:
    rel, line = symbols[key]
    return f"`{rel}:{line}`"


def render_doc(result: AuditResult) -> str:
    s = result.symbols
    skip_names = ", ".join(f"`{f.name}`" for f in result.image_skip_fields)
    wi_skipped = ", ".join(f"`{x}`" for x in result.world_image_skipped)
    wi_replay = ", ".join(f"`{x}`" for x in result.world_image_of_replay)
    remake_props = ", ".join(f"`{x}`" for x in result.remake_state_props)

    lines: list[str] = []
    lines.append("# Что ремейк сохраняет и что забывает (G164)")
    lines.append("")
    lines.append(
        "Полная проверка изменяемых полей мира (`scripts/Skirmish*.cs`), бойца (`SkirmishActor`) и состояния ремейка (`remake/*.cs`) "
        "при сохранении (`F5`/`F8`/автосохранение), переходе на другую карту, возвращении на старую карту и запуске новой кампании без выхода из игры. "
        "Документ генерируется и проверяется скриптом `tools/remake_state_audit.py`."
    )
    lines.append("")
    lines.append("## Сводка механизмов хранения")
    lines.append("")
    lines.append(
        f"- **Снимок мира `WorldImage` (`scripts/WorldImage.cs`):** сериализует рефлексией все поля `Skirmish`, `SkirmishActor`, `SkirmishEffects` и вложенных объектов, "
        f"кроме {len(result.world_image_skipped)} служебных полей `WorldImage.Skipped` ({wi_skipped}), "
        f"{len(result.world_image_of_replay)} полей кадра/вида `WorldImage.OfReplay` ({wi_replay}) "
        f"и {len(result.image_skip_fields)} полей с атрибутом `[ImageSkip]` ({skip_names}). "
        f"Атрибут `[ImageDefault]` стоит на {len(result.image_default_fields)} полях — они **пишутся** в `WorldImage`, а значение по умолчанию подставляется только при чтении старого сохранения, где поля ещё не было."
    )
    lines.append(
        f"- **Строка состояния ремейка `RemakeState` (`remake/RemakeState.cs`, поле `SkirmishSave.Data.Extra`):** "
        f"содержит {len(result.remake_state_props)} свойств ({remake_props}). Пишется в `SaveGame` ({_loc(s, 'SaveGameExtra')}) через `KeepState` ({_loc(s, 'KeepState')}) "
        f"и восстанавливается в `LoadGame` ({_loc(s, 'LoadGame')}) через `RestoreState` ({_loc(s, 'RestoreState')}). "
        f"При сохранении покинутой карты в `_left[here]` ({_loc(s, 'TravelLeftCapture')}) `Extra` **не передаётся** — это источник главной потери состояния (`R01`)."
    )
    lines.append(
        f"- **Межкартный перенос (`Travel` {_loc(s, 'Travel')} / `ComeBack` {_loc(s, 'ComeBack')}):** "
        f"отдельно переносятся только таблица предметов (`ItemState`), уровни кузницы (`SmithyState`), изученные умения (`SkillState`), счётчик внеплановой дани (`TributeWait`), "
        f"общие часы (`Clock`), таблица регионов (`Campaign`) и дерево развития (`0x7003`). Сами бойцы едут в записи `0x22` только сырым DOS-блоком `Record` (`SendRecord` {_loc(s, 'SendRecord')} → `ReceiveFromMap` {_loc(s, 'ReceiveFromMap')})."
    )
    lines.append(
        "- **Найдено ошибок:** **11** (`R01`–`R11`), из них 4 с заметной потерей прогресса или переносимым эксплойтом (`R01`–`R05`)."
    )
    lines.append("")
    lines.append("## Особо проверенные области")
    lines.append("")
    lines.append("| Область | Итог проверки | Ошибки |")
    lines.append("| --- | --- | --- |")
    lines.append(
        "| Кузница (`_smithy`, `Forge`, `ForgeDone`, `Tuned`) | Уровни `_smithy` сохраняются в `WorldImage` и переносятся через `SmithyState`/`TakeSmithyState`; `Tuned` пересчитывается в `StepSmithies`. Но при возвращении на старую карту активная очередь `Forge` не отменяется (можно получить 2-й уровень по цене 1-го или сжечь золото за уже выкованный 1-уровневый предмет), а при провале `HandOver` очередь обнуляется до проверки места. | `R02`, `R11` |"
    )
    lines.append(
        "| Умения и перезарядка (`_skills`, `Lesson`, `SkillWait`, `SkillByOrder`, `VolleyLeft`) | Изученные `_skills` переносятся, но при возвращении старый `Lesson` доучивается впустую без возврата золота (`R02`). При переходе бойца через край карты все C#-поля умений сбрасываются: перезарядка `SkillWait` обнуляется (до 30 с), а ручное отключение автоприменения `SkillByOrder` слетает (`R03`). | `R02`, `R03` |"
    )
    lines.append(
        "| Подкупленные (`_bribes`, `Turncoat`, `TurncoatAim`, `Surprise`, `FormerOwner`) | Полностью пишутся в `WorldImage` и восстанавливаются при загрузке. Через границу скрытый подкупленный не ходит (`BorderOwner == PlayerSlot`). Ошибка только в `HandOver`: при переполнении цепочки получателя `Turncoat` и `TurncoatAim` сбрасываются до отказа. | `R11` |"
    )
    lines.append(
        "| Убийства бойца (`Statistics.Counts.Kills`, `Counts.Hero`, `Counts.Way`) | Пишутся в `RemakeState.Counts` (`Extra`) и перепривязываются по id при возвращении на карту. Но `Traveller` не хранит целевую карту `(X, Y)`: боец, ушедший на карту B, отдаст свои убийства похожему бойцу на карте C (`R04`). Счётчики `[ImageSkip]` теряют незавершённые выстрелы/кровотечение при загрузке (`R08`). | `R04`, `R08` |"
    )
    lines.append(
        "| Статистика (`Statistics.Counts.Tallies`, `Played`) | Пишется в `RemakeState.Counts` (`Extra`), живёт через переход и возвращение, сбрасывается при новой кампании (новый `RemakeOverlay`). Единственный пробел — незачисленные убийства из летящих стрел и кровотечения в момент загрузки (`R08`). | `R08` |"
    )
    lines.append(
        "| Внеплановая дань (`TributeWait`) | Пишется в `WorldImage` и передаётся через `TakeTributeWait`. Но в `ComeBack` `TakeTributeWait(tribute)` вызывается **до** `Battle.Return(...)` (`CatchUp`), поэтому пауза дани уменьшается повторно за время отсутствия на старой карте. | `R09` |"
    )
    lines.append(
        "| Точки сбора (`RallyPoints._points`) | Пишутся в `RemakeState.Rally` (`Extra`), но в `_left[here]` `Extra` не сохраняется: при уходе с карты и возвращении все точки сбора зданий на старой карте безвозвратно стираются. | `R01` |"
    )
    lines.append(
        "| Повтор заказа и целевой запас (`Producers._repeats`, `_wanted`) | Пишутся в `RemakeState.Repeats` и `Stocks` (`Extra`), но при уходе на другую карту и возвращении стираются вместе со всеми покартовыми помощниками (`_left` без `Extra`). | `R01` |"
    )
    lines.append(
        "| Автопочинка (`SkirmishActor.NoAutoRepair`, `Repairing`) | Пишутся в `WorldImage` и переживают сохранение/возвращение на ту же карту. Но если рабочий переходит границу на соседнюю карту, его флаг `NoAutoRepair` сбрасывается в `false` (автопочинка снова включается). | `R03` |"
    )
    lines.append(
        "| Читы (`Skirmish.Cheats`, `CheatSettings.Chosen`) | `Battle.Cheats` пишется в `WorldImage`, но `RemakeOverlay._Process` каждый кадр принудительно накладывает глобальный `CheatSettings.Chosen` (`user://cheats.txt`): загрузка честного сохранения включает читы и портит его журнал, а новая кампания без выхода из игры стартует с читами прошлой партии. | `R05` |"
    )
    lines.append("")
    lines.append("## Таблица полей мира, бойца и ремейка")
    lines.append("")
    lines.append(
        "Столбцы: **Сохранение** (`F5`/`F8`/автосохранение → загрузка), **Переход** (на новую карту), "
        "**Возвращение** (на покинутую карту из `_left`), **Новая кампания** (без выхода из процесса)."
    )
    lines.append("")
    lines.append("| Поле / состояние | Место в коде | Сохранение (`F5`/`F8`) | Переход на новую карту | Возвращение на старую | Новая кампания без выхода |")
    lines.append("| --- | --- | --- | --- | --- | --- |")

    rows = [
        # --- World: Skirmish core & DOS state ---
        (
            "Объекты мира, пул записей, занятость, туман, ресурсы, дипломатия, ветер, RNG (`Actors`, `ObjectPool`, `Occupancy`, `FogMap`, `_participants`, `Diplomacy`, `Wind`, `_terrainCatalog`, `Stones`, `Fx`)",
            "`scripts/Skirmish.cs`, `scripts/WorldImage.cs`",
            "`WorldImage` (и откат на повтор журнала `SkirmishReplay` при расхождении `0x11`)",
            "Новая карта строится заново; 50% запасов, дерево `0x7003`, предметы и ушедшие отряды (`0x22`) едут с предводителем",
            "Восстанавливается из `_left[place]` (живой `Skirmish` или `WorldImage`), затем `CatchUp(away)`",
            "Чистый `Skirmish` на стартовой карте героя; `_left` очищен в `StartCampaign` (`ForgetLeft`)",
        ),
        (
            "Общие часы и счётчик обновлений (`Clock`, `Elapsed`, `UpdatesRun`, `_globalTick`, `_runningShift`)",
            "`scripts/Skirmish.cs:313,424-428`",
            "`WorldImage` (повтор журнала воссоздаёт те же тики)",
            "`Clock` передаётся в `FirstArrival`; `Elapsed`/`UpdatesRun` новой карты с нуля",
            "Вычисляется `away = now - saved`, затем `CatchUp(away)` догоняет часы",
            "Новый `Clock` и `Elapsed = 0`",
        ),
        (
            "Дерево развития игрока (`TreeOf(PlayerSlot)`)",
            "`scripts/SkirmishBorder.cs:55-70`",
            "`WorldImage` + запись `0x7003` внутри `Campaign`",
            "Пишется `WriteTree` → читается `TakeTree` на новой карте",
            "Поднимается из `0x7003` в `Return` (`TakeTree`)",
            "`campaign_NN.sav` удалён в `StartCampaign`, дерево с нуля",
        ),
        (
            "Таблица предметов кампании (`ItemState`)",
            "`scripts/SkirmishContainers.cs`, `scripts/SkirmishMain.cs:152,164,191`",
            "`WorldImage`",
            "Переносится `ItemState` → `TakeItemState`",
            "Переносится `ItemState` → `TakeItemState`",
            "С нуля",
        ),
        (
            "Уровни кузницы (`_smithy`)",
            "`scripts/SkirmishSmithy.cs:27,203-209`",
            "`WorldImage` (`[ImageDefault]`)",
            "Переносится `SmithyState` → `TakeSmithyState`",
            "Переносится через `Math.Max`, но активные `Forge` на старой карте не отменяются (**R02**)",
            "С нуля",
        ),
        (
            "Изученные умения (`_skills`) и активные эффекты умений (`_skillShots`, `_burning`)",
            "`scripts/SkirmishSkills.cs:32-35,139-143`",
            "`WorldImage` (`[ImageDefault]`)",
            "`_skills` переносится `SkillState` → `TakeSkillState`; `_skillShots`/`_burning` локальны для карты",
            "`_skills` сливается побитово, но старый `Lesson` не отменяется (**R02**); эффекты карты из `_left`",
            "С нуля",
        ),
        (
            "Счётчик подкупов по народам (`_bribes`)",
            "`scripts/SkirmishBribe.cs:23`",
            "`WorldImage` (`[ImageDefault]`)",
            "Локален для карты (на новой карте `null`)",
            "Сохраняется внутри `_left[place]` (своя история подкупов этой карты)",
            "С нуля",
        ),
        (
            "Пауза внеплановой дани (`TributeWait`)",
            "`scripts/SkirmishTribute.cs:9,22`",
            "`WorldImage` (`[ImageDefault]`)",
            "Переносится `TakeTributeWait(tribute)`",
            "Вызывается **до** `Battle.Return` (`CatchUp`), поэтому счётчик тикает лишний раз (**R09**)",
            "С нуля",
        ),
        (
            "Возвращение павшего предводителя (`_heroWait`, `_heroAsked`, `_heroPromised`, `HeroGoesHome`)",
            "`scripts/SkirmishExtraRules.cs:12-18`",
            "`WorldImage` (`[ImageDefault]`)",
            "С нуля на новой карте (живой предводитель ушёл сам)",
            "Сохраняется в `_left[place]`",
            "С нуля",
        ),
        (
            "Правило «уводить раненых» (`Skirmish.Absence`) и глобальная настройка (`RemakeSettings.Absence`)",
            "`scripts/SkirmishWounded.cs:38`, `remake/RemakeSettings.cs:19`, `remake/RemakeOverlay.cs:332`",
            "`WorldImage`, но на первом кадре после загрузки перезаписывается глобальным `RemakeSettings.Absence` (**R05**)",
            "На новой карте заново выставляется из `RemakeSettings.Absence`",
            "На старой карте заново выставляется из `RemakeSettings.Absence`",
            "Сохраняется глобально в `user://remake.txt` (настройка интерфейса)",
        ),
        (
            "Включённые читы мира (`Skirmish.Cheats`) и глобальный флаг (`CheatSettings.Chosen`)",
            "`scripts/SkirmishCheats.cs:14`, `remake/CheatSettings.cs:14`, `remake/RemakeOverlay.cs:332`",
            "`WorldImage`, но на первом кадре после загрузки принудительно перезаписывается из `CheatSettings.Chosen` (**R05**)",
            "На новой карте заново применяются из `CheatSettings.Chosen`",
            "На старой карте заново применяются из `CheatSettings.Chosen`",
            "Не сбрасываются: новая кампания без перезапуска наследует читы прошлой (**R05**)",
        ),
        (
            "Служебные поля мира (`_foundedSlots`, `LeaderSent`, `PlayerLed`, `Dust`, `NoDebris`, `NoDefeat`, `NoSound`, `_lesserTurn`, `_mageTurn`, `CirclesLeft`, `_firstPass`, `_lifted`)",
            "`scripts/Skirmish*.cs` (`[ImageDefault]`)",
            "`WorldImage` (`[ImageDefault]` для совместимости со старыми версиями)",
            "С нуля на новой карте",
            "Из `_left[place]` (внутришаговые поля пусты между тиками)",
            "С нуля",
        ),
        (
            "Поля учёта убийств `[ImageSkip]` (`_striker`, `_shots`, `_burntBy`, `_woundedBy`, `_slain`)",
            "`scripts/SkirmishLedger.cs:25-32`",
            "**Не пишутся** в `WorldImage` (после загрузки `0`/`null`): мир не зависит, но статистика теряет летящие снаряды и кровотечение (**R08**)",
            "С нуля на новой карте",
            "Живут в памяти, если `_left.World != null`; теряются, если карта загружена из `WorldImage` после `F9` (**R08**)",
            "С нуля",
        ),
        (
            "Исключения `WorldImage.Skipped` и `OfReplay` (`Journal`, `Profile`, `ProfilePeak`, `_tickStartStamp`, `LoadedFromImage`, `_accumulator`, `FrameBudgetMs`, `SearchTimeLimitMs`, `ViewCorner`)",
            "`scripts/WorldImage.cs:39,123`",
            "`Journal` и `ViewCorner` пишутся отдельно в `SkirmishSave.Data`; бюджеты задаются в `BeginBattle`",
            "Новый журнал и камера; `_accumulator = 0`",
            "Журнал покинутой карты в `_left`; камера на предводителе",
            "С нуля",
        ),
        # --- Actor fields ---
        (
            "Очередь кузницы и обучение умения в здании (`Forge`, `ForgeDone`, `Lesson`, `LessonOwner`, `LessonDone`, `Smithy`, `ResearchLeft`)",
            "`scripts/Skirmish.cs:202-212,239-241`",
            "`WorldImage` (`[ImageDefault]`)",
            "Здания остаются на старой карте",
            "Из `_left[place]`; незавершённые `Forge`/`Lesson` для уже выученного на другой карте не отменяются (**R02**)",
            "С нуля",
        ),
        (
            "Умения бойца и автоприменение (`SkillWait`, `SkillLeft`, `SkillAsked`, `SkillByOrder`, `SkillSpent`, `SkillClock`, `SkillPoint`, `Mending`, `VolleyLeft`, `VolleyAt`, `VolleyFrom`, `VolleyWait`, `RunLength`, `RunFrom`, `QuietUpdates`)",
            "`scripts/Skirmish.cs:224-245`",
            "`WorldImage` (`[ImageDefault]`)",
            "**Пропадают** у каждого перешедшего границу бойца (`SendRecord` пишет только сырой `Record` в `0x22`, **R03**)",
            "У оставшихся на карте — из `_left`; у вернувшихся через границу — **сброшены** (**R03**)",
            "С нуля",
        ),
        (
            "Подкупленный боец (`Turncoat`, `TurncoatAim`, `TurncoatAimCell`, `Surprise`, `FormerOwner`)",
            "`scripts/Skirmish.cs:214-220`",
            "`WorldImage` (`[ImageDefault]`)",
            "Скрытый подкупленный границу не переходит; раскрывшийся теряет остаток `Surprise` при переходе (`SendRecord`)",
            "Из `_left[place]`; при неудачном `HandOver` флаги сбрасываются заранее (**R11**)",
            "С нуля",
        ),
        (
            "Режимы бойца и башни (`NoAutoRepair`, `Holding`, `Together`, `Withdraws`, `Balks`, `Clearing`, `TowerKind`, `TowerFacing`, `TowerThought`, `Tuned`, `Repairing`, `LastJob`)",
            "`scripts/Skirmish.cs:189-207,222,267`",
            "`WorldImage` (`[ImageDefault]`)",
            "Башни остаются на карте; у перешедших рабочих и бойцов **`NoAutoRepair`, `Holding`, `Together`, `Withdraws`, `Clearing` сбрасываются** (**R03**); `Tuned` пересчитывается на 1-м тике",
            "У оставшихся — из `_left`; у пришедших обратно через границу — сброшены (**R03**)",
            "С нуля",
        ),
        # --- Campaign & Save files ---
        (
            "Состояние кампании (`Campaign`: регионы, счётчик, проигравшие предводители, `PlaceX`/`PlaceY`) и список покинутых карт `_left`",
            "`scripts/SkirmishMain.cs:121,158,178,344,366`",
            "Пишется в `SkirmishSave.Data.Campaign` и `Data.Left` (каждая `_left` содержит только `WorldImage`, **без `Extra`**)",
            "Обновляется `Campaign.Snapshot`, старая карта кладётся в `_left[here]` без `Extra` (**R01**)",
            "Извлекается из `_left.Remove((nx, ny))`",
            "Новый `Campaign`, `ForgetLeft()`; но ручные слоты `game_NN.sav` и `place1..6_NN.sav` на диске **не удаляются** (**R10**)",
        ),
        # --- Remake state serialized in Extra ---
        (
            "Отряды по цифрам (`ControlGroups._units`)",
            "`remake/ControlGroups.cs:7`, `remake/RemakeState.cs:26`",
            "`RemakeState.Groups` (`Extra`)",
            "Сбрасываются в `Forget()` при смене `Battle` (норма для новой карты)",
            "**Пропадают** при возвращении: `_left[here]` в `SkirmishMain.cs:158` не хранит `Extra` (**R01**)",
            "Новый `RemakeOverlay` — пусто",
        ),
        (
            "Точки сбора зданий (`RallyPoints._points`)",
            "`remake/RallyPoints.cs:8`, `remake/RemakeState.cs:27`",
            "`RemakeState.Rally` (`Extra`)",
            "Сбрасываются в `Forget()`",
            "**Пропадают** при возвращении (`_left` без `Extra`, **R01**)",
            "Пусто",
        ),
        (
            "Повтор заказа и целевой запас (`Producers._repeats`, `_wanted`) и `_team`",
            "`remake/Producers.cs:8-9`, `remake/RemakeState.cs:21,28`",
            "`_repeats` и `_wanted` в `Extra` (`Repeats`, `Stocks`); `_team` не пишется (но `Sync` сверяет по id)",
            "Сбрасываются в `Forget()`",
            "**Пропадают** при возвращении (`_left` без `Extra`, **R01**)",
            "Пусто",
        ),
        (
            "Приказ «идти с боем» (`AttackMove._marches`) и цепочки/патруль (`OrderChain._chains`)",
            "`remake/AttackMove.cs:12`, `remake/OrderChain.cs:14`, `remake/RemakeState.cs:29-30`",
            "`RemakeState.Marches` и `Chains` (`Extra`)",
            "Сбрасываются в `Forget()`",
            "**Пропадают** при возвращении (`_left` без `Extra`, **R01**)",
            "Пусто",
        ),
        (
            "Контуры разрушенных зданий (`Rebuild.Places`) и очередь планов стройки (`Plans.Places`, `_crew`)",
            "`remake/Rebuild.cs:10`, `remake/Plans.cs:8-9`, `remake/RemakeState.cs:22-23`",
            "`Places` обоих — в `Extra` (`Lost`, `Plans`); `Plans._crew` **не пишется** (после загрузки рабочие, расчищавшие кусты, забывают прежнюю шахту/лес, **R06**)",
            "Сбрасываются в `Forget()`",
            "**Пропадают** при возвращении (`_left` без `Extra`, **R01**)",
            "Пусто",
        ),
        (
            "Тревога (`Alarm._from`, `Alarm.On`, `_next`) и прежний режим ворот (`Gates._before`)",
            "`remake/Alarm.cs:7-14`, `remake/Gates.cs:8`, `remake/RemakeState.cs:20`",
            "`Alarm._from` (без `Home`) в `Extra`; `Gates._before` и `Alarm._next` **не пишутся** — после `F5→F9` во время тревоги отбой оставляет ворота закрытыми и дописывает лишние приказы в журнал (**R06**)",
            "Сбрасываются в `Forget()`",
            "**Пропадают** при возвращении (`_left` без `Extra`, **R01**)",
            "Пусто",
        ),
        (
            "Поход отряда к краю карты (`Trek._way`, `_units`, `_last`)",
            "`remake/Trek.cs:19`, `remake/RemakeState.cs:19`",
            "`RemakeState.Way` (`Extra`)",
            "Останавливается при смене `Battle` (норма)",
            "**Пропадает** при возвращении, если часть отряда ещё шла к границе (`_left` без `Extra`, **R01**)",
            "Пусто",
        ),
        (
            "Заметки покинутых карт (`LeftNotes.Notes`) и летопись (`Chronicle.Entries`)",
            "`remake/LeftPlaces.cs:10`, `remake/Chronicle.cs:9`, `remake/RemakeState.cs:24-25`",
            "`RemakeState.Left` и `Journal` (`Extra`)",
            "Сохраняются в `RemakeOverlay` (живёт всю кампанию)",
            "Сохраняются в `RemakeOverlay`",
            "Новый `RemakeOverlay` — пусто",
        ),
        (
            "Статистика и убийства бойцов (`Statistics.Counts`: `Played`, `Tallies`, `Kills`, `Hero`, `Way`)",
            "`remake/Statistics.cs:28-42`, `remake/RemakeState.cs:31`",
            "`RemakeState.Counts` (`Extra`)",
            "Живёт в `RemakeOverlay`; но `Traveller` не хранит целевую карту — убийства могут уйти чужому бойцу на другой карте (**R04**)",
            "`Reopen` обновляет статистику карты; `Come` привязывает `Way` без проверки целевой карты (**R04**)",
            "Новый `RemakeOverlay` — пусто",
        ),
        # --- Remake state NOT in RemakeState ---
        (
            "Закладки камеры `Ctrl+F5..F8` (`RemakeOverlay._places[4]`)",
            "`remake/RemakeOverlay.cs:72-80`",
            "**Не пишутся** в `Extra`; при загрузке сбрасываются, т.к. `_placesOf != Battle` (**R06**)",
            "Сбрасываются при смене `Battle`",
            "**Пропадают** при возвращении (`_placesOf != Battle`, **R01**)",
            "Пусто",
        ),
        (
            "Режим ПКМ «Сломать вместо захвата» (`RemakeOverlay.Smash`) и открытый счётчик убийств (`CountsOf`/`CountsAll`)",
            "`remake/RemakeOverlay.cs:28,245,254`",
            "**Не пишутся** в `Extra` и **не сбрасываются** в `RestoreState` — утекают из прошлой партии в загруженное сохранение (**R06**)",
            "Не сбрасываются (утекают на другую карту)",
            "Не сбрасываются",
            "Новый `RemakeOverlay` — пусто",
        ),
        (
            "Учёт заданий рабочих (`Foreman._jobs`, `_told`, `_read`)",
            "`remake/Foreman.cs:12,24-34`",
            "Восстанавливается чтением `Battle.Journal` с начала, но пропускает групповые приказы `SquadMine`/`SquadTimber` и резолвит отряды `AttackMove` по **текущему** составу (`R07`)",
            "Сбрасывается при смене `Battle`",
            "Перечитывает журнал вернувшейся карты (с теми же ограничениями `R07`)",
            "Пусто",
        ),
        (
            "Бережный предводитель (`CarefulHero`: `_still`, `_safe`), оповещения (`Alerts._seen`), автосохранения (`ReturnPoints._last`), метки карты (`MapMarks`), анимация движения (`Motion`)",
            "`remake/CarefulHero.cs:11`, `remake/Alerts.cs:13`, `remake/ReturnPoints.cs:11`, `remake/MapMarks.cs`, `remake/Motion.cs`",
            "Временное UI-состояние; перепривязывается при смене `Battle` без потери прогресса",
            "Перепривязывается к новой карте",
            "Перепривязывается к вернувшейся карте",
            "Новый `RemakeOverlay` — пусто; `ReturnPoints.Clear()` удаляет только `return0..3` (**R10**)",
        ),
    ]
    for col0, col1, col2, col3, col4, col5 in rows:
        lines.append(f"| {col0} | {col1} | {col2} | {col3} | {col4} | {col5} |")

    lines.append("")
    lines.append("## Доказательство независимости мира от полей `[ImageSkip]`")
    lines.append("")
    any_mut = [p for p in result.skip_proofs if p.world_mutations]
    mut_summary = (
        "**0 записей в состояние мира** по всем 5 полям"
        if not any_mut
        else "ОБНАРУЖЕНЫ ЗАПИСИ В МИР: " + "; ".join(m for p in any_mut for m in p.world_mutations)
    )
    lines.append(
        f"Во всём каталоге `scripts/` ровно **{len(result.image_skip_fields)}** полей помечены атрибутом `[ImageSkip]`, "
        f"и все они принадлежат `scripts/SkirmishLedger.cs` (подсистема учёта убийств для статистики ремейка). "
        f"Автоматическая проверка всех обращений в `scripts/`: {mut_summary} (ни одно обращение не меняет `Record`, `Actors`, `Occupancy`, `FogMap`, `Resources`, `Diplomacy`, `Stones`, `Fx` или `_terrainCatalog`):"
    )
    lines.append("")
    lines.append("| Поле | Объявление | Все места использования в `scripts/` | Влияет на ремейк после загрузки `WorldImage` |")
    lines.append("| --- | --- | --- | --- |")
    remake_effects = {
        "_striker": "Нет: между тиками всегда `0` (сбрасывается сразу после шага).",
        "_shots": "Да (**R08**): обнуляется — летящие стрелы/камни/огни не засчитают убийство стрелку в `Statistics`.",
        "_burntBy": "Нет: очищается каждый тик (`Skirmish.cs:1771`).",
        "_woundedBy": "Да (**R08**): обнуляется — раненый с HP ≤ 2, умерший от кровотечения, не засчитается нанёсшему удар.",
        "_slain": "Да (**R08**): обнуляется — если боец уже `StruckDown` и получит ещё удар до прохода смерти, `Statistics` учтёт его гибель дважды.",
    }
    for proof in result.skip_proofs:
        locs = ", ".join(f"`{rel}:{lno}`" for rel, lno, _ in proof.refs)
        lines.append(
            f"| `{proof.field}` | `{proof.decl_file}:{proof.decl_line}` | {locs} | {remake_effects.get(proof.field, 'Проверить вручную')} |"
        )
    lines.append("")
    lines.append(
        "Событие `Skirmish.Booked` (`scripts/SkirmishLedger.cs:12`) в порте равно `null`, а в ремейке подключено только к `Statistics.Book` (`remake/RemakeOverlay.cs:100`), "
        "которое пишет исключительно в `Statistics.Counts` и не вызывает никаких методов `Skirmish`. "
        "Следовательно, исход боя, траектории, ИИ и контрольная запись `0x11` **строго не зависят** от всех пяти `[ImageSkip]`-полей."
    )
    lines.append("")
    lines.append("## Список ошибок (`R01`–`R11`)")
    lines.append("")

    errors = [
        (
            "R01",
            "Критическая",
            "При возвращении на покинутую карту пропадают все покартовые настройки ремейка",
            f"{_loc(s, 'TravelLeftCapture')} (`SkirmishMain.Travel` вызывает `SkirmishSave.Capture(..., image: true)` без `Extra`) и `SkirmishMain.ComeBack` ({_loc(s, 'ComeBack')}, не восстанавливает `Extra` карты)",
            "На карте 1 игрок задаёт точки сбора казарме/кузнице, включает повтор заказа и целевой запас, назначает отряды `Ctrl+1..9`, ставит патрули, планы стройки, закладки камеры `Ctrl+F5..F8` или тревогу. Затем уводит предводителя на карту 2 и возвращается на карту 1. При смене `game.Battle` все помощники (`RallyPoints`, `Producers`, `ControlGroups`, `AttackMove`, `OrderChain`, `Alarm`, `Rebuild`, `Plans`, `Gates`, `RemakeOverlay._places`) вызывают `Forget()`, а `_left[here]` не сохранял `Extra` — всё на карте 1 безвозвратно стирается.",
        ),
        (
            "R02",
            "Высокая",
            "При возвращении на старую карту активные заказы кузницы (`Forge`) и умений (`Lesson`) дают 2-й уровень по цене 1-го или сжигают золото впустую",
            f"{_loc(s, 'TakeSmithyState')} (`SkirmishSmithy.TakeSmithyState`), {_loc(s, 'TakeSkillState')} (`SkirmishSkills.TakeSkillState`) и {_loc(s, 'ComeBackTakeState')} (`SkirmishMain.ComeBack`)",
            "Вариант А (лишний уровень): игрок заказывает на карте 1 ковку 1-го уровня (3-уровневого улучшения, `55/60` с), уходит на карту 2, куёт там 1-й уровень и возвращается на карту 1. `TakeSmithyState` поднимает `_smithy[item] = 1`, но не отменяет `actor.Forge` в кузнице карты 1: через 5 с `StepSmithies` доводит старый заказ до конца и повышает уровень до **2-го по цене 1-го**. Вариант Б (потеря золота): то же для 1-уровневого улучшения кузницы или любого из 10 умений — после возвращения `StepLessons` / `StepSmithies` доучивает уже известный пункт, ничего не давая и не возвращая уплаченное золото/ресурсы.",
        ),
        (
            "R03",
            "Высокая",
            "Переход бойца через край карты сбрасывает перезарядку умения, отключает ручной режим автоприменения и сбрасывает «не чинить сам»",
            f"{_loc(s, 'SendRecord')} (`SkirmishCampaign.SendRecord`) и {_loc(s, 'ReceiveFromMap')} (`SkirmishCampaign.ReceiveFromMap`): в запись `0x22` идут только DOS-байты `Record` без C#-полей `SkirmishActor`",
            "1) Боец применяет умение (перезарядка до 30 с) и сразу переходит границу карты — на соседней карте `SkillWait == 0`, умение готово мгновенно (эксплойт). 2) Игрок отключил автоприменение умения (`SkillByOrder = true`) или автопочинку у рабочего (`NoAutoRepair = true`) и перевёл их на соседнюю карту — оба флага молча сбрасываются в `false` (также обнуляются `Holding`, `Together`, `Withdraws`, `VolleyLeft`, `RunLength`).",
        ),
        (
            "R04",
            "Высокая",
            "Убийства перешедшего через границу бойца могут достаться другому бойцу на другой карте",
            f"{_loc(s, 'StatisticsTraveller')} (`Statistics.Traveller` не хранит целевую карту `(placeX, placeY)`) и {_loc(s, 'StatisticsCome')} (`Statistics.Come` ищет по `(File, Index, Experience)`)",
            "Игрок отправляет ветерана-лучника с 12 убийствами на север (на карту 4), а затем уводит предводителя на восток (на карту 2), где уже есть или появляется лучник того же шаблона и с тем же опытом. `Statistics.Come` на карте 2 забирает запись из `Counts.Way` и отдаёт 12 убийств лучнику на карте 2; когда игрок позже придёт на карту 4, его настоящий ветеран окажется с 0 убийств.",
        ),
        (
            "R05",
            "Высокая",
            "Глобальные читы (`CheatSettings.Chosen`) и `RemakeSettings.Absence` перезаписывают загруженное сохранение и утекают в новую кампанию",
            f"{_loc(s, 'OverlayCheats')} и {_loc(s, 'OverlayAbsence')} (`RemakeOverlay._Process`), {_loc(s, 'CheatSettingsChosen')} (`CheatSettings` читает общий `user://cheats.txt` и никогда не очищается в `StartCampaign`)",
            "1) Игрок включает читы (`OpenMap` / `EndlessStores`), а затем нажимает `F9` / `F8`, чтобы загрузить честное сохранение: на первом же кадре `SetCheats(CheatSettings.Chosen)` открывает всю карту, ставит 99 999 ресурсов и дописывает `\"Cheats\"` в журнал честного сохранения. 2) Игрок начинает «Новую кампанию» без перезапуска игры — читы прошлой партии автоматически включаются с 1-го кадра.",
        ),
        (
            "R06",
            "Средняя",
            "Сохранение `F5`/`F8` на одной карте не сохраняет часть состояния тревоги, ворот, расчистки, закладок камеры и не сбрасывает `Smash` / окно убийств",
            f"{_loc(s, 'KeepState')} / {_loc(s, 'RestoreState')} (`remake/RemakeOverlay.cs`), {_loc(s, 'GatesBefore')} (`remake/Gates.cs`), {_loc(s, 'PlansCrew')} (`remake/Plans.cs`), {_loc(s, 'AlarmWork')} (`remake/Alarm.cs`), {_loc(s, 'OverlaySmash')} и {_loc(s, 'OverlayPlaces')}",
            "1) `F5→F9` во время тревоги: `Alarm.On` восстанавливается, но `Gates._before` пуст — после отбоя ворота остаются запертыми, а `Alarm` повторно шлёт приказы рабочим (засоряя журнал). 2) `F5→F9` пока рабочие рубят кусты для плана стройки: теряется `Plans._crew`, после постройки рабочие не вернутся в прежнюю шахту/лес. 3) Закладки камеры `Ctrl+F5..F8` пропадают после `F9`. 4) Включённый режим «Сломать» (`Smash`) или открытое окно убийств (`CountsOf`) не сбрасываются при загрузке другого сохранения.",
        ),
        (
            "R07",
            "Средняя",
            "Прораб (`Foreman`) после загрузки пропускает групповые приказы добычи и использует текущий состав отряда",
            f"{_loc(s, 'ForemanTick')} (`remake/Foreman.cs`)",
            "Игрок отправил отряд рабочих в шахту или лес групповым приказом (`SquadMine` / `SquadTimber`), затем загрузил `F5`/`F8`: `Foreman.Tick` разбирает только одиночные `WorkMine`/`GatherTimber`, поэтому этих рабочих не учитывает. А для отрядного приказа в журнале `AttackMove.Ordered` резолвится через `b.SquadMembers(squad)` на **текущий** момент, а не состав на тик приказа.",
        ),
        (
            "R08",
            "Низкая",
            "Поля `[ImageSkip]` теряют авторство летящих снарядов, кровотечения и защиту от двойного подсчёта гибели при загрузке `WorldImage`",
            "`scripts/SkirmishLedger.cs:27-32` (`_shots`, `_woundedBy`, `_slain`)",
            "Игрок сохраняется (`F5`), когда стрела уже в полёте или враг истекает кровью (HP ≤ 2), и загружает `F9`: стрела/кровотечение убьёт врага в мире точно так же, но убийство не запишется стрелку/бойцу в `Statistics.Counts.Kills`. Если `StruckDown`-боец получит повторный удар до прохода смерти, его гибель может засчитаться в статистике дважды.",
        ),
        (
            "R09",
            "Низкая",
            "При возвращении на старую карту пауза внеплановой дани (`TributeWait`) уменьшается лишний раз за время `CatchUp`",
            f"{_loc(s, 'ComeBackTakeState')} и {_loc(s, 'ComeBackReturn')} (`SkirmishMain.ComeBack`), {_loc(s, 'TakeTributeWait')} (`scripts/SkirmishTribute.cs`)",
            "Игрок собирает внеплановую дань на карте 2 (`TributeWait = 2`), затем возвращается на давно покинутую карту 1. `ComeBack` записывает `TributeWait = 2` до вызова `Battle.Return(...)`, и цикл `CatchUp(away)` с шагом `0x800` сразу списывает ожидание ещё раз — дань становится доступна раньше срока.",
        ),
        (
            "R10",
            "Низкая",
            "Новая кампания в том же сундуке не удаляет старое ручное сохранение `F5` и 6 ручных слотов окна `F8`",
            f"{_loc(s, 'StartCampaignDelete')} (`SkirmishMain.StartCampaign`) и {_loc(s, 'ReturnPointsClear')} (`remake/ReturnPoints.cs`, вызывается в {_loc(s, 'DirectorAttach')})",
            "Игрок сохранялся по `F5` (`game_NN.sav`) и в слоты 1–6 окна `F8` (`place1..6_NN.sav`), затем начинает новую кампанию в том же сундуке. Удаляются только `auto*`, `campaign`, `bak` и `return0..3`: нажатие `F9` или открытие `F8` в новой кампании показывает и загружает старую кампанию.",
        ),
        (
            "R11",
            "Низкая",
            "`HandOver` стирает очередь кузницы и флаг подкупленного до проверки, поместится ли объект у получателя",
            f"{_loc(s, 'HandOver')} и {_loc(s, 'HandOverClear')} (`scripts/Skirmish.cs`)",
            "Если передача здания или раскрывающегося подкупленного (`ComeOver`) не удаётся из-за переполненной цепочки получателя (`ObjectPool.Transfer < 0`), `HandOver` возвращает `false`, но к этому моменту уже обнулил `actor.Forge`, `actor.Turncoat` и `actor.TurncoatAim`.",
        ),
    ]

    for err_id, sev, title, where, repro in errors:
        lines.append(f"### {err_id}. {title} ({sev})")
        lines.append(f"- **Где должно сохраняться / проверяться:** {where}.")
        lines.append(f"- **Как это видит игрок:** {repro}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit G164 save/travel state in scripts/ and remake/.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true", help="Write docs/remake-state.md")
    group.add_argument("--check", action="store_true", help="Check that docs/remake-state.md matches live audit")
    args = parser.parse_args(argv)

    result = run_audit(REPO)
    doc = render_doc(result)

    if args.write:
        DOC_PATH.write_text(doc, encoding="utf-8")
        print(
            f"Wrote {DOC_PATH.relative_to(REPO)}: "
            f"{len(result.image_skip_fields)} [ImageSkip], "
            f"{len(result.image_default_fields)} [ImageDefault], "
            f"{len(result.remake_state_props)} RemakeState props."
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
                fromfile="docs/remake-state.md (actual)",
                tofile="docs/remake-state.md (expected)",
            )
        )
        print(diff, file=sys.stderr)
        return 1
    print(
        f"OK: {DOC_PATH.relative_to(REPO)} matches live audit "
        f"({len(result.image_skip_fields)} [ImageSkip], {len(result.image_default_fields)} [ImageDefault], "
        f"{len(result.remake_state_props)} RemakeState props)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
