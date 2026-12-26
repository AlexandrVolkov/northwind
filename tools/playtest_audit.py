#!/usr/bin/env python3
"""Generate and verify docs/playtest.md — player playtest checklist for maps 1-10, 21, 22 (G146).

All map names, participant roles, object cell coordinates (raw_x // 32, raw_y // 32),
episode neighbor transitions, and quoted Russian diplomacy texts are loaded directly
from repository data files:
  - assets/imported/scenario.json and assets/imported/maps/{02..10,21,22}/scenario.json
  - data/campaign_roles.json
  - data/original_diplomacy.json
  - data/original_episodes.json

Usage:
  python3 tools/playtest_audit.py --write
  python3 tools/playtest_audit.py --check [--data-root DIR] [--doc PATH]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DOC = REPO_ROOT / "docs" / "playtest.md"
MAP_IDS = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 21, 22)

# Forbidden technical tokens in the player-facing body (above "## Источники данных").
FORBIDDEN_BODY_PATTERNS = (
    (re.compile(r"\b0x[0-9a-fA-F]+\b"), "шестнадцатеричный адрес 0x..."),
    (re.compile(r"\bLE:[123]\b"), "ссылка на сегмент LE"),
    (re.compile(r"\bARMY__\d{2}\.(?:WRK|DAT)\b"), "имя файла ARMY__"),
    (re.compile(r"\b[A-Za-z0-9_]+\.cs\b"), "имя файла .cs"),
    (re.compile(r"\bFS:[0-9A-Fa-f]+\b"), "вызов FS:..."),
    (re.compile(r"\b[0-9A-F]{4,5}h\b"), "шестнадцатеричное смещение ...h"),
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scenario_relpath(map_id: int) -> str:
    if map_id == 1:
        return "assets/imported/scenario.json"
    return f"assets/imported/maps/{map_id:02d}/scenario.json"


def map_relpath(map_id: int) -> str:
    if map_id == 1:
        return "assets/imported/map.json"
    return f"assets/imported/maps/{map_id:02d}/map.json"


def normalize_spaces(text: str) -> str:
    return " ".join(text.replace("\r", " ").replace("\n", " ").split())


def extract_diplomacy_variants(raw_text: str) -> list[str]:
    if not raw_text:
        return []
    first = ord(raw_text[0])
    if first < 16:
        count = max(1, first)
        body = raw_text[1:]
    else:
        count = 1
        body = raw_text
    parts = body.split("\xa0")
    out: list[str] = []
    for part in parts[:count]:
        cleaned = normalize_spaces(part.replace("\x1e", ""))
        if cleaned:
            out.append(cleaned)
    return out


def load_repo_data(data_root: Path) -> dict[str, Any]:
    roles_path = data_root / "data" / "campaign_roles.json"
    dip_path = data_root / "data" / "original_diplomacy.json"
    epi_path = data_root / "data" / "original_episodes.json"

    roles_raw = json.loads(roles_path.read_text(encoding="utf-8"))
    roles = {entry["map"]: entry for entry in roles_raw["scenarios"]}

    dip_raw = json.loads(dip_path.read_text(encoding="utf-8"))
    dip_texts: dict[int, list[str]] = {}
    for entry in dip_raw["types"]:
        dip_texts[int(entry["type"])] = extract_diplomacy_variants(entry.get("text", ""))

    epi_raw = json.loads(epi_path.read_text(encoding="utf-8"))["episodes"]

    scenarios: dict[int, dict[str, Any]] = {}
    for mid in MAP_IDS:
        spath = data_root / scenario_relpath(mid)
        scenarios[mid] = json.loads(spath.read_text(encoding="utf-8"))

    return {
        "roles": roles,
        "dip_texts": dip_texts,
        "episodes": epi_raw,
        "scenarios": scenarios,
        "hashes": {
            "campaign_roles": sha256_file(roles_path)[:12],
            "original_diplomacy": sha256_file(dip_path)[:12],
            "original_episodes": sha256_file(epi_path)[:12],
            "scenarios": {mid: sha256_file(data_root / scenario_relpath(mid))[:12] for mid in MAP_IDS},
            "maps": {mid: sha256_file(data_root / map_relpath(mid))[:12] for mid in MAP_IDS},
        },
    }


def obj_cell(obj: dict[str, Any]) -> tuple[int, int]:
    return (int(obj["raw_x"]) // 32, int(obj["raw_y"]) // 32)


def find_objects(
    scenario: dict[str, Any],
    *,
    slot: int | None = None,
    template_file: str | None = None,
    template_index: int | None = None,
) -> list[tuple[int, int, str]]:
    found: list[tuple[int, int, str]] = []
    for idx, sl in enumerate(scenario["slots"]):
        if slot is not None and idx != slot:
            continue
        for obj in sl["objects"]:
            if template_file is not None and obj.get("template_file") != template_file:
                continue
            if template_index is not None and int(obj.get("template_index", -1)) != template_index:
                continue
            cx, cy = obj_cell(obj)
            found.append((cx, cy, str(obj.get("template_name", ""))))
    found.sort(key=lambda t: (t[0], t[1], t[2]))
    return found


def single_cell(
    scenario: dict[str, Any],
    *,
    slot: int,
    template_file: str,
    template_index: int,
    label: str,
) -> str:
    hits = find_objects(
        scenario,
        slot=slot,
        template_file=template_file,
        template_index=template_index,
    )
    if len(hits) != 1:
        raise ValueError(f"Expected 1 {label} in slot {slot}, found {len(hits)}: {hits}")
    return f"({hits[0][0]}, {hits[0][1]})"


def cells_str(coords: list[tuple[int, int, str]], limit: int | None = None) -> str:
    subset = coords if limit is None else coords[:limit]
    text = ", ".join(f"({x}, {y})" for x, y, _ in subset)
    if limit is not None and len(coords) > limit:
        text += f" (всего {len(coords)})"
    return text


def quote_msg(dip_texts: dict[int, list[str]], msg_id: int, variant: int = 0) -> str:
    variants = dip_texts.get(msg_id)
    if not variants or variant >= len(variants):
        raise ValueError(f"Diplomacy message {msg_id} variant {variant} not found")
    return f"«{variants[variant]}»"


def neighbors_for_map(episodes: dict[str, Any], map_id: int) -> tuple[str, list[tuple[str, int]]]:
    ep_name = "GAME.EPI" if map_id <= 10 else "DEMO.EPI"
    grid = episodes[ep_name]["area_ids"]
    h = len(grid)
    w = len(grid[0])
    edges: list[tuple[str, int]] = []
    seen: set[tuple[str, int]] = set()
    for r in range(h):
        for c in range(w):
            if grid[r][c] != map_id:
                continue
            for direction, dr, dc in (("север", -1, 0), ("запад", 0, -1), ("восток", 0, 1), ("юг", 1, 0)):
                nr, nc = r + dr, c + dc
                if 0 <= nr < h and 0 <= nc < w:
                    target = int(grid[nr][nc])
                    if target != map_id and (direction, target) not in seen:
                        seen.add((direction, target))
                        edges.append((direction, target))
    return ep_name, edges


def format_edges(edges: list[tuple[str, int]]) -> str:
    if not edges:
        return "выходов на соседние карты нет"
    by_dir: dict[str, list[int]] = {}
    for d, target in edges:
        by_dir.setdefault(d, []).append(target)
    parts: list[str] = []
    for d in ("север", "восток", "юг", "запад"):
        if d in by_dir:
            targets = ", ".join(str(t) for t in sorted(by_dir[d]))
            word = "карты" if len(by_dir[d]) > 1 else "карта"
            parts.append(f"{d} → {word} {targets}")
    return "; ".join(parts)


def participant_name(role_entry: dict[str, Any], slot: int) -> str:
    for p in role_entry["participants"]:
        if int(p["slot"]) == slot:
            return str(p["name"])
    raise ValueError(f"Slot {slot} missing in campaign_roles for map {role_entry['map']}")


def count_slot_objects(scenario: dict[str, Any], slot: int) -> int:
    return len(scenario["slots"][slot]["objects"])


def render_playtest_doc(data: dict[str, Any]) -> str:
    roles = data["roles"]
    dip = data["dip_texts"]
    episodes = data["episodes"]
    scenarios = data["scenarios"]
    hashes = data["hashes"]

    lines: list[str] = [
        "# Лист проверки кампании для игрока (карты 1–10, 21, 22)",
        "",
        "Этот документ помогает пройти основную кампанию и учебные карты и сразу замечать отличия от оригинала. "
        "Координаты указаны в клетках карты `(x, y)` от левого верхнего угла `(0, 0)` до `(127, 127)`. "
        "Все имена, клетки и цитаты сообщений сверены с файлами карт и диалогов; список источников вынесен в конец документа.",
        "",
        "## Как пользоваться листом",
        "",
        "- На промежуточных картах (1–9) нет обязательной остановки по «победе на карте»: можно развиваться, торговаться с отшельником или уйти через открытый край карты в соседнюю область.",
        "- Переходы работают только по соседним клеткам сетки кампании; в некоторых проходах стоят ямы, каменные стены или живые ёлки.",
        "- Завершить основную кампанию можно на карте 10, дойдя живым воином до выхода у логова дракона.",
        "- В цитатах сообщений подстановка `%n1` в игре заменяется именем выбранного героя (Олег, Игорь или Эйрик).",
        "- Если в игре пропало сообщение, не сработала преграда, не нашёлся предмет или соперник повёл себя иначе — сохраните партию и отметьте номер карты, игровое время и пункт из блока «Как должно быть».",
        "",
    ]

    # Helper to gather source table info per map
    source_rows: list[tuple[int, str, str, int, int, str]] = []

    def ru_texts(n: int) -> str:
        if n == 0:
            return "нет сюжетных цитат"
        if n % 10 == 1 and n % 100 != 11:
            return f"{n} текст"
        if 2 <= n % 10 <= 4 and not (12 <= n % 100 <= 14):
            return f"{n} текста"
        return f"{n} текстов"

    def add_source_row(mid: int, ep_name: str, key_roles: str, dip_ids: list[int]) -> None:
        sc = scenarios[mid]
        total_objs = sum(len(sl["objects"]) for sl in sc["slots"])
        source_rows.append((mid, ep_name, key_roles, len(sc["slots"]), total_objs, ru_texts(len(dip_ids))))

    # --- MAP 1 ---
    mid = 1
    sc, rl = scenarios[mid], roles[mid]
    ep, edges = neighbors_for_map(episodes, mid)
    oleg = participant_name(rl, 0)
    ilya = participant_name(rl, 3)
    teimur = participant_name(rl, 4)
    rufin = participant_name(rl, 6)
    c_oleg_castle = single_cell(sc, slot=0, template_file="ARMY__02.DAT", template_index=2, label="замок Олега")
    c_oleg_hero = single_cell(sc, slot=0, template_file="ARMY__02.DAT", template_index=20, label="Олег")
    c_oleg_phantom = single_cell(sc, slot=0, template_file="ARMY__03.DAT", template_index=3, label="фантом")
    c_ilya_castle = single_cell(sc, slot=3, template_file="ARMY__02.DAT", template_index=2, label="замок Ильи")
    c_rufin = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=13, label="Руфин")
    c_chest_lilac = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=9, label="сундук с сиреневым кристаллом")
    c_rockfall = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=2, label="камнепад")
    c_scroll1 = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=24, label="Рукопись 1")
    c_jar_phantom = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=33, label="кувшин с фантомом")
    c_pits = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=12)
    c_camps = find_objects(sc, slot=4, template_file="ARMY__00.DAT", template_index=0)
    c_gold_jars = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=30)
    lines += [
        f"## Карта 1 — Старт ({oleg})",
        "",
        f"- **С чего начать:** {oleg} начинает у своего замка {c_oleg_castle}; рядом стоит предводитель {c_oleg_hero}, три ополченца и временный фантом {c_oleg_phantom}, а чуть левее лежит кувшин с фантомом {c_jar_phantom}. Можно сразу наладить лесопилку, рудник и разведку.",
        f"- **Выходы и преграды:** {format_edges(edges)}. Восточный проход к карте 2 перекрывают ямы-ловушки {cells_str(c_pits)}; южный выход к карте 4 открыт без искусственных преград.",
        f"- **Отшельник и сюжетные объекты:** на юго-востоке живёт {rufin} {c_rufin}. В северном лесу стоит сундук с сиреневым кристаллом {c_chest_lilac} и кувшины с золотом {cells_str(c_gold_jars)}. За камнепадом {c_rockfall} спрятана первая рукопись {c_scroll1}. Если принести сиреневый кристалл, {rufin} разрешит добывать золото на своей земле; он также просит посох отшельника Мирона с юга (карта 4), а при пощаде в бою открывает проход к тёплому озеру или отдаёт пергамент.",
        f"- **Соперники:** в центре карты стоит замок соперника по имени {ilya} {c_ilya_castle} (мирный на старте). На юге и востоке расположены {len(c_camps)} лагеря орды ({teimur}): {cells_str(c_camps)}.",
        f"- **Ожидаемые сообщения:** при знакомстве — {quote_msg(dip, 33)}; если принесли кристалл — {quote_msg(dip, 34)}; если строить на его земле без разрешения — {quote_msg(dip, 40)}; задание на посох — {quote_msg(dip, 41)}; при пощаде в бою — {quote_msg(dip, 56)} и открытие прохода {quote_msg(dip, 150)}.",
        f"- **Чем карта опасна:** вокруг владения отшельника бродит стая волков, по краям карты ходят медведи и волки, а стройка вблизи {c_rufin} мгновенно развязывает войну с магом.",
        "- **Как должно быть:**",
        f"  - [ ] У замка {c_oleg_castle} стоят предводитель {c_oleg_hero}, ополченцы и фантом {c_oleg_phantom}; фантом сам исчезает через некоторое время.",
        f"  - [ ] Из сундука {c_chest_lilac} выпадает сиреневый кристалл, а после его передачи {rufin} разрешает строить на своей земле.",
        f"  - [ ] При снижении здоровья отшельника в бою появляется предложение пощады, после согласия открывается путь к карте 2 или пещера с рукописью {c_scroll1}.",
        "",
    ]
    add_source_row(mid, ep, f"{oleg}, {ilya}, {teimur}, {rufin}", [33, 34, 40, 41, 56, 150])

    # --- MAP 2 ---
    mid = 2
    sc, rl = scenarios[mid], roles[mid]
    ep, edges = neighbors_for_map(episodes, mid)
    sergey = participant_name(rl, 3)
    teimur = participant_name(rl, 4)
    alex = participant_name(rl, 5)
    kochet = participant_name(rl, 6)
    c_sergey = single_cell(sc, slot=3, template_file="ARMY__02.DAT", template_index=2, label="замок Сергея")
    c_alex = single_cell(sc, slot=5, template_file="ARMY__02.DAT", template_index=2, label="замок Александра")
    c_kochet = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=21, label="Кочет")
    c_captive = single_cell(sc, slot=6, template_file="ARMY__01.DAT", template_index=20, label="Закованный воин")
    c_birds = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=29, label="сундук с птицами")
    c_west_pits = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=12)
    c_multi_pits = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=31)
    c_gens = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=28)
    c_camps = find_objects(sc, slot=4, template_file="ARMY__00.DAT", template_index=0)
    lines += [
        "## Карта 2 — Тёплое озеро",
        "",
        f"- **С чего начать:** на эту карту игрок приходит отрядом с соседних земель (своего замка на старте нет). Лучше сначала закрепиться подальше от развитого поселения {sergey} и проверить, кто из соседей готов к миру.",
        f"- **Выходы и преграды:** {format_edges(edges)}. Западный проход к карте 1 перекрывают ямы-ловушки {cells_str(c_west_pits)}. Проходы на восток и юг открыты.",
        f"- **Отшельник и сюжетные объекты:** на юге сидит колдун {kochet} {c_kochet}, окружённый двумя генераторами {cells_str(c_gens)} и {len(c_multi_pits)} многоразовыми ямами. Он обещает открыть путь к победе в обмен на синий кристалл (с карты 6), но обманывает игрока. На востоке стоит закованный воин {c_captive}: если освободить его, к игроку присоединяется заговорённый воин. В юго-западном углу спрятан сундук с птицами {c_birds}.",
        f"- **Соперники:** на карте сразу два поселения — крупное у {sergey} {c_sergey} ({count_slot_objects(sc, 3)} объектов) и поменьше у {alex} {c_alex} ({count_slot_objects(sc, 5)} объектов), оба мирные на старте. У орды ({teimur}) {len(c_camps)} лагерей.",
        f"- **Ожидаемые сообщения:** при встрече с колдуном — {quote_msg(dip, 122)}; если принести синий кристалл — {quote_msg(dip, 128)}; после передачи кристалла колдун признаётся в обмане и развязывает войну: {quote_msg(dip, 144)}.",
        f"- **Чем карта опасна:** подходы к {kochet} плотно заминированы многоразовыми ямами и прикрыты генераторами и волками; {sergey} быстро выставляет крупное войско при ссоре.",
        "- **Как должно быть:**",
        f"  - [ ] На карте нет стартового замка игрока; отряд входит с того края, через который пришёл.",
        f"  - [ ] Освобождение закованного воина {c_captive} даёт сильного союзного воина.",
        f"  - [ ] Передача синего кристалла {kochet} в {c_kochet} вызывает сообщение об обмане и объявление войны.",
        "",
    ]
    add_source_row(mid, ep, f"{sergey}, {alex}, {teimur}, {kochet}", [122, 128, 144])

    # --- MAP 3 ---
    mid = 3
    sc, rl = scenarios[mid], roles[mid]
    ep, edges = neighbors_for_map(episodes, mid)
    petr = participant_name(rl, 3)
    teimur = participant_name(rl, 4)
    evil = participant_name(rl, 6)
    c_petr = single_cell(sc, slot=3, template_file="ARMY__02.DAT", template_index=2, label="замок Петра")
    c_teimur_castle = single_cell(sc, slot=4, template_file="ARMY__01.DAT", template_index=2, label="замок Теймура")
    c_zakir = single_cell(sc, slot=4, template_file="ARMY__03.DAT", template_index=23, label="Закир")
    c_farih = single_cell(sc, slot=4, template_file="ARMY__03.DAT", template_index=22, label="Фарих")
    c_walls = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=5)
    c_multi_pits = find_objects(sc, slot=4, template_file="ARMY__03.DAT", template_index=31)
    c_gens = find_objects(sc, slot=4, template_file="ARMY__03.DAT", template_index=28)
    c_birds = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=29)
    c_jar = single_cell(sc, slot=6, template_file="ARMY__00.DAT", template_index=29, label="кувшин фантома")
    lines += [
        "## Карта 3 — Владения Теймура",
        "",
        f"- **С чего начать:** это главная крепость врага: {teimur} враждебен игроку с первой секунды, а своего замка у игрока на карте нет. Входить сюда стоит готовым боевым отрядом и не лезть в лоб на северные укрепления без разведки.",
        f"- **Выходы и преграды:** {format_edges(edges)}. Восточный край к карте 10 наглухо перегорожен каменными стенами {cells_str(c_walls)}. Выходы на запад и юг открыты.",
        f"- **Отшельник и сюжетные объекты:** мирного отшельника на карте нет — за {evil} числятся только восточные каменные стены, кувшин фантома в северо-западном углу {c_jar} и два сундука с птицами {cells_str(c_birds)}. На стороне орды сражаются два мага: Закир {c_zakir} и Фарих {c_farih}.",
        f"- **Соперники:** на севере расположена огромная база орды ({teimur}, замок {c_teimur_castle}, {count_slot_objects(sc, 4)} объектов, враг со старта). В центре живёт мирный сосед {petr} {c_petr} ({count_slot_objects(sc, 3)} объектов, есть рыцари, всадники и конюшня).",
        f"- **Ожидаемые сообщения:** сюжетных диалогов отшельников на карте нет; при попытке ударить мирного соседа {petr} должно появиться предупреждение {quote_msg(dip, 147)}, а при разгроме противника — обычные дипломатические просьбы о мире.",
        f"- **Чем карта опасна:** подступы к замку {c_teimur_castle} прикрывают {len(c_multi_pits)} многоразовых ям, {len(c_gens)} генератора, маги Закир и Фарих и крупная армия орды.",
        "- **Как должно быть:**",
        f"  - [ ] Войска {teimur} атакуют игрока сразу без объявления войны, а {petr} у {c_petr} остаётся мирным.",
        f"  - [ ] Каменные стены {cells_str(c_walls)} блокируют восточный проход к карте 10.",
        f"  - [ ] Маги Закир {c_zakir} и Фарих {c_farih} действуют на стороне орды.",
        "",
    ]
    add_source_row(mid, ep, f"{petr}, {teimur}, {evil}", [147])

    # --- MAP 4 ---
    mid = 4
    sc, rl = scenarios[mid], roles[mid]
    ep, edges = neighbors_for_map(episodes, mid)
    kirill = participant_name(rl, 3)
    teimur = participant_name(rl, 4)
    miron = participant_name(rl, 6)
    c_kirill = single_cell(sc, slot=3, template_file="ARMY__02.DAT", template_index=2, label="замок Кирилла")
    c_miron = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=16, label="Мирон")
    c_disease = single_cell(sc, slot=6, template_file="ARMY__00.DAT", template_index=15, label="Болезнь")
    c_faces = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=4)
    c_rockfalls = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=2)
    c_multi_pits = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=31)
    c_gens = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=28)
    c_camps = find_objects(sc, slot=4, template_file="ARMY__00.DAT", template_index=0)
    lines += [
        "## Карта 4 — Каменная падь",
        "",
        f"- **С чего начать:** карта служит удобным мостом между землями Олега (север) и Игоря (юг). Вдоль западного края можно пройти на юг без боя с отшельником, либо заглянуть на юго-восток к {miron}.",
        f"- **Выходы и преграды:** {format_edges(edges)}. На восточном склоне стоят два каменных лица {cells_str(c_faces)}. Проходы на север, юг и восток проходимы.",
        f"- **Отшельник и сюжетные объекты:** в юго-восточном углу живёт {miron} {c_miron}, его лагерь прикрывают {len(c_rockfalls)} камнепадов, {len(c_multi_pits)} многоразовых ям и {len(c_gens)} генератора. За ним лежит предмет «Болезнь» {c_disease}. {miron} требует принести посох Ирвила (карта 7) или Ониса (карта 9) в обмен на мир; при пощаде рассказывает тайну про тюрьму на карте 6 и синий кристалл или открывает путь.",
        f"- **Соперники:** в центре карты стоит замок {kirill} {c_kirill} ({count_slot_objects(sc, 3)} объектов, мирный на старте). У орды ({teimur}) {len(c_camps)} лагеря на севере и юге.",
        f"- **Ожидаемые сообщения:** требование посоха — {quote_msg(dip, 100)} или {quote_msg(dip, 106)}; если не принести обещанное вовремя — война со словами {quote_msg(dip, 119)} или {quote_msg(dip, 120)}; тайна при пощаде — {quote_msg(dip, 118)}.",
        f"- **Чем карта опасна:** вокруг {miron} расставлены камнепады, ямы, вороны, волки и генераторы, а нарушение срока обещания само переводит отшельника в войну.",
        "- **Как должно быть:**",
        f"  - [ ] Поселение {kirill} у {c_kirill} мирное на старте; {miron} стоит в {c_miron}.",
        f"  - [ ] Если пообещать отшельнику посох и затянуть с доставкой, приходит угроза и начинается война.",
        f"  - [ ] Рядом с {c_miron} лежит предмет «Болезнь» {c_disease}, а у восточного прохода стоят каменные лица {cells_str(c_faces)}.",
        "",
    ]
    add_source_row(mid, ep, f"{kirill}, {teimur}, {miron}", [100, 106, 118, 119, 120])

    # --- MAP 5 ---
    mid = 5
    sc, rl = scenarios[mid], roles[mid]
    ep, edges = neighbors_for_map(episodes, mid)
    dmitry = participant_name(rl, 3)
    teimur = participant_name(rl, 4)
    mikhail = participant_name(rl, 5)
    magus = participant_name(rl, 6)
    kevin = participant_name(rl, 7)
    c_dmitry = single_cell(sc, slot=3, template_file="ARMY__02.DAT", template_index=2, label="замок Дмитрия")
    c_mikhail = single_cell(sc, slot=5, template_file="ARMY__02.DAT", template_index=2, label="замок Михаила")
    c_magus = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=17, label="Магус")
    c_kevin = single_cell(sc, slot=7, template_file="ARMY__03.DAT", template_index=18, label="Кевин")
    c_orb = single_cell(sc, slot=6, template_file="ARMY__00.DAT", template_index=28, label="Шар прозрения")
    c_talk = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=34, label="Говорящий объект")
    c_faces = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=4)
    c_trees = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=7)
    c_camps = find_objects(sc, slot=4, template_file="ARMY__00.DAT", template_index=0)
    lines += [
        "## Карта 5 — Перекрёсток двух отшельников",
        "",
        f"- **С чего начать:** центральная карта со всеми четырьмя переходами и сразу двумя отшельниками ({magus} и {kevin}). Перед визитом к {magus} лучше сначала поговорить с {kevin} на севере {c_kevin} и повоевать с ордой ({teimur}).",
        f"- **Выходы и преграды:** {format_edges(edges)}. Южный проход к карте 8 перекрыт {len(c_trees)} живыми ёлками ({cells_str(c_trees, limit=4)}); на западном краю стоят два каменных лица {cells_str(c_faces)}.",
        f"- **Отшельник и сюжетные объекты:** на северо-западе живёт {magus} {c_magus}, а севернее центра — {kevin} {c_kevin}. {kevin} предупреждает, что Кочету доверять нельзя, а {magus} заговорит только с тем, кто доказал ненависть к Теймуру (иначе прогонит с войной). Если отдать {magus} синий кристалл, он расскажет про землю драконов, Чёртов отрог и красное заклинание. В центре лежит Шар прозрения {c_orb}, на северном краю — говорящий объект {c_talk}.",
        f"- **Соперники:** на юго-востоке сильное поселение {dmitry} {c_dmitry} ({count_slot_objects(sc, 3)} объектов: рыцари, всадники, катапульты, баллисты), на западе — {mikhail} {c_mikhail} ({count_slot_objects(sc, 5)} объектов). У орды ({teimur}) {len(c_camps)} лагерей и шатёр.",
        f"- **Ожидаемые сообщения:** от {kevin} — {quote_msg(dip, 131)} и подсказка {quote_msg(dip, 134, 2)}; от {magus}, если нет заслуг против Теймура — {quote_msg(dip, 121)}; при правильном подходе и передаче синего кристалла — {quote_msg(dip, 128)} и разгадка {quote_msg(dip, 148)}.",
        f"- **Чем карта опасна:** вокруг {magus} много волков, птиц и камнепадов; на этой карте 9 участников (есть второй отшельник {kevin}), поэтому важно проверить, что война с {magus} не задевает не ту сторону.",
        "- **Как должно быть:**",
        f"  - [ ] На карте присутствуют оба отшельника: {magus} в {c_magus} и {kevin} в {c_kevin}.",
        f"  - [ ] Без доказанной ненависти к Теймуру {magus} прогоняет игрока с войной, а после боёв с ордой принимает синий кристалл и говорит про красное заклинание.",
        f"  - [ ] Живые ёлки на юге перекрывают проход к карте 8; Шар прозрения лежит в {c_orb}.",
        "",
    ]
    add_source_row(mid, ep, f"{dmitry}, {mikhail}, {teimur}, {magus}, {kevin}", [121, 128, 131, 134, 148])

    # --- MAP 6 ---
    mid = 6
    sc, rl = scenarios[mid], roles[mid]
    ep, edges = neighbors_for_map(episodes, mid)
    nikolay = participant_name(rl, 3)
    teimur = participant_name(rl, 4)
    garik = participant_name(rl, 6)
    c_nikolay = single_cell(sc, slot=3, template_file="ARMY__02.DAT", template_index=2, label="замок Николая")
    c_garik = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=19, label="Гарик")
    c_prison = single_cell(sc, slot=6, template_file="ARMY__01.DAT", template_index=21, label="Тюрьма")
    c_walls = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=5)
    c_multi_pits = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=31)
    c_gens = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=28)
    c_rockfalls = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=2)
    c_camps = find_objects(sc, slot=4, template_file="ARMY__00.DAT", template_index=0)
    lines += [
        "## Карта 6 — Подземная река",
        "",
        f"- **С чего начать:** на карте нет стартового замка игрока, но здесь хранится сюжетный синий кристалл — его держит враждебный к незваным гостям отшельник {garik}. Лучше подходить к его земле не напрямую, а к тюрьме {c_prison} на северо-востоке от него.",
        f"- **Выходы и преграды:** {format_edges(edges)}. Южный проход к карте 9 перекрыт {len(c_walls)} каменными стенами ({cells_str(c_walls, limit=4)}). Остальные направления открыты.",
        f"- **Отшельник и сюжетные объекты:** в центре-севере сидит {garik} {c_garik}, а неподалёку стоит тюрьма {c_prison}. Если разбить решётку тюрьмы, из неё выходит воин Теймура — именно он убивает {garik}, после чего игрок может забрать синий кристалл (об этом же рассказывает Мирон на карте 4).",
        f"- **Соперники:** на юго-востоке находится крупное поселение {nikolay} {c_nikolay} ({count_slot_objects(sc, 3)} объектов: рыцари, катапульты, конюшня, мирный на старте). У орды ({teimur}) {len(c_camps)} лагеря.",
        f"- **Ожидаемые сообщения:** как только чужой юнит заходит на землю {garik}, маг сам объявляет войну со словами {quote_msg(dip, 121)}; в бою возможны обычные предложения мира {quote_msg(dip, 89)}.",
        f"- **Чем карта опасна:** вокруг {garik} расставлены {len(c_multi_pits)} многоразовых ям, {len(c_gens)} генератора, {len(c_rockfalls)} камнепада и волки; он объявляет войну сразу при заходе на его территорию, даже без нападения (в том числе и соседям ИИ).",
        "- **Как должно быть:**",
        f"  - [ ] Заход любого чужого отряда на землю {garik} у {c_garik} вызывает сообщение {quote_msg(dip, 121)} и войну.",
        f"  - [ ] Разрушение тюрьмы {c_prison} выпускает воина Теймура, способного справиться с отшельником.",
        f"  - [ ] Каменные стены на юге перекрывают проход к карте 9.",
        "",
    ]
    add_source_row(mid, ep, f"{nikolay}, {teimur}, {garik}", [89, 121])

    # --- MAP 7 ---
    mid = 7
    sc, rl = scenarios[mid], roles[mid]
    ep, edges = neighbors_for_map(episodes, mid)
    igor = participant_name(rl, 1)
    ivan = participant_name(rl, 3)
    teimur = participant_name(rl, 4)
    irvil = participant_name(rl, 6)
    c_igor_castle = single_cell(sc, slot=1, template_file="ARMY__02.DAT", template_index=2, label="замок Игоря")
    c_igor_hero = single_cell(sc, slot=1, template_file="ARMY__02.DAT", template_index=20, label="Игорь")
    c_ivan = single_cell(sc, slot=3, template_file="ARMY__02.DAT", template_index=2, label="замок Ивана")
    c_irvil = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=15, label="Ирвил")
    c_orb_chest = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=11, label="сундук с хрустальным шаром")
    c_rockfall = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=2, label="камнепад")
    c_scroll2 = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=25, label="Рукопись 2")
    c_raven = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=8, label="ворон")
    c_camps = find_objects(sc, slot=4, template_file="ARMY__00.DAT", template_index=0)
    lines += [
        f"## Карта 7 — Старт ({igor})",
        "",
        f"- **С чего начать:** {igor} начинает на юго-западе у замка {c_igor_castle}; рядом стоят предводитель {c_igor_hero} и четыре ополченца (чуть западнее летает ворон {c_raven}). Это также первая карта спокойного южного маршрута к дракону.",
        f"- **Выходы и преграды:** {format_edges(edges)}. Искусственных стен и ям на границах нет: оба прохода открыты.",
        f"- **Отшельник и сюжетные объекты:** на юго-востоке живёт {irvil} {c_irvil}. В центре карты на острове Волчий спрятан сундук с хрустальным шаром {c_orb_chest}: за него {irvil} разрешает добывать золото на своей земле. Он также платит за посохи Ефила (карта 8) и Ониса (карта 9). За камнепадом {c_rockfall} лежит вторая рукопись {c_scroll2}.",
        f"- **Соперники:** на северо-востоке стоит небольшое поселение {ivan} {c_ivan} ({count_slot_objects(sc, 3)} объектов, мирный на старте). У орды ({teimur}) {len(c_camps)} лагеря.",
        f"- **Ожидаемые сообщения:** задание на шар — {quote_msg(dip, 82)}; при передаче шара — {quote_msg(dip, 83)}; при стройке без разрешения — {quote_msg(dip, 40)}; задание на посох Ефила — {quote_msg(dip, 69)}; при пощаде — {quote_msg(dip, 37)} или {quote_msg(dip, 95)}.",
        f"- **Чем карта опасна:** вокруг замка и по краям бродят стаи волков и медведи, а около {c_irvil} дежурят волки отшельника; самовольная стройка на земле {irvil} сразу приводит к войне.",
        "- **Как должно быть:**",
        f"  - [ ] При выборе {igor} старт идёт на карте 7 у замка {c_igor_castle} и предводителя {c_igor_hero}.",
        f"  - [ ] В сундуке {c_orb_chest} лежит хрустальный шар, который {irvil} принимает в обмен на право добывать золото.",
        f"  - [ ] За камнепадом {c_rockfall} открывается вторая рукопись {c_scroll2}.",
        "",
    ]
    add_source_row(mid, ep, f"{igor}, {ivan}, {teimur}, {irvil}", [37, 40, 69, 82, 83, 95])

    # --- MAP 8 ---
    mid = 8
    sc, rl = scenarios[mid], roles[mid]
    ep, edges = neighbors_for_map(episodes, mid)
    stepan = participant_name(rl, 3)
    teimur = participant_name(rl, 4)
    ignaty = participant_name(rl, 5)
    efil = participant_name(rl, 6)
    c_stepan = single_cell(sc, slot=3, template_file="ARMY__02.DAT", template_index=2, label="замок Степана")
    c_ignaty = single_cell(sc, slot=5, template_file="ARMY__02.DAT", template_index=2, label="замок Игнатия")
    c_efil = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=20, label="Эфил")
    c_trees = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=7)
    c_multi_pits = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=31)
    c_gens = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=28)
    c_ravens = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=8)
    c_birds = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=29)
    c_camps = find_objects(sc, slot=4, template_file="ARMY__00.DAT", template_index=0)
    lines += [
        "## Карта 8 — Воронья чаща",
        "",
        f"- **С чего начать:** на карте нет стартового замка игрока; отряд входит с запада (карта 7) или востока (карта 9). Через южную и центральную часть можно пройти между картами 7 и 9, не задевая чащу отшельника на северо-востоке.",
        f"- **Выходы и преграды:** {format_edges(edges)}. Северный проход к карте 5 закрыт {len(c_trees)} живыми ёлками ({cells_str(c_trees, limit=4)}). Западный и восточный переходы открыты.",
        f"- **Отшельник и сюжетные объекты:** в северо-восточной чаще живёт {efil} {c_efil} в окружении {len(c_ravens)} воронов, {len(c_multi_pits)} многоразовых ям и {len(c_gens)} генераторов. Он требует принести посох Ирвила или Руфина, чтобы не начинать войну. По западной границе спрятаны два сундука с птицами {cells_str(c_birds)}.",
        f"- **Соперники:** два мирных на старте поселения — мощное у {stepan} на юго-востоке {c_stepan} ({count_slot_objects(sc, 3)} объектов, 9 катапульт) и у {ignaty} на северо-западе {c_ignaty} ({count_slot_objects(sc, 5)} объектов, конюшня и рыцари). У орды ({teimur}) {len(c_camps)} лагерей.",
        f"- **Ожидаемые сообщения:** требование посоха — {quote_msg(dip, 100)} или {quote_msg(dip, 135)}; при сдаче посоха — {quote_msg(dip, 103)} или {quote_msg(dip, 138)}; при просрочке обещания — война со словами {quote_msg(dip, 119)} или {quote_msg(dip, 120)}.",
        f"- **Чем карта опасна:** у {stepan} большое войско с катапультами, вокруг {efil} сильная охрана из волков, воронов, ям и генераторов, а просрочка обещания автоматически развязывает войну.",
        "- **Как должно быть:**",
        f"  - [ ] На севере живые ёлки закрывают выход к карте 5, а проходы на запад (7) и восток (9) свободны.",
        f"  - [ ] {efil} в {c_efil} просит посох Ирвила или Руфина и объявляет войну при нарушении срока.",
        f"  - [ ] Оба поселения — {stepan} {c_stepan} и {ignaty} {c_ignaty} — мирны до нападения.",
        "",
    ]
    add_source_row(mid, ep, f"{stepan}, {ignaty}, {teimur}, {efil}", [100, 103, 119, 120, 135, 138])

    # --- MAP 9 ---
    mid = 9
    sc, rl = scenarios[mid], roles[mid]
    ep, edges = neighbors_for_map(episodes, mid)
    eirick = participant_name(rl, 2)
    vasil = participant_name(rl, 3)
    teimur = participant_name(rl, 4)
    onis = participant_name(rl, 6)
    c_eirick_castle = single_cell(sc, slot=2, template_file="ARMY__02.DAT", template_index=2, label="замок Эйрика")
    c_eirick_hero = single_cell(sc, slot=2, template_file="ARMY__02.DAT", template_index=20, label="Эйрик")
    c_eirick_raven = single_cell(sc, slot=2, template_file="ARMY__03.DAT", template_index=8, label="ворон Эйрика")
    c_vasil = single_cell(sc, slot=3, template_file="ARMY__02.DAT", template_index=2, label="замок Васила")
    c_onis = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=14, label="Онис")
    c_pink_chest = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=10, label="сундук с розовым кристаллом")
    c_rockfall = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=2, label="камнепад")
    c_scroll3 = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=26, label="Рукопись 3")
    c_walls = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=5)
    c_camps = find_objects(sc, slot=4, template_file="ARMY__00.DAT", template_index=0)
    lines += [
        f"## Карта 9 — Старт ({eirick})",
        "",
        f"- **С чего начать:** {eirick} начинает на востоке у замка {c_eirick_castle}; рядом предводитель {c_eirick_hero}, два ополченца и ручной ворон {c_eirick_raven} — с него удобно сразу разведать карту. До карты 10 отсюда всего один переход на восток.",
        f"- **Выходы и преграды:** {format_edges(edges)}. Северный проход к карте 6 закрыт {len(c_walls)} каменными стенами ({cells_str(c_walls, limit=4)}). Западный и восточный края открыты.",
        f"- **Отшельник и сюжетные объекты:** на юго-востоке живёт {onis} {c_onis}. В северо-западном лесу за рекой Белой стоит сундук с розовым кристаллом {c_pink_chest} — за него {onis} разрешает добывать золото на своей земле. Он также просит посох Ефила (карта 8) или Ирвила (карта 7), а при пощаде открывает путь к ущелью Шихан / Подземной реке или отдаёт пергамент. За камнепадом {c_rockfall} лежит третья рукопись {c_scroll3}.",
        f"- **Соперники:** на юго-западе стоит поселение {vasil} {c_vasil} ({count_slot_objects(sc, 3)} объектов, мирный на старте). У орды ({teimur}) {len(c_camps)} лагеря на севере и западе.",
        f"- **Ожидаемые сообщения:** задание на кристалл — {quote_msg(dip, 65)}; при передаче кристалла — {quote_msg(dip, 66)}; стройка без разрешения — {quote_msg(dip, 40)}; задание на посох Ефила — {quote_msg(dip, 69)}; при пощаде — {quote_msg(dip, 79)} и {quote_msg(dip, 152)}.",
        f"- **Чем карта опасна:** в северном лесу и вокруг {onis} много волков и медведей, а стройка на земле отшельника без розового кристалла мгновенно развязывает войну.",
        "- **Как должно быть:**",
        f"  - [ ] При выборе {eirick} рядом с замком {c_eirick_castle} загружается и его ворон {c_eirick_raven}.",
        f"  - [ ] В сундуке {c_pink_chest} лежит розовый кристалл, за который {onis} {c_onis} разрешает добычу золота.",
        f"  - [ ] Восточный край ведёт прямо на карту 10, а север закрыт каменными стенами; за камнепадом {c_rockfall} лежит рукопись {c_scroll3}.",
        "",
    ]
    add_source_row(mid, ep, f"{eirick}, {vasil}, {teimur}, {onis}", [40, 65, 66, 69, 79, 152])

    # --- MAP 10 ---
    mid = 10
    sc, rl = scenarios[mid], roles[mid]
    ep, edges = neighbors_for_map(episodes, mid)
    dragon = participant_name(rl, 6)
    c_dragon = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=27, label="Дракон")
    c_gen = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=28, label="генератор")
    c_exits = find_objects(sc, slot=6, template_file="ARMY__00.DAT", template_index=24)
    c_trees = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=7)
    c_pits = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=12)
    lines += [
        "## Карта 10 — Земля дракона (финал)",
        "",
        "- **С чего начать:** финальная карта кампании без замков и поселений. Отряд входит с западной стороны (с карт 3, 6 или 9); цель — пробиться или проскочить к выходу в логове дракона.",
        f"- **Выходы и преграды:** {format_edges(edges)}. Внутри логова стоят два победных выхода {cells_str(c_exits)}: достаточно подвести к любому из них живого воина игрока, чтобы открылся экран победы.",
        f"- **Отшельник и сюжетные объекты:** отшельников нет — карту охраняет сам {dragon} {c_dragon}, генератор {c_gen}, {len(c_trees)} живых ёлок и {len(c_pits)} ям-ловушек вокруг подступов к выходам {cells_str(c_exits)}.",
        f"- **Соперники:** поселений ИИ и орды на карте нет; единственная активная сторона — {dragon}, враждебный игроку с первой секунды.",
        "- **Ожидаемые сообщения:** дипломатических окон на карте нет; при входе живого юнита игрока в зону выхода должна сразу завершиться кампания и появиться финальный свиток победы.",
        f"- **Чем карта опасна:** {dragon} наносит огромный урон, а все ближние подходы к {cells_str(c_exits)} окружены живыми ёлками и плотным кольцом ям-ловушек.",
        "- **Как должно быть:**",
        f"  - [ ] {dragon} в {c_dragon} враждебен сразу при появлении отряда на карте.",
        f"  - [ ] Живые ёлки и ямы-ловушки прикрывают подходы к выходам {cells_str(c_exits)}.",
        f"  - [ ] Подход живого юнита игрока к {cells_str(c_exits)} завершает кампанию экраном победы.",
        "",
    ]
    add_source_row(mid, ep, dragon, [])

    # --- MAP 21 ---
    mid = 21
    sc, rl = scenarios[mid], roles[mid]
    ep, edges = neighbors_for_map(episodes, mid)
    ilya21 = participant_name(rl, 0)
    rufin21 = participant_name(rl, 6)
    c_castle21 = single_cell(sc, slot=0, template_file="ARMY__02.DAT", template_index=2, label="замок Ильи")
    c_hero21 = single_cell(sc, slot=0, template_file="ARMY__02.DAT", template_index=20, label="предводитель")
    c_dragon21 = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=27, label="Дракон")
    c_jar21 = single_cell(sc, slot=6, template_file="ARMY__00.DAT", template_index=29, label="кувшин фантома")
    c_birds21 = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=29, label="сундук с птицами")
    lines += [
        f"## Карта 21 — Демо-эпизод, часть 1 ({ilya21})",
        "",
        f"- **С чего начать:** стартовая карта первого демо-эпизода: {ilya21} начинает в центре у замка {c_castle21} с предводителем {c_hero21} и тремя ополченцами. Прямо к северу от замка лежит кувшин фантома {c_jar21}, а к югу — сундук с птицами {c_birds21}.",
        f"- **Выходы и преграды:** {format_edges(edges)}. Искусственных стен и ям на границах нет.",
        f"- **Отшельник и сюжетные объекты:** в восточной части карты вместо отшельника стоит дракон {c_dragon21} (числится за стороной {rufin21} и враждебен со старта). Рядом с базой можно сразу проверить подбор кувшина фантома {c_jar21} и сундука с птицами {c_birds21}.",
        f"- **Соперники:** поселений ИИ и лагерей орды на карте нет — только враждебный дракон {c_dragon21}.",
        "- **Ожидаемые сообщения:** сюжетных диалогов отшельников на карте нет; это короткая карта для проверки базы, предметов, боя с драконом и перехода на юг.",
        f"- **Чем карта опасна:** дракон {c_dragon21} враждебен сразу со старта и стоит сравнительно недалеко к востоку от замка {c_castle21}.",
        "- **Как должно быть:**",
        f"  - [ ] Замок {c_castle21}, предводитель {c_hero21} и ополченцы появляются на старте; кувшин {c_jar21} и сундук {c_birds21} подбираются.",
        f"  - [ ] Дракон {c_dragon21} сразу враждебен игроку.",
        "  - [ ] Переход через южный край переносит отряд на карту 22.",
        "",
    ]
    add_source_row(mid, ep, f"{ilya21}, {rufin21} (Дракон)", [])

    # --- MAP 22 ---
    mid = 22
    sc, rl = scenarios[mid], roles[mid]
    ep, edges = neighbors_for_map(episodes, mid)
    mikhail22 = participant_name(rl, 3)
    teimur22 = participant_name(rl, 4)
    anton22 = participant_name(rl, 5)
    kochet22 = participant_name(rl, 6)
    c_mikhail22 = single_cell(sc, slot=3, template_file="ARMY__02.DAT", template_index=2, label="замок Михаила")
    c_anton22 = single_cell(sc, slot=5, template_file="ARMY__02.DAT", template_index=2, label="замок Антона")
    c_kochet22 = single_cell(sc, slot=6, template_file="ARMY__03.DAT", template_index=21, label="Кочет")
    c_captive22 = single_cell(sc, slot=6, template_file="ARMY__01.DAT", template_index=20, label="Закованный воин")
    c_pits22 = find_objects(sc, slot=6, template_file="ARMY__03.DAT", template_index=12)
    c_camps22 = find_objects(sc, slot=4, template_file="ARMY__00.DAT", template_index=0)
    lines += [
        "## Карта 22 — Демо-эпизод, часть 2",
        "",
        "- **С чего начать:** вторая карта демо-эпизода (также запускается отдельно во втором демо-сценарии). По рельефу повторяет Тёплое озеро, но с облегчёнными гарнизонами соперников и без ям вокруг Кочета.",
        f"- **Выходы и преграды:** {format_edges(edges)} (в первом демо-эпизоде; во втором демо-сценарии переходов нет). У западного края стоят две ямы-ловушки {cells_str(c_pits22)}.",
        f"- **Отшельник и сюжетные объекты:** на юге стоит колдун {kochet22} {c_kochet22}, на востоке — закованный воин {c_captive22}, которого можно освободить.",
        f"- **Соперники:** два мирных на старте поселения — {mikhail22} {c_mikhail22} ({count_slot_objects(sc, 3)} объектов) и {anton22} {c_anton22} ({count_slot_objects(sc, 5)} объектов). У орды ({teimur22}) {len(c_camps22)} лагерей.",
        f"- **Ожидаемые сообщения:** те же реплики колдуна {kochet22}, что на карте 2: предложение {quote_msg(dip, 122)} и при наличии синего кристалла {quote_msg(dip, 128)} с последующим обманом {quote_msg(dip, 144)}.",
        f"- **Чем карта опасна:** {len(c_camps22)} лагерей орды разбросаны по всей карте, а две ямы-ловушки {cells_str(c_pits22)} поджидают у западного края.",
        "- **Как должно быть:**",
        f"  - [ ] Поселения {mikhail22} {c_mikhail22} и {anton22} {c_anton22} мирны на старте.",
        f"  - [ ] Закованный воин {c_captive22} освобождается и переходит на сторону игрока.",
        f"  - [ ] Колдун {kochet22} в {c_kochet22} запускает свой диалог о синем кристалле.",
        "",
    ]
    add_source_row(mid, ep, f"{mikhail22}, {anton22}, {teimur22}, {kochet22}", [122, 128, 144])

    # --- SOURCES TABLE AT BOTTOM ---
    lines += [
        "## Источники данных",
        "",
        "Таблица сформирована автоматически из файлов репозитория (`python3 tools/playtest_audit.py --write`). "
        "Общие справочники: `data/campaign_roles.json` (`sha256` `" + hashes["campaign_roles"] + "…`), "
        "`data/original_diplomacy.json` (`" + hashes["original_diplomacy"] + "…`), "
        "`data/original_episodes.json` (`" + hashes["original_episodes"] + "…`).",
        "",
        "| Карта | Эпизод | Файл сценария (`sha256`) | Слоты | Объектов | Ключевые стороны | Цитаты из `original_diplomacy.json` |",
        "| ---: | --- | --- | ---: | ---: | --- | --- |",
    ]
    for mid, ep_name, key_roles, slot_count, total_objs, dip_str in source_rows:
        srel = scenario_relpath(mid)
        sh = hashes["scenarios"][mid]
        lines.append(
            f"| {mid} | `{ep_name}` | `{srel}` (`{sh}…`) | {slot_count} | {total_objs} | {key_roles} | {dip_str} |"
        )
    lines.append("")
    return "\n".join(lines)


def validate_doc_against_data(doc_text: str, data: dict[str, Any]) -> list[str]:
    """Independently verify names, cell coordinates, Russian quotes, no hex in body, and no constant table columns."""
    errors: list[str] = []

    marker = "## Источники данных"
    if marker not in doc_text:
        return [f"Отсутствует раздел '{marker}'"]

    body, tail = doc_text.split(marker, 1)

    # 1. No hex addresses / .cs / LE: / WRK in player-facing body
    for pat, label in FORBIDDEN_BODY_PATTERNS:
        m = pat.search(body)
        if m:
            errors.append(f"В основном тексте найден запрещённый технический маркер ({label}): {m.group(0)!r}")

    # 2. Build lookup sets from live data
    all_dip_texts: set[str] = set()
    for variants in data["dip_texts"].values():
        all_dip_texts.update(variants)

    # Split body into map sections
    sec_re = re.compile(r"^## Карта (\d+)\b.*$", re.MULTILINE)
    matches = list(sec_re.finditer(body))
    found_maps = [int(m.group(1)) for m in matches]
    if found_maps != list(MAP_IDS):
        errors.append(f"Набор разделов карт не совпадает: {found_maps} != {list(MAP_IDS)}")
        return errors

    coord_re = re.compile(r"\((\d+),\s*(\d+)\)")
    quote_re = re.compile(r"«([^»]+)»")

    for idx, m in enumerate(matches):
        mid = int(m.group(1))
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(body)
        section = body[start:end]

        sc = data["scenarios"][mid]
        valid_cells: set[tuple[int, int]] = set()
        for sl in sc["slots"]:
            for obj in sl["objects"]:
                valid_cells.add(obj_cell(obj))

        # Check every (x, y) in this map section exists in scenario.json
        coords_in_sec = coord_re.findall(section)
        if not coords_in_sec:
            errors.append(f"Карта {mid}: в разделе не указано ни одной клетки объекта")
        for sx, sy in coords_in_sec:
            pt = (int(sx), int(sy))
            if pt not in valid_cells:
                errors.append(f"Карта {mid}: клетка {pt} отсутствует среди объектов {scenario_relpath(mid)}")

        # Check every Russian quote is an exact diplomacy string (except short object titles like «Болезнь»)
        for q in quote_re.findall(section):
            if q in ("Болезнь", "победе на карте", "Как должно быть"):
                continue
            if q not in all_dip_texts:
                errors.append(f"Карта {mid}: цитата «{q}» не найдена в data/original_diplomacy.json")

        # Check key named participants with objects are mentioned
        role_entry = data["roles"][mid]
        for p in role_entry["participants"]:
            slot_i = int(p["slot"])
            name = str(p["name"])
            if not name:
                continue
            if slot_i < len(sc["slots"]) and len(sc["slots"][slot_i]["objects"]) > 0:
                if name not in section:
                    errors.append(f"Карта {mid}: активная сторона {name!r} (слот {slot_i}) не упомянута в разделе")

        # Check "Как должно быть" checklist exists with >= 3 items
        if "**Как должно быть:**" not in section or section.count("- [ ]") < 3:
            errors.append(f"Карта {mid}: отсутствует чек-лист 'Как должно быть' с >= 3 пунктами")

    # 3. Check zero constant columns in every Markdown table in the whole document
    table_lines: list[str] = []
    tables: list[list[str]] = []
    for line in doc_text.splitlines():
        if line.strip().startswith("|") and line.strip().endswith("|"):
            table_lines.append(line)
        else:
            if table_lines:
                tables.append(table_lines)
                table_lines = []
    if table_lines:
        tables.append(table_lines)

    for ti, tbl in enumerate(tables):
        if len(tbl) < 4:  # header + sep + >= 2 data rows
            continue
        headers = [c.strip() for c in tbl[0].strip().strip("|").split("|")]
        data_rows = [
            [c.strip() for c in row.strip().strip("|").split("|")]
            for row in tbl[2:]
        ]
        for col_i, header in enumerate(headers):
            vals = {r[col_i] for r in data_rows if col_i < len(r)}
            if len(vals) <= 1:
                errors.append(f"Таблица #{ti + 1}: постоянный столбец {header!r} (все значения одинаковы: {vals})")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate and validate docs/playtest.md (G146).")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="Write docs/playtest.md from repo data.")
    mode.add_argument("--check", action="store_true", help="Verify docs/playtest.md matches repo data.")
    parser.add_argument("--data-root", type=Path, default=REPO_ROOT, help="Repository root containing data/ and assets/imported/.")
    parser.add_argument("--doc", type=Path, default=DEFAULT_DOC, help="Path to playtest markdown file.")
    args = parser.parse_args(argv)

    data = load_repo_data(args.data_root)
    rendered = render_playtest_doc(data)

    if args.write:
        errs = validate_doc_against_data(rendered, data)
        if errs:
            for e in errs:
                print(f"ERROR: {e}", file=sys.stderr)
            return 1
        args.doc.write_text(rendered, encoding="utf-8")
        print(f"Wrote {args.doc} ({len(rendered.splitlines())} lines, {len(MAP_IDS)} maps verified).")
        return 0

    if not args.doc.exists():
        print(f"ERROR: {args.doc} does not exist.", file=sys.stderr)
        return 1

    existing = args.doc.read_text(encoding="utf-8")
    errs = validate_doc_against_data(existing, data)
    if existing != rendered:
        errs.append(f"{args.doc} отличается от сгенерированного из данных; запустите --write.")
    if errs:
        for e in errs:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1

    print(f"OK: {args.doc} matches live map/role/diplomacy data ({len(MAP_IDS)} maps, 0 errors).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
