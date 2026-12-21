#!/usr/bin/env python3
"""C117: render the ordinary-mode integration diagnostic; never label blockers a playable campaign."""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/campaign-walk.json"
DOC = ROOT / "docs/campaign-walk.md"


def validate(data):
    episode = json.loads((ROOT / "assets/imported/campaign/game_epi.json").read_text())
    grid = episode["maps"]
    edges = set()
    for y, line in enumerate(grid):
        for x, source in enumerate(line):
            for dx, dy in [(0, -1), (1, 0), (0, 1), (-1, 0)]:
                nx, ny = x + dx, y + dy
                if 0 <= ny < len(grid) and 0 <= nx < len(line) and grid[ny][nx] != source:
                    edges.add((x, y, nx, ny))
    if data["formatVersion"] != 1 or len(data["starts"]) != 3:
        raise ValueError("Incomplete start diagnostics")
    if {s["hero"] for s in data["starts"]} != {"Олег", "Игорь", "Эйрик"} or not all(
        s["ordinary"] for s in data["starts"]
    ):
        raise ValueError("Expected three heroes in ordinary mode")
    for s in data["starts"]:
        expected = episode["participants"][s["heroRecord"]]
        x, y = expected["place"]
        if s["hero"] != expected["name"] or s["expectedPlace"] != [x, y] or s["expectedMap"] != grid[y][x]:
            raise ValueError("Hero start expectation does not match decoded GAME.EPI")
    for hero in ["Олег", "Игорь", "Эйрик"]:
        rows = [r for r in data["rows"] if r["hero"] == hero]
        if len(rows) != len(edges) or {tuple(r["from"] + r["to"]) for r in rows} != edges:
            raise ValueError(f"Incomplete or duplicate border diagnostics for {hero}")
        for r in rows:
            x, y = r["from"]
            nx, ny = r["to"]
            if r["fromMap"] != grid[y][x] or r["toMap"] != grid[ny][nx]:
                raise ValueError("Expected border does not match GAME.EPI")
    return len(edges)


