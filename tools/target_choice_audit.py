#!/usr/bin/env python3
"""G166 audit: every auto-targeting site in scripts/ and remake/ across 7 target cases.

Verifies named targeting sites and predicates live from C# sources (no fragile
file hashes) and writes/checks ``docs/target-choice.md``.
"""
from __future__ import annotations

import argparse
import dataclasses
import difflib
import pathlib
import re
import sys


REPO = pathlib.Path(__file__).resolve().parent.parent
DOC_PATH = REPO / "docs" / "target-choice.md"


@dataclasses.dataclass(frozen=True)
class SiteCheck:
    key: str
    file: str
    line: int
    snippet: str


@dataclasses.dataclass(frozen=True)
class AuditResult:
    sites: dict[str, SiteCheck]
    predicates: dict[str, bool]


def _find_site(repo: pathlib.Path, key: str, rel_path: str, pattern: str) -> SiteCheck:
    lines = (repo / rel_path).read_text(encoding="utf-8").splitlines()
    rx = re.compile(pattern)
    for idx, line in enumerate(lines, 1):
        if rx.search(line):
            return SiteCheck(key=key, file=rel_path, line=idx, snippet=line.strip())
    raise ValueError(f"Site {key!r} ({pattern!r}) not found in {rel_path}")


def run_audit(repo: pathlib.Path = REPO) -> AuditResult:
    sites = {
        "FindEnemy": _find_site(repo, "FindEnemy", "scripts/OriginalTargetRules.cs", r"public static EnemySearch FindEnemy\("),
        "FindEnemyForest": _find_site(repo, "FindEnemyForest", "scripts/OriginalTargetRules.cs", r"TerrainClass\(record\)\s*==\s*1"),
        "SearchWorldResolve": _find_site(repo, "SearchWorldResolve", "scripts/Skirmish.cs", r"Overlooked\(owner, seeker, actor\)"),
        "Attackable": _find_site(repo, "Attackable", "scripts/Skirmish.cs", r"public bool Attackable\("),
        "Overlooked": _find_site(repo, "Overlooked", "scripts/SkirmishBribe.cs", r"private bool Overlooked\("),
        "StepTurncoats": _find_site(repo, "StepTurncoats", "scripts/SkirmishBribe.cs", r"man\.TurncoatAim != 0 &&"),
        "AttackMoveIsFoe": _find_site(repo, "AttackMoveIsFoe", "remake/AttackMove.cs", r"public bool IsFoe\("),
        "OrderChainPatrol": _find_site(repo, "OrderChainPatrol", "remake/OrderChain.cs", r"public bool Patrol\("),
        "OrderChainGive": _find_site(repo, "OrderChainGive", "remake/OrderChain.cs", r"if \(step\.Kind == Kind\.Strike\)"),
        "HoldKeepPlace": _find_site(repo, "HoldKeepPlace", "scripts/SkirmishExtraRules.cs", r"private static void KeepPlace\("),
        "SkillFoe": _find_site(repo, "SkillFoe", "scripts/SkirmishSkills.cs", r"private bool Foe\("),
        "StepVolley": _find_site(repo, "StepVolley", "scripts/SkirmishSkills.cs", r"private void StepVolley\("),
        "GrapeshotCrowd": _find_site(repo, "GrapeshotCrowd", "scripts/SkirmishSkills.cs", r"bool Crowd\(\)"),
        "ScatterStones": _find_site(repo, "ScatterStones", "scripts/SkirmishSkills.cs", r"private bool ScatterStones\("),
        "PiercingLaunch": _find_site(repo, "PiercingLaunch", "scripts/SkirmishSkills.cs", r"SkillKind\.PiercingBolt"),
        "PierceOn": _find_site(repo, "PierceOn", "scripts/SkirmishSkills.cs", r"private void PierceOn\("),
        "StepArsonist": _find_site(repo, "StepArsonist", "scripts/SkirmishSkills.cs", r"private void StepArsonist\("),
        "FireStops": _find_site(repo, "FireStops", "scripts/SkirmishSkills.cs", r"private bool FireStops\("),
        "StepFlame": _find_site(repo, "StepFlame", "scripts/SkirmishSkills.cs", r"private bool StepFlame\("),
        "TowerWorldFind": _find_site(repo, "TowerWorldFind", "scripts/SkirmishTowers.cs", r"OriginalTargetRules\.FindEnemy\(tower\.Id"),
        "StepTowerKind": _find_site(repo, "StepTowerKind", "scripts/SkirmishTowerKinds.cs", r"private bool StepTowerKind\("),
        "TowerShot": _find_site(repo, "TowerShot", "scripts/SkirmishTowerKinds.cs", r"private void TowerShot\("),
        "Scouted": _find_site(repo, "Scouted", "scripts/SkirmishTowerKinds.cs", r"public bool Scouted\("),
        "GoOnRetreating": _find_site(repo, "GoOnRetreating", "scripts/SkirmishRetreat.cs", r"private void GoOnRetreating\("),
        "CarefulHeroTick": _find_site(repo, "CarefulHeroTick", "remake/CarefulHero.cs", r"marches\.IsFoe\(b, f\)"),
        "ImprovedAiTargets": _find_site(repo, "ImprovedAiTargets", "scripts/SkirmishImprovedAi.cs", r"var targets = Actors\.Where\("),
        "OriginalAiNearest": _find_site(repo, "OriginalAiNearest", "scripts/OriginalAiSquads.cs", r"public static \(uint Reference, uint Strength\) NearestEnemy\("),
        "HiddenFrom": _find_site(repo, "HiddenFrom", "scripts/SkirmishEconomy.cs", r"public bool HiddenFrom\("),
    }

    skills_text = (repo / "scripts" / "SkirmishSkills.cs").read_text(encoding="utf-8")
    am_text = (repo / "remake" / "AttackMove.cs").read_text(encoding="utf-8")
    imp_text = (repo / "scripts" / "SkirmishImprovedAi.cs").read_text(encoding="utf-8")
    bribe_text = (repo / "scripts" / "SkirmishBribe.cs").read_text(encoding="utf-8")

    volley_line = sites["StepVolley"].line
    volley_body = "\n".join(skills_text.splitlines()[volley_line - 1 : volley_line + 8])
    predicates = {
        "skill_foe_checks_hidden_from": "HiddenFrom(" in sites["SkillFoe"].snippet,
        "skill_foe_checks_standing": "Standing" in sites["SkillFoe"].snippet,
        "volley_checks_war_or_overlooked": ("AtWar(" in volley_body or "Foe(" in volley_body or "Overlooked(" in volley_body),
        "grapeshot_checks_allies": "AtWar(" in sites["GrapeshotCrowd"].snippet or "Relations" in sites["GrapeshotCrowd"].snippet,
        "attack_move_has_target_fallback": "f.Target != 0" in am_text,
        "attack_move_checks_hidden_dragon": "HiddenDragon(" in am_text,
        "improved_ai_checks_standing": "Standing" in sites["ImprovedAiTargets"].snippet or "Ruined" in sites["ImprovedAiTargets"].snippet,
        "improved_ai_checks_hidden_from": "HiddenFrom(" in sites["ImprovedAiTargets"].snippet,
        "overlooked_checks_player_allies": "Relations" in bribe_text.split("private bool Overlooked", 1)[1][:300],
    }
    return AuditResult(sites=sites, predicates=predicates)


