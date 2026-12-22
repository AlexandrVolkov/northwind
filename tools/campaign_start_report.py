"""C121: show original starting places/armies against ordinary new-game observations."""

import argparse
from collections import Counter
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def kinds(objects):
    return ", ".join(
        f"{a}:{t}×{n}" for (a, t), n in sorted(Counter((o["army"], o["template"]) for o in objects).items())
    )


def render(native, scene):
    lines = [
        "# C121. Новая игра за трёх героев",
        "",
        "Обычный режим после исправления B01 (Claude, 21.12): `SkirmishMain.StartCampaign` берёт место героя из GAME.EPI, карту из таблицы мест и участника = номер записи.",
        "",
        "| Герой | Оригинал: карта / место / игрок | Порт: карта / место / игрок | Казна оригинал → порт | Объектов своего слота |",
        "|---|---|---|---|---|",
    ]
    for expected, actual in zip(native["rows"], scene["rows"]):
        s = expected["original"]
        p = s["participants"][s["player"]]
        lines.append(
            f"| {expected['hero']} | {s['map']} / {s['place']} / {s['player']} | {actual['map']} / {actual['place']} / {actual['player']} | {p['stores']} → {actual['stores']} | {len(p['objects'])} → {len(actual['objects'])} |"
        )
    lines += [
        "",
        "Каждый герой начинает на своей карте, на своём месте и за своего участника; состав и координаты его объектов совпадают с оригиналом (проверяет `campaign-start-scene`), кроме фантома Олега ARMY__03:3 — он ещё не создаётся (B07). Увеличение ресурсов 20× у игрока и 10× у ИИ — согласованное исключение пользователя (2.12). Это не побайтная идентичность оригиналу.",
        "",
        "## Стартовые объекты оригинала",
        "",
        "Числа ниже — индекс таблицы армии и индекс шаблона, не количество только бойцов. Включены здания и специальные объекты. Фермы Игоря — ARMY__02:9, ворон Эйрика — ARMY__03:8.",
        "",
        "| Герой | Состав оригинала | Состав обычной сцены |",
        "|---|---|---|",
    ]
    for expected, actual in zip(native["rows"], scene["rows"]):
        s = expected["original"]
        objects = s["participants"][s["player"]]["objects"]
        lines.append(f"| {expected['hero']} | {kinds(objects)} | {kinds(actual['objects'])} |")
    lines += ["", "| Герой | Замок x,y | Предводитель x,y |", "|---|---|---|"]
    for row in native["rows"]:
        s = row["original"]
        obj = s["participants"][s["player"]]["objects"]
        castle = next(o for o in obj if o["army"] == 2 and o["template"] == 2)
        hero = next(o for o in obj if o["army"] == 2 and o["template"] == 20)
        lines.append(f"| {row['hero']} | {castle['x']},{castle['y']} | {hero['x']},{hero['y']} |")
    lines += [
        "",
        "## Как проверено",
        "",
        "[Нативный генератор](../tools/campaign_start_oracle.py), [фикстура оригинала](../tests/fixtures/campaign-start-oracle.json), [C#-повтор и сцена](../tests/CampaignStartChecks.cs), [наблюдения сцены](../tests/fixtures/campaign-start-scene.json), [проверки](../tests/test_campaign_start.py).",
        "",
        "Из GAME.EPI берутся записи по +6+22·hero: первые 20 байт — имя в CP866 до FF, последние два — место. Таблица карт начинается с +166h. Имена и координаты сверяются с самим файлом и его SHA-256. Выбор героя передан стендом; окно ввода имени не воспроизводится заново (уже отдельная сверка OriginalNameLookup / C39).",
        "",
        "Нативная 3396 загружает эпизод и его модули; стенд устанавливает выбранный 1972 и место из записи героя, затем настоящая 2D9E с 26DD загружает карту. Использован хост C120 с необязательным наблюдателем; прежний маршрут и результаты C120 не меняются. В момент окончания 2D9E собираются все участники, ресурсы, полные цепочки объектов, флаги DAT, координаты, здоровье, SHA-256 каждой записи и всего блока участников. C# повторяет через существующий OriginalScenarioLoad и сравнивает всю структуру. G50/G58 использованы как уже проверенный контракт SCN→участники, их файлы не менялись.",
        "",
        "Два саботажа с валидным возвратом: 2F05 меняет исходное поле ресурса +15→+21, 2F08 меняет адрес назначения +18→+1C. Оба меняют исходные армии/ресурсы в трёх наблюдениях. Подмена +15→+19 оказалась нечувствительной (оба ресурса равны), заменена чувствительной мутацией, а не объявлена обнаруженной.",
        "",
        "Обычная сцена создаётся трижды с правильными GameSession.HeroRecord/именем и TestMode=false, без тиков и без TravelTo/F2. Захвачены реальная карта, место Battle.CampaignPlace, Rules.PlayerSlot, публичная и участническая казна и свои объекты. Временные пути изолированы; существующие слоты не удаляются, глобалы восстанавливаются. PASS диагностики подтверждает сбор наблюдений, не правильность всех трёх стартов.",
        "",
        "**Границы:** эталон до начала шагов миссии; начальная LE:3/часть окружения стенда остаётся синтетической по контракту C101. Вход 1E6C2 назначения характера игрока и последовательность меню в этот новый набор не входят. Сравнение сырого загрузчика не доказывает, что подключённый игровой ИИ/сохранение уже используют эту память. Полные записи объектов сравниваются между нативным и C#-загрузчиком, но не выдаются за побайтное совпадение с иной памятью Skirmish.",
        "",
        "## Состояние",
        "",
        "1. Сделано 21.12: старт, место, карта и участник; участник хранится в сцене (`SkirmishMain.PlayerSlot`) и берётся из правил сохранения, поэтому прежние сохранения Игоря и Эйрика (участник 0, карта 1) продолжаются по-старому.",
        "2. Осталось: фантом 3:3 Олега в (432,944), уже отмеченный C118.",
        "3. Копия вражеского поселения в слоте 1 карты 1 (адаптер наблюдения) остаётся только при игре за Олега; для Игоря и Эйрика там поселение Олега из сценария (B04).",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--scene", type=Path)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    target = ROOT / "tests/fixtures/campaign-start-scene.json"
    if a.scene:
        target.write_text(a.scene.read_text())
    value = render(
        json.loads((ROOT / "tests/fixtures/campaign-start-oracle.json").read_text()),
        json.loads(target.read_text()),
    )
    doc = ROOT / "docs/campaign-start.md"
    if a.check:
        if doc.read_text() != value:
            raise SystemExit("C121 report is stale")
        print("C121 report is up to date")
    else:
        doc.write_text(value)
