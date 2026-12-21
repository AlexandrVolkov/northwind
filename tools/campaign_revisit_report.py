"""Render C120 native contract and ordinary-scene observations; no success claims from diagnostics."""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def render(native, scene):
    rows = scene["rows"]
    revisits = [r for r in rows if r["visited"]]
    restored = sum(r["restored"] for r in revisits)
    lines = [
        "# C120. Возврат на посещённую карту",
        "",
        "Оригинал сохраняет состояние каждого места отдельно; обычная сцена порта проверена после исправления старта героев (B01, 21.12). Возврат в порте ещё не исправлен (B02).",
        "",
        f"Нативный набор: {len(native['rows'])} фаз, карты 1/2/3, игроки 0/1/2. Один общий контейнер на игрока; запись трёх разных 0x11 и повторное чтение из новой памяти. Реальные 3396 → 2D9E/FC63 → FAB4/10CA0, без заглушек игровых процедур, только DOS/DPMI.",
        "",
        f"Обычная сцена: {len(rows)} границ, достигнуто {scene['reached']}. Повторных прибытий {len(revisits)}, здоровье и клетка восстановлены вместе в {restored}. Наличие записи 0x11 покинутого места — {sum(r['state11Source'] for r in rows)}/{len(rows)}. PASS режима означает полноту диагностики, а не готовое восстановление.",
        "",
        "| Герой | Переход | Повтор | HP ожидалось / стало | Клетка ожидалась / стала | 0x11 старого места | Восстановлено / ошибка |",
        "|---|---|---|---|---|---|---|",
    ]

    def pair(a, b):
        return "—" if a is None else f"{a} / {b}"

    for r in rows:
        error = r["error"] or ("да" if r["restored"] else "нет" if r["visited"] else "первый визит")
        lines.append(
            f"| {r['hero']} | {r['from']} → {r['target']} (стала {r['actualMap']}) | {'да' if r['visited'] else 'нет'} | {pair(r['expectedHealth'],r['actualHealth'])} | {pair(r['expectedCell'],r['actualCell'])} | {'есть' if r['state11Source'] else 'нет'} | {error} |"
        )
    lines += [
        "",
        "## Доказательство и границы",
        "",
        "[Генератор](../tools/verify_campaign_revisit.py), [нативная фикстура](../tests/fixtures/campaign-revisit.json), [C#-повтор](../tests/CampaignRevisitChecks.cs), [обычная сцена](../tests/CampaignRevisitSceneChecks.cs), [наблюдения сцены](../tests/fixtures/campaign-revisit-scene.json), [проверки](../tests/test_campaign_revisit.py).",
        "",
        "Ключ равен 11h | x<<16 | y<<24. Для каждого игрового слота на настоящих картах сначала меняются ресурс участника, здоровье первого объекта непустой цепочки, первая клетка и байт тумана, население блока армии и камера. Три записи существуют одновременно; возвраты читают ранние записи, а не только последнюю. Сравниваются весь контейнер SHA-256, 13 сохраняемых блоков, снимок текущего региона, камера и последовательность файлов/выделений. Все изменённые пять полей на повторном чтении совпали. Запись после повторного чтения оставляет весь контейнер без изменений.",
        "",
        "Это синтетическая последовательность обращений к местам 1,2,3,1,2,3; соседство и реальное движение в ней не моделируются. В обычной сцене пройдены пути 1→2→3→2→3→2→1 (Олег), 7→8→9→8→9→8→7 (Игорь), 9→8→7→8→7→8→9 (Эйрик) через CheckBorderCrossing, без F2, TravelTo, F9 и автоматических тиков. На первом визите меняются здоровье существующего стационарного объекта и первая клетка; координаты предводителя только подводятся к допустимому краю. Входящие войска/казна 0x22 не приравниваются к полному снимку карты.",
        "",
        "C# использует прежние OriginalScenarioLoad, OriginalSaveLoad.ReadMap, OriginalStateWriter и OriginalCampaignRegions.Snapshot. Тестовый мост четырёх областей LE:3 совпадает с [C101](scenario-campaign-roundtrip.md); это не производственная привязка писателя. ScenarioWriterDos получил необязательный начальный файл вместо всегда нового; старые проверки сохраняют прежний вызов и поведение. Нового игрового формата или параллельного сохранения нет.",
        "",
        "Мутации с валидным возвратом: FAE8 (длина участников F50→F4F), FCDB (клеточная камера >>5→>>4), 10D52 (поле ресурса снимка +4B→+4F). Каждая меняет результат; ошибки исполнения не считаются обнаружением. Исходные объекты после намеренных изменений не тикают, это проверка сохранности байтов, а не естественно развившаяся миссия.",
        "",
        "## Что сделать Claude",
        "",
        "В SkirmishMain.Travel после успешной отправки выполняются только Campaign.Snapshot и Campaign.Write, затем Restart и ReceiveFromMap. Здесь нет записи полного состояния покинутой карты 0x11 и выбора ReadMap перед переинициализацией посещённого места. Сводка региона 0x99 не заменяет туман, клетки, объекты, маршруты и блоки армии из 0x11. F5 текущей карты проверяет другой путь и не доказывает возврат.",
        "",
        "Подключить производственный писатель перед освобождением карты после SendToMap; при прибытии сначала искать 0x11 места и загружать его, а новую 2D9E выполнять только при отсутствии. После восстановления применить входящий 0x22. Согласовать раздельную память/FS с настоящим загрузчиком и перенос состояния участников: тестовый мост C101 не объявляется готовым игровым адаптером. Сохранить прошлые тесты F5/F9 и диагностический C117, включая двойного предводителя карты 1. Другие временные части сохранения описаны в [continuation.md](continuation.md).",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--scene", type=Path)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    target = ROOT / "tests/fixtures/campaign-revisit-scene.json"
    if a.scene:
        target.write_text(a.scene.read_text())
    result = render(
        json.loads((ROOT / "tests/fixtures/campaign-revisit.json").read_text()),
        json.loads(target.read_text()),
    )
    report = ROOT / "docs/campaign-revisit.md"
    if a.check:
        if report.read_text() != result:
            raise SystemExit("C120 report is stale")
        print("C120 report is up to date")
    else:
        report.write_text(result)