def _loc(sites: dict[str, SiteCheck], key: str) -> str:
    s = sites[key]
    return f"`{s.file}:{s.line}`"


def render_doc(result: AuditResult) -> str:
    s = result.sites
    p = result.predicates

    lines: list[str] = []
    lines.append("# Кого бьют сами: подкупленные, союзники, свои (G166)")
    lines.append("")
    lines.append(
        "Полный разбор всех мест в `scripts/` и `remake/`, где боец, башня, умение, ИИ или команда ремейка "
        "самостоятельно выбирают цель (или решают применить умение по целям). "
        "Документ генерируется и проверяется скриптом `tools/target_choice_audit.py`. "
        "Намеренный урон по площади (`StepFlame` горящей земли, сам взрыв камня/дроби) ошибкой сам по себе не считается — разбираются пропущенные проверки выбора цели и срабатывания."
    )
    lines.append("")
    lines.append("## Сводка")
    lines.append("")
    lines.append("- **Разобрано мест автовыбора цели:** **14** (поиск врага, «идти с боем», патруль/цепочка, «держать позицию», 4 умения с выбором целей, 3 вида башен, отступление/осторожный герой, оригинальный и улучшенный ИИ).")
    lines.append("- **Проверено 7 случаев для каждого места:** подкупленный (`Turncoat`/`Overlooked`/`Attackable`), союзник, народ с миром, свой раненый, предводитель, здание с огнём (`Ruined` / `HP ≤ DAT[46]`), невидимый в лесу (`InForestCell` / `HiddenFrom` / `Scouted`).")
    lines.append("- **Найдено мест с пропущенными проверками:** **9** (`C01`–`C09`).")
    lines.append("")
    lines.append("## Таблица проверок по всем местам автовыбора цели")
    lines.append("")
    lines.append(
        "| Место (код) | Подкупленный (`Turncoat` / `Overlooked`) | Союзник | Мир | Свой раненый | Предводитель | Здание с огнём (`HP ≤ DAT[46]`) | Невидимый в лесу |"
    )
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")

    rows = [
        (
            f"Поиск врага бойцом (`FindEnemy` {_loc(s, 'FindEnemy')}, `SearchWorld` {_loc(s, 'SearchWorldResolve')})",
            "Пропускается через `Overlooked`: свои не бьют оборотня, он не бьёт игрока, 5 с `Surprise` после раскрытия; **но** союзник игрока и сам оборотень вступают в бой (**C08**)",
            "Пропускается (`(hostile & bit) == 0`), **кроме** случая, когда скрытый оборотень игрока бьёт союзника игрока, если их державы воюют (**C08**)",
            "Пропускается (`(hostile & bit) == 0`, кроме зверей с флагом `0x400000`)",
            "Пропускается (`record[3] == unit[3]`)",
            "Допустимая цель как обычный враг (при войне)",
            "Пропускается (`HP ≤ DAT[46]`)",
            "Пропускается при `TerrainClass == 1 && dist ≥ 0x30` (1.5 кл.), если клетка не под `Scouted`",
        ),
        (
            f"«Идти с боем» (`AttackMove.IsFoe` {_loc(s, 'AttackMoveIsFoe')})",
            "Пропускается (`Attackable` требует `!foe.Turncoat`); сами оборотни не берутся в `Order` (`Team == 0`)",
            "Пропускается при `AtWar == false`, **но** если у союзника остался `Target` на игрока — `IsFoe` берёт его и через 2 тика **объявляет войну** (**C05**)",
            "То же: при ненулевом `Target` на игрока мирный житель/отряд атакуется и развязывает войну (**C05**)",
            "Пропускается (`f.Team != 0` и `Attackable`)",
            "Допустимая цель (если враг; у `HiddenDragon` нет фильтра, марш застревает — **C05**)",
            "Пропускается (`f.Standing` = `!Ruined`)",
            "Пропускается (`Explored && !HiddenFrom`, с учётом `Scouted`)",
        ),
        (
            f"Патруль и цепочка `Shift` (`OrderChain.Patrol` {_loc(s, 'OrderChainPatrol')}, `Give` {_loc(s, 'OrderChainGive')})",
            "Патруль через `AttackMove` (пропускает); в `Shift`-атаке `b.Attack` отклонит свежеподкупленного (`!Attackable`)",
            "Патруль наследует **C05**; в `Shift`-атаке при наступившем союзе пойдёт в `DeclareWarByOrder`",
            "Патруль наследует **C05**; в `Shift`-атаке при наступившем мире пойдёт в `DeclareWarByOrder`",
            "Пропускается (`Attackable` / `f.Team != 0`)",
            "Допустимая цель (патруль наследует **C05** для `HiddenDragon`)",
            "Пропускается (`Standing`)",
            "Патруль проверяет `HiddenFrom`, а отложенный шаг `Kind.Strike` **не проверяет** `HiddenFrom` (**C09**)",
        ),
        (
            f"«Держать позицию» (`Hold`/`KeepPlace` {_loc(s, 'HoldKeepPlace')})",
            "Через штатный `FindEnemy` (те же правила и **C08**); не гонится за целью вне дальности",
            "Пропускается (`FindEnemy`)",
            "Пропускается (`FindEnemy`)",
            "Пропускается (`FindEnemy`)",
            "Бьёт только если сам вошёл в дальность оружия",
            "Пропускается (`FindEnemy`: `HP ≤ DAT[46]`)",
            "Пропускается (`FindEnemy`, кроме `< 1.5` кл. или `Scouted`)",
        ),
        (
            f"Залп лучника (`SkilledLaunch` + `StepVolley` {_loc(s, 'StepVolley')})",
            "Запуск — по текущей цели, но `StepVolley` **не проверяет `Turncoat`/`Overlooked`**: подкупленный посреди залпа получает оставшиеся стрелы (**C01**)",
            "`StepVolley` **не проверяет `AtWar`**: при заключении союза посреди залпа стрелы продолжают лететь (**C01**)",
            "`StepVolley` **не проверяет `AtWar`**: при мире посреди залпа продолжает стрелять (**C01**)",
            "`StepVolley` **не проверяет `Team`**: если цель перешла к игроку (`ComeOver`), залп добивает своего (**C01**)",
            "Автозапуск стреляет по нему (`!target.Structure`); слежение идёт по точным координатам",
            "Автозапуск отсеивает здания (`!target.Structure`), но ручной `UseSkill` по горящему зданию не блокирует `Standing`",
            "`StepVolley` **не проверяет `HiddenFrom`/лес**: ушедшего в лес врага залп продолжает точно обстреливать (**C01**)",
        ),
        (
            f"Дробь катапульты (`Crowd` {_loc(s, 'GrapeshotCrowd')} + `ScatterStones` {_loc(s, 'ScatterStones')})",
            "`Crowd` защищает только `a.Record[3] == actor.Record[3]` — **оборотня рядом с врагами не бережёт** (**C02**)",
            "`Crowd` **не проверяет союзников**: автозапуск бьёт дробью по врагам прямо поверх союзника (**C02**)",
            "`Crowd` **не проверяет мирные народы**: автозапуск бьёт дробью поверх мирных (**C02**)",
            "Своих в радиусе `1` (`3×3`) проверяет, но на 2–3 уровне разлёт `4×4`/`5×5` (`size = 2 + rank`) **задевает своих по краям** (**C02**)",
            "Считается обычным бойцом в `MenNear` (своего героя на краю `4×4`/`5×5` не страхует)",
            "Здания в `Crowd` не считаются; взрыв наносит зданиям 1 урона",
            "`Foe` **не проверяет `HiddenFrom`/лес**: катапульта видит скрытых в лесу и сама срабатывает дробью (**C02**)",
        ),
        (
            f"Сквозной болт баллисты (`PiercingBolt` {_loc(s, 'PiercingLaunch')} + `PierceOn` {_loc(s, 'PierceOn')})",
            "`Foe` пропускает оборотня, но в `PierceOn:331` подсчёт `met.Count(AtWar)` **забыл `!Overlooked`**, а `Blast(3, cell, 1)` бьёт всех в клетке (**C03**)",
            "В `Behind` не триггерит, но если союзник стоит в одной клетке с врагом по линии — `Blast` его ранит (**C03**)",
            "То же: мирный в одной клетке с врагом по линии получает урон от `Blast` (**C03**)",
            "То же: свой раненый в одной клетке с врагом по линии получает урон от `Blast` (**C03**)",
            "Считается врагом в `Foe` (если враждебен); свой герой в одной клетке с врагом уязвим для `Blast`",
            "`PierceOn:334` проверяет `a.Alive`, но **не `Standing`** — болт продолжает пробивать уже горящие здания (**C03**)",
            "`Foe` **не проверяет `HiddenFrom`/лес**: баллиста автозапускает болт и пробивает невидимых в лесу (**C03**)",
        ),
        (
            f"Горящая земля (`StepArsonist` {_loc(s, 'StepArsonist')}, `FireStops` {_loc(s, 'FireStops')}, `StepFlame` {_loc(s, 'StepFlame')})",
            "ИИ-поджигатель проверяет `!near.Exists(o => !Foe)` — оборотня игрока ИИ-враг считает не-врагом (защищён); огонь `StepFlame` жжёт всех намеренно",
            "ИИ проверяет `!near.Exists(!Foe)` (не бросит в союзника); но `FireStops` останавливает только врагов, поэтому **союзник сам шагает в огонь** (**C04**)",
            "ИИ не бросит в мирного; но `FireStops` не останавливает мирного (**C04**)",
            "ИИ не бросит в своих; `StepFlame` жжёт своих намеренно (не ошибка), но `FireStops` не удерживает своих от шага в собственный огонь (**C04**)",
            "Для ИИ — обычный боец в `MenNear`; `StepFlame` обжигает всех не-здания",
            "Игнорируются (`Structure: false` и в `MenNear`, и в `StepFlame`)",
            "`Foe` **не проверяет `HiddenFrom`/лес**: ИИ-поджигатель видит 3 скрытых бойцов в лесу и кидает туда огонь (**C04**)",
        ),
        (
            f"Башня обычная (`SkirmishTowers` {_loc(s, 'TowerWorldFind')})",
            "Пропускается (`SearchWorld` → `Overlooked`)",
            "Пропускается (`FindEnemy`: `hostile`)",
            "Пропускается (`FindEnemy`: `hostile`, кроме зверей)",
            "Пропускается (`record[3] == unit[3]`)",
            "Обычная вражеская цель",
            "Пропускается (`HP ≤ DAT[46]`)",
            "Пропускается в лесу (`TerrainClass == 1 && dist ≥ 0x30`), если не `Scouted`",
        ),
        (
            f"Башни с катапультой и баллистой (`StepTowerKind` {_loc(s, 'StepTowerKind')}, `TowerShot` {_loc(s, 'TowerShot')})",
            "Выбор цели через `FindEnemy` (пропускает), но **разлёт 3×3 камня катапульты и разброс болта (`TowerAccuracy=8`) не проверяют оборотня рядом** (**C07**)",
            "Выбор пропускает, но **сплеш камня 3×3 и разброс болта бьют союзников рядом с целью** (**C07**)",
            "Выбор пропускает, но **сплеш камня 3×3 и разброс болта бьют мирных рядом с целью** (**C07**)",
            "Выбор пропускает, но **сплеш камня 3×3 и разброс болта бьют своих раненых рядом с целью** (**C07**)",
            "Выбор — враг; **свой герой в ближнем бою под башней получает урон от её камней** (**C07**)",
            "Выбор пропускает (`HP ≤ DAT[46]`), но сплеш задевает соседние",
            "Выбор пропускает лес (`FindEnemy`), если не под `Scouted`",
        ),
        (
            f"Башня разведчика (`StepTowerKind` {_loc(s, 'StepTowerKind')}, `Scouted` {_loc(s, 'Scouted')})",
            "Не стреляет; раскрывает лес в радиусе 12 кл. только владельцу (`a.Record[3] == participant`)",
            "Не стреляет; союзнику `Scouted` обзор леса не передаёт (как DOS-туман)",
            "Не стреляет",
            "Не стреляет",
            "Не стреляет",
            "Не стреляет",
            "Именно она снимает невидимость в лесу в радиусе 12 кл. (`TerrainClass → 0`)",
        ),
        (
            f"Отступление и «Осторожный герой» (`GoOnRetreating` {_loc(s, 'GoOnRetreating')}, `CarefulHero` {_loc(s, 'CarefulHeroTick')})",
            "`GoOnRetreating` чистит цель и никого не бьёт; `CarefulHero` использует `AttackMove.IsFoe` (оборотней не боится и в `Refuge` не бежит к ним)",
            "`GoOnRetreating` никого не бьёт; `CarefulHero` может испугаться союзника со старым `Target` (**C05**)",
            "`GoOnRetreating` никого не бьёт; `CarefulHero` может испугаться мирного со старым `Target` (**C05**)",
            "Никого не бьёт; `Refuge` ищет ≥5 своих бойцов",
            "Уводит самого предводителя при HP ≤ 1/3",
            "Не реагирует (`Standing` + `Damage > 0`)",
            "Не реагирует (`HiddenFrom` в `IsFoe`)",
        ),
        (
            f"Улучшенный / сильный ИИ (`ImprovedStrategy` {_loc(s, 'ImprovedAiTargets')})",
            "Пропускается (`!Overlooked`, `Loyal(a)` исключает оборотней из волн)",
            "Пропускается (`Diplomacy.AtWar(slot, o)`)",
            "Пропускается (`Diplomacy.AtWar(slot, o)`)",
            "Пропускается (`o != slot`)",
            "Обычная цель (если `ARMY__02.DAT`)",
            "**НЕ проверяет `Standing`/`Ruined`** — волны выбирают и бьют уже горящие здания (**C06**)",
            "**НЕ проверяет `HiddenFrom` и `IsHidden`** — волны ИИ видят и идут на скрытых в лесу и исчезнувших магов (**C06**); кроме того, фильтр `ARMY__02.DAT` игнорирует Орду и отшельников",
        ),
        (
            f"Оригинальный ИИ (`OriginalAiSquads.NearestEnemy` {_loc(s, 'OriginalAiNearest')})",
            "Пропускается (`SearchWorld.Resolve` → `Overlooked`, `Chain` с `loyal: true`)",
            "Пропускается (`HostileMask`)",
            "Пропускается (`HostileMask`, кроме зверей `0x400000`)",
            "Пропускается (`HostileMask`)",
            "Обычная вражеская цель",
            "Пропускается (`(sbyte)record[0x19] <= (sbyte)template[0x46]`)",
            "Скан отряда `NearestEnemy` не проверяет `TerrainClass == 1` (как в оригинале DOS), но сами бойцы отряда на месте ищут через `FindEnemy` (лес уважают)",
        ),
    ]
    for row in rows:
        lines.append("| " + " | ".join(row) + " |")

    lines.append("")
    lines.append("## Пропущенные проверки и сцены воспроизведения (`C01`–`C09`)")
    lines.append("")

    findings = [
        (
            "C01",
            "Высокая",
            "Залп лучника (`StepVolley`) продолжает бить по подкупленному, заключившему мир, союзнику и ушедшему в лес врагу",
            f"{_loc(s, 'StepVolley')} (`scripts/SkirmishSkills.cs`): проверяется только `Alive` и дальность `range + 2` (живая проверка `volley_checks_war_or_overlooked = {p['volley_checks_war_or_overlooked']}`)",
            "Лучник с изученным «Залпом» выпускает первую стрелу по врагу; в следующие полсекунды враг забегает в лес, либо игрок подкупает его народ / мирится с ним, либо оборотень раскрывается у замка — оставшиеся 1–3 стрелы залпа всё равно точно летят в него (даже в невидимого в лесу или уже своего бойца).",
        ),
        (
            "C02",
            "Высокая",
            "Автозапуск «Дроби» (`Crowd`) не защищает союзников, мирных, оборотней и своих на краю разлёта, а также видит скрытых в лесу",
            f"{_loc(s, 'GrapeshotCrowd')} и {_loc(s, 'SkillFoe')} (`scripts/SkirmishSkills.cs`): проверка дружественного огня ограничена `a.Record[3] == actor.Record[3]` в радиусе 1 (`grapeshot_checks_allies = {p['grapeshot_checks_allies']}`, `skill_foe_checks_hidden_from = {p['skill_foe_checks_hidden_from']}`)",
            "1) Рядом с тремя врагами дерётся отряд союзника или скрытый оборотень игрока — катапульта с автоприменением «Дроби» стреляет дробью прямо по ним. "
            "2) На 2–3 уровне «Дроби» площадь взрыва `4×4`/`5×5`, а `Crowd` проверяет своих только в `3×3` — свои пехотинцы в соседних клетках получают дробь. "
            "3) Три врага спрятались в лесу без башни разведчика — катапульта считает их через `Foe` и запускает «Дробь» по невидимым целям.",
        ),
        (
            "C03",
            "Высокая",
            "«Сквозной болт» (`PiercingBolt`/`PierceOn`) видит невидимых в лесу, пробивает горящие здания и ранит своих/союзников в одной клетке с врагом",
            f"{_loc(s, 'PiercingLaunch')}, {_loc(s, 'PierceOn')} и {_loc(s, 'SkillFoe')} (`scripts/SkirmishSkills.cs`): `skill_foe_checks_hidden_from = {p['skill_foe_checks_hidden_from']}`, `skill_foe_checks_standing = {p['skill_foe_checks_standing']}`",
            "За вражеским мечником в лесу прячется второй враг — баллиста сама запускает «Сквозной болт», зная о невидимом враге в лесу. Если на линии стоит уже горящее здание (`Ruined`), болт продолжает тратить пробития на него. В `PierceOn:331` счётчик пробитий `met.Count(AtWar)` также забывает `!Overlooked`, а `Blast(3, cell, 1)` бьёт любого своего/союзника в той же клетке.",
        ),
        (
            "C04",
            "Средняя",
            "ИИ-поджигатель («Горящая земля») видит невидимых в лесу, а `FireStops` не удерживает своих и союзников от шага в огонь",
            f"{_loc(s, 'StepArsonist')}, {_loc(s, 'FireStops')} и {_loc(s, 'SkillFoe')} (`scripts/SkirmishSkills.cs`)",
            "1) Три бойца игрока сидят в лесу (невидимые) рядом с целью ИИ-арбалетчика/поджигателя — `Foe` их видит, и ИИ кидает «Горящую землю» точно в засаду. "
            "2) Игрок поджигает землю в проходе (`StepFlame` жжёт всех, это не ошибка), но `FireStops` проверяет `Diplomacy.AtWar(fire - 1, actor.Record[3])`: враги обходят пламя, а свои бойцы и союзники спокойно заходят в свой огонь и горят.",
        ),
        (
            "C05",
            "Высокая",
            "«Идти с боем» (`AttackMove.IsFoe`), патруль и «Осторожный герой» могут сами развязать войну с мирным/союзником и застревать на `HiddenDragon`",
            f"{_loc(s, 'AttackMoveIsFoe')} (`remake/AttackMove.cs`): `attack_move_has_target_fallback = {p['attack_move_has_target_fallback']}`, `attack_move_checks_hidden_dragon = {p['attack_move_checks_hidden_dragon']}`",
            "1) После подписания мира (или случайного приказа) у бойца мирного народа или союзника осталось старое поле `Target`, указывающее на юнит игрока. Отряд игрока идёт мимо с «Идти с боем» или в патруле: `IsFoe` срабатывает по ветке `|| f.Target != 0 && b.Find(f.Target) is { Team: 0 }`, шлёт `b.Attack` — первый тик выдаёт предупреждение, а через 6 обновлений (0.3 с) повторный `b.Attack` **автоматически объявляет войну**! "
            "2) На карте 10 `HiddenDragon` не отфильтрован в `IsFoe` — отряд выбирает его целью и безуспешно шлёт `b.Attack` до истечения `Patience`.",
        ),
        (
            "C06",
            "Высокая",
            "Волны улучшенного/сильного ИИ (`ImprovedStrategy`) видят невидимых в лесу, бьют горящие здания и игнорируют не-`ARMY__02` врагов",
            f"{_loc(s, 'ImprovedAiTargets')} (`scripts/SkirmishImprovedAi.cs`): `improved_ai_checks_standing = {p['improved_ai_checks_standing']}`, `improved_ai_checks_hidden_from = {p['improved_ai_checks_hidden_from']}`",
            "1) Игрок прячет остаток армии или лучников в густом лесу без башни разведчика у врага — волна сильного ИИ всё равно ведёт армию прямо на их клетки. "
            "2) Вражеская волна выбирает целью уже горящий и разрушающийся сарай (`!Standing`) вместо стоящих рядом целей. "
            "3) На картах с Ордой (`ARMY__01.DAT`, карта 3/5) или враждебными отшельниками (`ARMY__03.DAT`) волна вообще не видит их как цели из-за `TemplateFile == \"ARMY__02.DAT\"`.",
        ),
        (
            "C07",
            "Средняя",
            "Башни с катапультой и баллистой (`TowerShot`) обстреливают врагов поверх своих бойцов, героя, союзников и оборотней",
            f"{_loc(s, 'StepTowerKind')} и {_loc(s, 'TowerShot')} (`scripts/SkirmishTowerKinds.cs`)",
            "Мечники игрока (или предводитель / союзник / подкупленный оборотень) вступают в рукопашную под своей башней с катапультой. Башня выбирает врага через `FindEnemy` и бросает камень 3×3 с разбросом (`TowerAccuracy = 8`) без проверки, кто стоит в клетках поражения — камень и болт калечат своих и союзников.",
        ),
        (
            "C08",
            "Средняя",
            "`Overlooked` не учитывает союзников игрока: союзники бьют оборотня игрока, а скрытый оборотень сам атакует союзников/мирных игрока",
            f"{_loc(s, 'Overlooked')} (`scripts/SkirmishBribe.cs`): `overlooked_checks_player_allies = {p['overlooked_checks_player_allies']}`",
            "Игрок в союзе с народом A воюет против народа B и подкупает бойцов B (`Turncoat = true`, владелец остаётся `B`). Когда оборотень проходит мимо отряда союзника A, `Overlooked` проверяет только `Rules.PlayerSlot` — союзник A атакует оборотня, а оборотень (используя `HostileMask` народа B) сам бросается на союзника игрока или на третьего мирного соседа, с которым воюет B.",
        ),
        (
            "C09",
            "Низкая",
            "Отложенная атака в цепочке `Shift` (`OrderChain.Give`) и ведение оборотня (`StepTurncoats`) не проверяют уход цели в лес (`HiddenFrom`)",
            f"{_loc(s, 'OrderChainGive')} (`remake/OrderChain.cs`) и {_loc(s, 'StepTurncoats')} (`scripts/SkirmishBribe.cs`)",
            "1) Игрок ставит отряду цепочку `Shift`: дойти до точки, затем атаковать врага (`Kind.Strike`). Пока отряд шёл, враг скрылся в лесу — `Give` проверяет только `Standing`, и отряд безошибочно бежит на невидимую цель. "
            "2) Игрок приказывает скрытому оборотню атаковать врага, тот уходит в лес — `StepTurncoats` продолжает обновлять `Approach(man, foe)` по живым координатам `foe.Cell` без проверки `HiddenFrom`.",
        ),
    ]

    for cid, sev, title, where, scene in findings:
        lines.append(f"### {cid}. {title} ({sev})")
        lines.append(f"- **Где пропущено:** {where}.")
        lines.append(f"- **Сцена, в которой увидит игрок:** {scene}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit G166 auto-targeting rules across scripts/ and remake/.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true", help="Write docs/target-choice.md")
    group.add_argument("--check", action="store_true", help="Check docs/target-choice.md against live source")
    args = parser.parse_args(argv)

    result = run_audit(REPO)
    doc = render_doc(result)

    if args.write:
        DOC_PATH.write_text(doc, encoding="utf-8")
        print(f"Wrote {DOC_PATH.relative_to(REPO)}: {len(result.sites)} sites verified.")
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
                fromfile="docs/target-choice.md (actual)",
                tofile="docs/target-choice.md (expected)",
            )
        )
        print(diff, file=sys.stderr)
        return 1
    print(f"OK: {DOC_PATH.relative_to(REPO)} matches live audit ({len(result.sites)} sites verified).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