def render(data):
    edges = validate(data)
    rows = data["rows"]

    def text(value):
        return str(value).replace("|", "\\|").replace("\n", " ")

    def vector(value):
        return ",".join(str(v) for v in value) if value else "—"

    loaded = sum(r["result"] == "карта загружена" for r in rows)
    exceptions = sum(r["result"] == "исключение" for r in rows)
    unreachable = sum(r["result"] == "не достигнута исходная карта" for r in rows)
    lines = [
        "# C117. Поход в обычном режиме: диагностический прогон",
        "",
        "[Режим campaign-walk](../tests/CampaignWalkChecks.cs), [снимок результата](../tests/fixtures/campaign-walk.json), "
        "[генератор отчёта](../tools/campaign_walk_report.py). Защищённые игровые файлы не менялись.",
        "",
        f"Три героя, {edges} направленных границ на героя, всего {len(rows)} строк. "
        f"Нужная карта загружена в {loaded} строках; исключений {exceptions}; исходная карта недоступна в {unreachable}. "
        "Строки недоступных границ явно сохраняются. **PASS режима означает полноту диагностики, а не готовность кампании.**",
        "",
        "## Как выполнен прогон",
        "",
        "Создаётся настоящая scenes/skirmish.tscn с GameSession.TestMode=false, выбранными HeroName/HeroRecord и NewGame=true. "
        "Игра не тикает автоматически: сцена вложена в TestRunner, ProcessMode=Disabled. "
        "Стенд помещает существующего предводителя в неводную клетку нужного края и вызывает штатную CheckBorderCrossing "
        "(Travel→SendToMap→Restart→ReceiveFromMap). Поиск пути к краю, бой, прохождение событий и время кадров не проверяются. "
        "TravelTo/F2 и бессмертие не используются.",
        "",
        "Кандидаты края перебираются от середины; предпочтительна точка, у которой место прибытия на целевой карте "
        "проходит перенесённую OriginalCreationPlacement.Probe по настоящей местности с пустой занятостью. "
        "Это выбор входа стенда: реальные препятствия, поиск свободного места и размещение проверяет сам ReceiveFromMap. "
        "При единственном живом герое дополнительно проверяется, что Travel выделил именно пришедшего героя; "
        "оставшийся предводитель исходного сценария не считается успешным переносом.",
        "",
        "Обход с контрольными сохранениями покрывает все соседние клетки GAME.EPI с различными номерами карт, включая возвраты. "
        "После доступного перехода вызываются те же SaveGame/LoadGame, что привязаны к F5/F9; до следующей ветви загружается "
        "контрольное сохранение исходного места. Если первый блокер мешает дойти до места, последующие границы отмечены недоступными. "
        "Это диагностика ветвей, не заявление о непрерывном прохождении кампании.",
        "",
        "VerifyState для 0x11 сравнивает снимок порта с его собственным F5. Совпадение этого снимка не доказывает "
        "восстановление ранее покинутой карты из оригинальной записи (место,0x11); это отдельный C120.",
        "",
        "Проверены байты объекта и половина казны в сохранённом ArrivalFile (место,0x22): размер DAT[0], координаты, "
        "штатно сброшенные поля 103EC, все остальные байты, ключ фактического назначения и прежнее место в заголовке участника. "
        "Правила 103EC/10802 ранее сверены с Unicorn: "
        "[передача](../tests/OriginalCampaignTransferChecks.cs), [прибытие](../tests/OriginalCampaignArriveChecks.cs), "
        "[описание](campaign-transition.md). Новый прогон исполняет порт, не повторяет native-оракул этих функций. "
        "Разница ожидаемой и фактической позиции после прибытия сама по себе допустима: 10AD2 ищет свободное место и ограничивает координаты.",
        "",
        "Сохранения и настройки изолированы: создаётся собственный временный каталог, выбирается незанятый номер слота; "
        "существующие слоты не удаляются. В конце новые файлы удаляются, глобалы GameSession/MapAssets восстанавливаются. "
        "Данные строк: казна — металл/дерево/золото, войска — число живых объектов команды игрока (включая здания).",
        "",
        "## Новая игра",
        "",
        "| Герой | Ожидалась карта/место GAME.EPI | Фактическая карта | Слот игрока | Живых предводителей | Казна |",
        "|---|---|---:|---:|---:|---|",
    ]
    for s in data["starts"]:
        lines.append(
            f'| {s["hero"]} | {s["expectedMap"]} / {vector(s["expectedPlace"])} | {s["actualMap"]} | {s["playerSlot"]} | {s["heroes"]} | {vector(s["stores"])} |'
        )
    lines += ["", "## Блокеры", ""]
    source_wrong = [r for r in rows if r['transferSource'] and r['transferSource'] != r['from']]
    if source_wrong:
        values = sorted({tuple(r['transferSource']) for r in source_wrong})
        lines.append(f'- **Прежнее место в 0x22:** не совпало в {len(source_wrong)} строках; записано {values}. '
                     'Skirmish.CampaignMemory копирует исходное GAME.EPI, но не подставляет текущее CampaignPlace в DS:1CC7/1CC8. '
                     '103EC сохраняет это значение в заголовок участника; 10802 затем использует его для чтения таблиц покинутой карты.')
    lines.append(f'- **Объект/казна 0x22:** объект совпал в {sum(r["transferObject"] for r in rows)} из {len(rows)}, '
                 f'половина казны — в {sum(r["transferMoney"] for r in rows)}. '
                 'Смена ключа и ошибочное прежнее место показаны отдельно: это ошибки обвязки, а не повреждение тела объекта.')
    for s in data["starts"]:
        if s["actualMap"] != s["expectedMap"]:
            lines.append(
                f'- **Старт {s["hero"]}:** ожидалась карта {s["expectedMap"]}, фактически {s["actualMap"]}. '
                "SkirmishMain._Ready/Restart не применяют выбранный HeroRecord к карте/PlayerSlot; см. C121."
            )
    for result in sorted({r["result"] for r in rows} - {"карта загружена", "не достигнута исходная карта"}):
        selected = [r for r in rows if r["result"] == result]
        examples = "; ".join(
            f'{r["hero"]} {r["fromMap"]}→{r["toMap"]}: {r["error"] or r["actualMap"]}' for r in selected[:3]
        )
        lines.append(f"- **{text(result)}:** {len(selected)} строк. {text(examples)}")
    for field, good, unused, label in [
        ("transfer", "совпало: объект и половина казны", "не читалась", "0x22"),
        ("reload", "совпало", "не выполнялась", "F5/F9"),
        ("state11", "побайтно совпало", "не проверялась", "0x11"),
    ]:
        failed = [r for r in rows if r[field] not in [good, unused]]
        if failed:
            kinds = "; ".join(sorted({r[field] for r in failed}))
            lines.append(f"- **{label}:** несовпадения в {len(failed)} строках: {text(kinds)}.")
    lines += [
        "",
        "## Все границы",
        "",
        "| Герой | Карты / места | Итог (фактическая карта) | Прибытие ожидаемое → фактическое | Казна до / 0x22 / после | Объекты до→после | 0x22 | F5/F9; 0x11 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        route = f'{r["fromMap"]} ({vector(r["from"])}) → {r["toMap"]} ({vector(r["to"])})'
        result = r["result"] + (f' ({r["actualMap"]})' if r["actualMap"] else "")
        if r["error"]:
            result += ": " + r["error"]
        lines.append(
            f'| {r["hero"]} | {route} | {text(result)} | {vector(r["expectedArrival"])} → {vector(r["arrived"])} | '
            f'{vector(r["beforeStores"])} / {vector(r["transferStores"])} / {vector(r["afterStores"])} | '
            f'{r["beforeUnits"]}→{r["afterUnits"]} | {text(r["transfer"])} | {text(r["reload"])}; {text(r["state11"])} |'
        )
    lines += [
        "",
        "## Что сделать Claude",
        "",
        "Исправлять блокеры в порядке: старт героя (SkirmishMain._Ready/Restart), восстановление покинутой карты "
        "(Travel/Arrive и запись места 0x11, C120), переходы с повторяющимися номерами карт "
        "(CheckBorderCrossing и BeginBattle используют CampaignEpisode.PlaceOf вместо текущего места кампании), "
        "передачу текущего места в Skirmish.CampaignMemory перед 103EC, затем несовпадения "
        "F5/F9 и 0x22 из таблицы. После каждой правки повторять campaign-walk; уменьшение числа блокеров должно быть видно в новом снимке. "
        "Выбор входа стенда проверяет местность обеих сторон, полноценное достижение края юнитом остаётся игровой проверкой. "
        "C118/C119 проверят сценарные события и окончания; этот диагностический прогон их не заменяет.",
        "",
        "Генерация: `python tools/campaign_walk_report.py --input build/c117/campaign-walk.json --write`; "
        "актуальность документа: `python tools/campaign_walk_report.py --check`.",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, default=FIXTURE)
    p.add_argument("--write", action="store_true")
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    data = json.loads(a.input.read_text())
    document = render(data)
    if a.write:
        FIXTURE.write_text(
            json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8"
        )
        DOC.write_text(document, encoding="utf-8")
    if a.check and DOC.read_text() != document:
        raise SystemExit("C117 report is stale")
    print(f'{len(data["starts"])} heroes / {len(data["rows"])} border rows')
