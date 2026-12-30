#!/usr/bin/env python3
"""G76: generate docs/adapters-undocumented.md covering every adapter marked 'не описан'
in docs/adapter-registry.md, without modifying docs/continuation.md."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
REGISTRY_MD = ROOT / "docs" / "adapter-registry.md"
OUT_DOC = ROOT / "docs" / "adapters-undocumented.md"

# Curated technical descriptions keyed by (file, symbol). No guesses: uncertain items are marked disputed=True.
CATALOG: dict[tuple[str, str], dict[str, Any]] = {
    ("scripts/CampaignState.cs", "Count"): {
        "port": "Считает обновления мира, сыгранные в кампании (`Counter`): часы записи, оставшейся от сохранения версии 5. Таблицу регионов не меняет.",
        "origin": "`LE:1 10BD4`, `110C8` (в оригинале их никто не зовёт)",
        "player": "Не видно: рост регионов и победа по регионам убраны 26.12.",
        "replace": "Удалить счётчик, когда сохранения версии 5 перестанут поддерживаться.",
        "disputed": False,
    },
    ("scripts/CampaignWindowFont.cs", "Draw"): {
        "port": "Шрифт окон кампании рисует сдвиг `[1F10]` (команда `7Eh`); если атласа для сдвига нет — рисует базовыми цветами.",
        "origin": "`LE:1 6C66`, `6C6D`, `6BA3`",
        "player": "Возможен другой оттенок текста при редком значении сдвига `[1F10]`.",
        "replace": "Доэкспортировать все атласы сдвигов в `tools/campaign_window_assets.py`.",
        "disputed": False,
    },
    ("scripts/OriginalHud.cs", "DrawBar"): {
        "port": "Вертикальные шкалы здоровья и опыта рядом с портретом заполняются снизу вверх (исключение пользователя 22.11).",
        "origin": "`LE:1` шкала статуса (`OriginalStatusBarRules`)",
        "player": "Полоски здоровья/опыта расположены вертикально, а не горизонтально.",
        "replace": "Исключение пользователя — не заменять без нового решения.",
        "disputed": False,
    },
    ("scripts/OriginalUnitActions.cs", "FC74C"): {
        "port": "Отладочная процедура `C74C` рисует 4 числа и ждёт нажатия клавиши `[1C35]` через вызов `3DF2` хоста.",
        "origin": "`LE:1 C74C` (`AC23`, `3DF2`)",
        "player": "В обычной игре не вызывается (только отладочный путь).",
        "replace": "Заменить ожидание хоста на общую петлю прерываний/ввода, если `C74C` понадобится.",
        "disputed": True,
    },
    ("scripts/OriginalWorldStep.cs", "OriginalWorldStep"): {
        "port": "Обёртка одного шага мира `319F..3221` для проверок, использующая адаптер сервисов таймера.",
        "origin": "`LE:1 319F..3221`",
        "player": "Не видна в игре (только прогоны/сверки).",
        "replace": "Свести вызовы служб к реальному `IUnitActionWorld` шага мира.",
        "disputed": False,
    },
    ("scripts/Skirmish.cs", "MirroredTarget"): {
        "port": "Зеркалит поле `+1C` цели между последним обновлением мозга оригинала и портовым полем `Target`.",
        "origin": "`OBE +0x1C` (`8227`)",
        "player": "Убирает рассинхрон цели, пока `Target` ещё существует.",
        "replace": "Удалить `Target` целиком и читать/писать только `Record[0x1C..0x1F]`.",
        "disputed": False,
    },
    ("scripts/SkirmishActionWorld.cs", "Call"): {
        "port": "На каждую срубленную нагрузку леса `123D3` вызывает `FellOnWorkers` (падающее дерево может задеть рабочего — решение пользователя 22.11).",
        "origin": "`LE:1 123D3` (груз `AL = 3`)",
        "player": "Вероятностная гибель рабочего от падающего дерева (1 %).",
        "replace": "Исключение пользователя — оставить до смены правила.",
        "disputed": False,
    },
    ("scripts/SkirmishAi.cs", "SkirmishLabWorld"): {
        "port": "Адаптер мира строителя для `AD5F` / `A758`: тайминг постановки здания и обновление дерева происходят сразу.",
        "origin": "`LE:1 AD5F`, `A758`",
        "player": "Возможен сдвиг в 1 такт между закладкой здания и обновлением дерева.",
        "replace": "Перенести вызов регистрации и обновления дерева в точное место скрипта.",
        "disputed": False,
    },
    ("scripts/SkirmishBorder.cs", "TypeTree"): {
        "port": "Сохраняет дерево изобретений игрока при уходе с карты в служебную запись `0x7003` файла кампании.",
        "origin": "`LE:1 10A1E..10AD0` (запись `(прежнее место, 0x11)`)",
        "player": "Не заметно (изобретения сохраняются между картами).",
        "replace": "Читать таблицы армий из настоящей записи `(place, 0x11)`.",
        "disputed": False,
    },
    ("scripts/SkirmishBridge.cs", "BridgeEnd"): {
        "port": "Вторая точка моста привязывается к длинной оси (горизонталь/вертикаль).",
        "origin": "`LE:1 69FE` (линия моста)",
        "player": "Диагональный мост нельзя протянуть — только по осям.",
        "replace": "Проверить диагональные линии `69FE` в Unicorn и снять привязку к оси, если оригинал их допускает.",
        "disputed": True,
    },
    ("scripts/SkirmishCampaign.cs", "ArrivalFile"): {
        "port": "Повторяет приход `OriginalCampaignArrive.Arrive` из сохранённого образа файла кампании; создаёт актёров из скопированных байтов.",
        "origin": "`LE:1 10802`, `A758`",
        "player": "Сохранение/загрузка после перехода между картами сохраняют пришедшие юниты.",
        "replace": "Убрать промежуточный `ArrivalFile` после перехода на полную запись `(place, 0x11)`.",
        "disputed": False,
    },
    ("scripts/SkirmishCampaignMap.cs", "WindowOverMap"): {
        "port": "Проверяет свои окна порта вместо `L3[0]`, чтобы блокировать `9D87`; коды `28h, 2Eh, 32h, 33h` не хранятся.",
        "origin": "`LE:1 9D87`, `L3[0]`",
        "player": "Окна порта блокируют клики по карте, но не все 4 редких кода оригинала учтены.",
        "replace": "Синхронизировать флаг модального окна со всеми панелями оригинала.",
        "disputed": False,
    },
    ("scripts/SkirmishCheckpoints.cs", "ReturnFromDeath"): {
        "port": "После гибели предводителя обычная игра загружает автосохранение примерно пятиминутной давности (исключение по просьбе пользователя).",
        "origin": "`LE:1 44C0`",
        "player": "Поход не кончается; пункт «Гибель героя» окна «Экран» возвращает экран поражения оригинала.",
        "replace": "Оставить: решение пользователя (`docs/questions.md`, вопрос 5).",
        "disputed": False,
    },
    ("scripts/SkirmishCampaignMap.cs", "RecordMission"): {
        "port": "Снимок региона `10CA0` при `[1CA9] % 1000h == 0`; файл партии (`FEC6`) пишет рядом `Checkpoint`.",
        "origin": "`LE:1 9D39 → FEC6 → FAB4`, `10CA0`",
        "player": "Не заметно: автосохранение идёт в тот же момент.",
        "replace": "Не требуется: порядок сверен 26.12 (`docs/saves-in-play.md`).",
        "disputed": False,
    },
    ("scripts/SkirmishBirds.cs", "StepAdapterBird"): {
        "port": "Только при `BIRD_BRAIN=0` (диагностика): птица раз в 64 обновления выбирает случайную точку в 10 клетках. В игре не работает.",
        "origin": "`LE:1 12B29` (состояние 0 птицы), уже перенесён и включён",
        "player": "Не видно: по умолчанию птиц ведёт код оригинала.",
        "replace": "Удалить вместе с переключателем `BIRD_BRAIN`.",
        "disputed": False,
    },
    ("scripts/Skirmish.cs", "SafeFind"): {
        "port": "Если поиск пути `73F5` упирается в предел операций (бесконечный контур `75A5`, когда клетка под идущим стала запрещённой), это считается «пути нет»: юнит стоит и ищет снова.",
        "origin": "`LE:1 73F5`, `75A5`, `7D4C`",
        "player": "Оригинал в этом случае зависает навсегда; порт раньше бросал исключение и останавливал шаг мира. Теперь игра идёт дальше (docs/route-failure.md, C155).",
        "replace": "Не заменять: у оригинала здесь нет конечного поведения.",
        "disputed": False,
    },
    ("scripts/SkirmishCaptives.cs", "ReviveBewitched"): {
        "port": "При падении Заговоренного (`ARMY__01:19`, `+32 != 0`) он заново встаёт рядом по `E69`, старое тело падает.",
        "origin": "`ARMY__01.WRK E69`, `10AD2`",
        "player": "Неуязвимость пленника работает, но тайминг очистки клеток может отличаться от удара оригинала.",
        "replace": "Очищать клетки и проверять возрождение строго в том же шаге, что `DEF`/`E69`.",
        "disputed": True,
    },
    ("scripts/SkirmishEconomy.cs", "ProbeEconomyBuilding"): {
        "port": "Лесопилки и шахты можно строить в любом месте карты; остальные здания — в радиусе замка (исключение пользователя 22.11).",
        "origin": "проверка площадки строительства around castle",
        "player": "Упрощённая постановка лесопилок и шахт у дальних лесов/жил.",
        "replace": "Исключение пользователя — не менять без решения.",
        "disputed": False,
    },
    ("scripts/SkirmishEffects.cs", "IEffectCursor"): {
        "port": "Оболочка пула эффектов `9727`/`96CD` над массивом `EffectMemory` (записи `22h` Б) с адаптерами сервисов мира.",
        "origin": "`LE:1 9727`, `96CD`",
        "player": "Часть сервисов скриптов эффектов подключена не полностью (см. G48/G57).",
        "replace": "Доподключить недостающие типы эффектов и сервисы по оракулам G57.",
        "disputed": False,
    },
    ("scripts/SkirmishFlow.cs", "NearestFreeTree"): {
        "port": "Рабочий сам выбирает ближайшее свободное дерево по кольцам вместо ожидания одного дерева (исключение пользователя 22.11).",
        "origin": "рубка леса (`OriginalForestryRules`)",
        "player": "Рабочие не толпятся в ожидании одного ствола.",
        "replace": "Исключение пользователя — не менять без решения.",
        "disputed": False,
    },
    ("scripts/SkirmishFlow.cs", "TreeKillPercent"): {
        "port": "Шанс `1 %`, что срубленное дерево убьёт другого рабочего в той же клетке (исключение пользователя 22.11).",
        "origin": "урон падающего дерева",
        "player": "Вместо мгновенной смерти — вероятность `1 %`.",
        "replace": "Исключение пользователя — не менять без решения.",
        "disputed": False,
    },
    ("scripts/SkirmishFog.cs", "Pick"): {
        "port": "Над неисследованной клеткой курсор ничего не находит; чужой объект скрыт на лесной клетке или без бита `+20`.",
        "origin": "`LE:1 67BD..6867`",
        "player": "Поведение курсора повторяет оригинал, за исключением краевых адаптеров тумана.",
        "replace": "Сверить все ветви `67BD..6867` с `Skirmish.Pick` и убрать адаптерную прослойку.",
        "disputed": True,
    },
    ("scripts/SkirmishInventory.cs", "DrawManuscript"): {
        "port": "Полотно рукописи `448 px` (`WORK.SPR 388..399`) рисуется по центру более широкого окна карты порта.",
        "origin": "`LE:1 677F`, `E28F`",
        "player": "По бокам от свитка на широком экране видны поля.",
        "replace": "При фиксированном окне `448 px` оригинала адаптер не нужен; оставить при текущем макете.",
        "disputed": False,
    },
    ("scripts/SkirmishMain.cs", "_leaderRecorded"): {
        "port": "Флаг однократной записи гибели предводителя (`44C0`) и комментарий при нём.",
        "origin": "`LE:1 44C0`, `FEC6`",
        "player": "Не допускает повторного стирания записи участника в файле кампании.",
        "replace": "Заменить на проверку `Campaign.IsLost`.",
        "disputed": False,
    },
    ("scripts/SkirmishMain.cs", "PendingOrder"): {
        "port": "UI-режим ожидания клика для приказов `2` движение, `3` атака, `4` рубка, `8` шахта.",
        "origin": "режимы пера/прицеливания панели команд",
        "player": "Клик по карте применяет выбранный кнопкой приказ.",
        "replace": "Свести к оригинальным кодам команд панели (`OriginalHud` / `4E6F`).",
        "disputed": False,
    },
    ("scripts/SkirmishMain.cs", "ProcessBody"): {
        "port": "Вызов `9D39` в конце цикла кадра; счётчик `[1CA9]` стартует с `0` на каждой новой карте (после `#984` часы общие).",
        "origin": "`LE:1 9D39`, `[1CA9]`",
        "player": "При расхождении порядка `9D39` внутри кадра возможен сдвиг снимка на 1 обновление.",
        "replace": "Перенести вызов `9D39` в точную точку цикла `319F..3221` (сверить с `#984`).",
        "disputed": True,
    },
    ("scripts/SkirmishMain.cs", "ApplyPanelOrder"): {
        "port": "Место, которому порт отказал, оставляет приказ с панели взведённым и беззвучным.",
        "origin": "`LE:1 4D50`, `50F4`, `4938`",
        "player": "Щелчок «Идти» или «Рубить» по негодному месту не даёт звука, и можно щёлкнуть ещё раз.",
        "replace": "Принимать любое место, как `4D50` и `50F4`: звук 4, затем `4938` снимает режим.",
        "disputed": False,
    },
    ("scripts/SkirmishMain.cs", "OrderTimber"): {
        "port": "В смешанном отряде (рабочие + бойцы) рубить лес идут только рабочие по отдельности.",
        "origin": "`LE:1 50F4`, `53D3`, `B72D`",
        "player": "Игрок может послать смешанную рамку в лес — бойцы остаются на месте.",
        "replace": "Решить, нужно ли оставлять удобство порта или строго фильтровать кнопки по `B72D`.",
        "disputed": False,
    },
    ("scripts/SkirmishMain.cs", "StopAndMine"): {
        "port": "ПКМ по шахте сначала отдаёт рабочим «Стоять» (`B8A2`), чтобы отряд рубки перешёл к добыче (панель `53D3` шлёт голый приказ).",
        "origin": "`LE:1 1F653`, `206D5`, `B8A2`, `53D3`",
        "player": "Удобнее ПКМ: рабочие переключаются с леса на шахту сразу.",
        "replace": "Документировать как удобство порта или убрать для строгого соответствия `1F653`.",
        "disputed": False,
    },
    ("scripts/SkirmishMain.cs", "Each"): {
        "port": "Вспомогательный метод поюнитной раздачи приказа (предметы, рабочие смешанного отряда).",
        "origin": "команды отряда `50F4`/`53D3`",
        "player": "Работает для приказов, которых нет на кнопке смешанного отряда оригинала.",
        "replace": "Удалить после перевода всех приказов на групповые вызовы оригинала.",
        "disputed": False,
    },
    ("scripts/SkirmishMainSquads.cs", "SelectAlso"): {
        "port": "Поддержка `Shift+клик` для добавления/снятия юнита в отряде.",
        "origin": "выделение рамкой + `Enter` (`B616`)",
        "player": "Удобство порта: можно добирать отряд по одному юниту.",
        "replace": "Оставить как удобство порта либо перевести в список исключений пользователя.",
        "disputed": False,
    },
    ("scripts/SkirmishMainSquads.cs", "ResetSquads"): {
        "port": "После загрузки сохранения заново поднимает флаги над восстановленными из журнала отрядами.",
        "origin": "сохранение хранит флаги в образе мира",
        "player": "Флаги отрядов видны сразу после `F9`.",
        "replace": "Убрать после перехода на снимок состояния `(place, 0x11)`.",
        "disputed": False,
    },
    ("scripts/SkirmishPlayerSquads.cs", "FormSquad"): {
        "port": "Создаёт отряд с метками `B616` для `Ctrl+A` и `Shift` (в оригинале — только рамка и `Enter`).",
        "origin": "`LE:1 B616`",
        "player": "Позволяет собирать отряд через `Ctrl+A` и `Shift`.",
        "replace": "Классифицировать как удобство/исключение порта или ограничить рамкой.",
        "disputed": False,
    },
    ("scripts/SkirmishPlayerSquads.cs", "TickPlayerSquads"): {
        "port": "Запускает `1E837`/`1E83C` для блока игрока; при получении команды рабочий сбрасывает портовый `ClearPortJob`.",
        "origin": "`LE:1 1E837`, `1E83C`, `8227`",
        "player": "Гибрид: старые рабочие уступают управление записям оригинала при команде отряда.",
        "replace": "Удалить `ClearPortJob`, когда все рабочие будут вестись только `8227`.",
        "disputed": False,
    },
    ("scripts/SkirmishProduction.cs", "ScriptQueue"): {
        "port": "Определяет, ведёт ли очередь производства WRK-скрипт (старый адаптер ополченца замка уводит очередь в `TickProductionOf`).",
        "origin": "таблица найма WRK производителя",
        "player": "Ополченец в замке может идти не по скрипту, если остался старый путь.",
        "replace": "Убрать запасную ветку `TickProductionOf` после полного переноса найма замка.",
        "disputed": False,
    },
    ("scripts/SkirmishProduction.cs", "TickProductionOf"): {
        "port": "Ведёт очередь найма производителя, которого не ведёт его WRK-скрипт (`ScriptQueue`), на ходу здания в общем проходе 42BB.",
        "origin": "таблица найма WRK производителя, `LE:1 42BB`",
        "player": "Ополченец в замке может идти не по скрипту, если остался старый путь.",
        "replace": "Убрать вместе с `ScriptQueue` после полного переноса найма замка.",
        "disputed": False,
    },
    ("scripts/OriginalMenusCredits.cs", "NoDemo"): {
        "port": "Средняя маска экрана «От авторов» возвращает в главное меню со строкой «Демонстрация в порт не перенесена».",
        "origin": "`LE:1 1C9ED`, `18810`, `307F`, `DEMO1.DEM`",
        "player": "Нет показательной игры.",
        "replace": "Проиграть `DEMO1.DEM` (`OriginalDemoPlayback`) поверх экранов порта, когда мышь записи станет попадать в те же места.",
        "disputed": False,
    },
    ("scripts/SkirmishRufin.cs", "Sweep"): {
        "port": "Обход области территории мага `11C73` (`+63..+66` блока статистики `1EAD8`); до первой переписи углы нулевые `(0, 0)`.",
        "origin": "`LE:1 11C73`, `1EAD8`, `D7B1`",
        "player": "Соответствует оригиналу; адаптером помечен старый комментарий о последнем участнике `[6C6]-1`.",
        "replace": "Проверить, что `[6C6]-1` не жёсткий, и снять маркер `ADAPTER`.",
        "disputed": True,
    },
    ("scripts/SkirmishWorldSounds.cs", "SoundCentre"): {
        "port": "Середина вида для громкости звуков мира берётся по окну карты порта, какого бы размера оно ни было; звук играет проигрыватель Godot на шине своей стороны.",
        "origin": "`LE:1 13F93`, `14279`",
        "player": "На широком окне слышно столько же клеток от середины, сколько в оригинале, а видно больше.",
        "replace": "Не требует замены, пока окно порта больше оригинального (docs/world-sounds.md).",
        "disputed": False,
    },
    ("scripts/StubActionWorld.cs", "StubActionWorld"): {
        "port": "Базовый класс-заглушка `IUnitActionWorld`, бросающий исключение на непереопределённые службы.",
        "origin": "тестовая инфраструктура (не код оригинала)",
        "player": "Не используется напрямую в игровом процессе.",
        "replace": "Инфраструктура проверок — не требует замены.",
        "disputed": False,
    },
}


def parse_undocumented(registry_text: str | None = None) -> list[dict[str, str]]:
    text = registry_text if registry_text is not None else REGISTRY_MD.read_text(encoding="utf-8")
    sec = text.split("## Не описаны")[1].split("\n## ")[0]
    items: list[dict[str, str]] = []
    for m in re.finditer(r"-\s*`(scripts/[^`:]+):(\d+)`\s*\(`([^`]+)`,\s*([^)]+)\):\s*(.+)", sec):
        items.append(
            {
                "file": m.group(1),
                "line": m.group(2),
                "symbol": m.group(3),
                "kind": m.group(4),
                "snippet": m.group(5).strip(),
            }
        )
    return items


def render_report(items: list[dict[str, str]]) -> str:
    missing = [(i["file"], i["symbol"]) for i in items if (i["file"], i["symbol"]) not in CATALOG]
    disputed = [i for i in items if CATALOG.get((i["file"], i["symbol"]), {}).get("disputed")]

    lines = [
        "# Описания недокументированных адаптеров (G76, B17)",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/adapters_undocumented_audit.py --write`.",
        "Источник списка — раздел «Не описаны в `docs/continuation.md`» в [adapter-registry.md](adapter-registry.md).",
        "Сам `docs/continuation.md` не изменялся — готовый блок для вставки приведён внизу.",
        "",
        "## Итог",
        "",
        f"- Всего записей `не описан` в `adapter-registry.md`: **{len(items)}**.",
        f"- Покрыто каталогом описаний: **{len(items) - len(missing)}/{len(items)}**.",
        f"- Спорных / требующих проверки оригинала (без догадок): **{len(disputed)}**.",
        "",
        "## Полная таблица",
        "",
        "| `файл:строка` | Символ | Вид | Что делает порт | Оригинал (адрес) | Чем заметно игроку | Чем заменить |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for it in items:
        key = (it["file"], it["symbol"])
        info = CATALOG.get(key)
        if not info:
            lines.append(f"| `{it['file']}:{it['line']}` | `{it['symbol']}` | {it['kind']} | **НЕ ОПИСАН В КАТАЛОГЕ** | — | — | добавить описание |")
        else:
            flag = " *(спорный)*" if info["disputed"] else ""
            lines.append(
                f"| `{it['file']}:{it['line']}` | `{it['symbol']}`{flag} | {it['kind']} | {info['port']} | {info['origin']} | {info['player']} | {info['replace']} |"
            )

    lines.extend(["", "## Спорные случаи (без догадок)", ""])
    for it in disputed:
        info = CATALOG[(it["file"], it["symbol"])]
        lines.append(f"- **`{it['file']}:{it['line']}` (`{it['symbol']}`)** — {info['port']} Оригинал: {info['origin']}. Проверить: {info['replace']}")

    lines.extend(
        [
            "",
            "## Готовый блок для `docs/continuation.md`",
            "",
            "```markdown",
            "### Краткое описание адаптеров из очереди B17 (G76)",
            "",
        ]
    )
    for it in items:
        info = CATALOG.get((it["file"], it["symbol"]))
        if info:
            lines.append(f"- `{it['file']}` (`{it['symbol']}`, {it['kind']}): {info['port']} (ориг.: {info['origin']}). План: {info['replace']}")
    lines.extend(
        [
            "```",
            "",
            "## Что сделать Claude",
            "",
            "1. Перенести готовый блок (после проверки 6 спорных пунктов) в `docs/continuation.md`.",
            "2. Прогнать `python3 tools/adapter_registry.py --write` и `python3 tools/adapters_undocumented_audit.py --check`.",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate/check G76 docs/adapters-undocumented.md.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    items = parse_undocumented()
    rendered = render_report(items)
    if args.write:
        OUT_DOC.write_text(rendered, encoding="utf-8")
        print(f"wrote {OUT_DOC.relative_to(ROOT)} ({len(items)} items)")
        return 0
    if not OUT_DOC.exists() or OUT_DOC.read_text(encoding="utf-8") != rendered:
        print(f"{OUT_DOC.relative_to(ROOT)} is stale", file=sys.stderr)
        return 1
    print(f"G76 docs/adapters-undocumented.md is up to date ({len(items)} items)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
