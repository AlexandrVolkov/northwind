# Испорченные и пропавшие файлы (G180)

Проверены все файлы настроек, сохранений и кампании в [`remake/RemakeSettings.cs`](../remake/RemakeSettings.cs), [`remake/CheatSettings.cs`](../remake/CheatSettings.cs), [`scripts/DisplaySettings.cs`](../scripts/DisplaySettings.cs), [`scripts/SkirmishMain.cs`](../scripts/SkirmishMain.cs), [`scripts/SkirmishReplay.cs`](../scripts/SkirmishReplay.cs), [`scripts/SkirmishCheckpoints.cs`](../scripts/SkirmishCheckpoints.cs), [`remake/ReturnPoints.cs`](../remake/ReturnPoints.cs), [`remake/RemakeState.cs`](../remake/RemakeState.cs) и [`scripts/CampaignState.cs`](../scripts/CampaignState.cs) на девяти отказах: файла нет, пустой, обрезан, из более новой игры, неизвестный ключ, число вне границ, только для чтения, диск полон, закрытие игры посреди записи.

---

## Матрица: файл → случай → что делает код → что увидит игрок

### 1. `user://remake.cfg` и клавиши (`RemakeSettings`, `KeySettings`, только ремейк)

| Случай | Что делает код | Что увидит игрок |
| --- | --- | --- |
| Файла нет | `ConfigFile.Load` возвращает ошибку и выходит; остаются значения по умолчанию | Обычный первый запуск с настройками по умолчанию |
| Пустой | `ConfigFile.Load` возвращает `Error.Ok`, ключей нет — берутся значения по умолчанию | Тихий сброс всех настроек и клавиш к умолчанию без сообщения |
| Обрезан / битый INI | `ConfigFile.Load != Error.Ok` — тихий выход без сброса ошибки; следующая правка перезапишет файл | Все настройки и клавиши тихо сбросятся к умолчанию без предупреждения |
| Из более новой игры | Неизвестные секции/ключи при чтении пропускаются; при следующем `Save()` записывается только текущий набор ключей | Настройки новой версии пропадут после любого сохранения настроек в старой |
| Неизвестный ключ (в т. ч. в `[keys]`) | Пропускается при `Load()`; стирается при следующем `Save()` | Ничего; остальные настройки сохраняются |
| Число вне границ | `size`: не в `Sizes` → `100`; `absence`: `Math.Clamp(..., 0, 2)`; `sound`: `Math.Clamp(..., 0, 100)`; дубликат клавиши в `[keys]` → `KeySettings.Read` сбрасывает **все 38 клавиш** к `Usual` | Размер/громкость/наказ безопасно подправятся; при одном конфликте клавиш тихо сбросятся все клавиши |
| Только для чтения | `file.Save(File)` возвращает ошибку `Error`, код возврат не проверяет | Настройки работают до выхода, после перезапуска тихо исчезают без сообщения |
| Диск полон | `file.Save(File)` возвращает ошибку, игнорируется; файл может стать усечённым | Изменения пропадают при следующем запуске без предупреждения |
| Закрытие посреди записи | `ConfigFile.Save` пишет напрямую поверх `remake.cfg` (без временного файла) | При обрыве файл обрезается → тихий сброс всех настроек при следующем запуске |

### 2. `user://cheats.txt` (`CheatSettings`, только ремейк)

| Случай | Что делает код | Что увидит игрок |
| --- | --- | --- |
| Файла нет | `FileAccess.FileExists` ложно → `Chosen = None` | Читы выключены |
| Пустой / обрезан / неизвестный ключ | `Enum.TryParse<SkirmishCheats>` возвращает `false` → `Chosen = None` | Читы тихо выключены без сообщения |
| Из более новой игры (новое имя флага) | `Enum.TryParse` падает на всей строке (даже если остальные флаги известны) → `Chosen = None` | Все читы тихо выключаются |
| Число вне границ (напр. `999999`) | `Enum.TryParse` в C# принимает любое целое число и ставит неизвестные биты в `Chosen` | Включаются случайные читы по младшим битам, плюс в `Skirmish.SetCheats` уходит мусорный флаг |
| Только для чтения / диск полон | `FileAccess.Open(File, Write)` возвращает `null` (`file?.StoreString`) — молча проглочено | Читы включаются на текущую сессию и тихо пропадают после перезапуска |
| Закрытие посреди записи | Прямая перезапись `cheats.txt` без временного файла | Файл обрезается → читы тихо сбрасываются |

### 3. `user://display.json` (`DisplaySettings`, порт и ремейк)

| Случай | Что делает код | Что увидит игрок |
| --- | --- | --- |
| Файла нет | `FileAccess.FileExists` ложно → значения по умолчанию (`1280×720`, окно) | Стандартное окно `1280×720` |
| Пустой / обрезан | `JsonSerializer.Deserialize` кидает `JsonException`, ловится `catch`, пишется только `GD.PushWarning` | Настройки экрана, ИИ и возврата тихо сброшены к умолчанию без показа в интерфейсе |
| Из более новой игры / неизвестный ключ | `System.Text.Json` пропускает лишние поля при чтении, при следующем `Save()` стирает их | Новые поля пропадут при сохранении из старой версии |
| Число вне границ (`Width`/`Height`) | `Resolutions.Contains(chosen) ? chosen : Resolutions[0]` | Безопасный откат на `1280×720` |
| Только для чтения / диск полон | `FileAccess.Open(File, Write)` → `null` (`file?.StoreString`) — игнорируется | Изменения действуют до выхода, после перезапуска тихо исчезают |
| Закрытие посреди записи | Прямая перезапись `display.json` без временного файла | Обрезанный JSON → тихий сброс всех настроек экрана при следующем запуске |

### 4. Сохранения F5 `game_NN.sav` и F2 `bak_NN.sav` (`SkirmishMain`, `SkirmishSave`, порт и ремейк)

| Случай | Что делает код | Что увидит игрок |
| --- | --- | --- |
| Файла нет | `LoadGame` ловит `InvalidDataException` от `SkirmishSave.Read`, проверяет `!File.Exists` | «Такого сохранения ещё нет.» (понятно) |
| Пустой | `OriginalSaveContainer.Find(0x7001)` ставит `Cf = true` → `InvalidDataException("No skirmish record in the save")` | «Загрузить не удалось: No skirmish record in the save» (английский текст) |
| Обрезан / битые длины | В `Read`: `size` из заголовка не ограничен (`OOM`); в `Decode`: отрицательная длина кидает **`OverflowException`**, битый JSON правил — **`JsonException`** (не ловятся `LoadGame`!); обрыв потока ловится как `EndOfStreamException` | **Падение игры** при битой длине/JSON или английское «Unable to read beyond the end of the stream.»; битый `Extra` (`RemakeState`) тихо сбрасывает журнал и статистику |
| Из более новой игры (`version > 38`) | `Decode` кидает `InvalidDataException("The version N of the save is not supported")`; более новый `Image` при той же `Version` отбрасывается и повторяется журнал | «Загрузить не удалось: The version N of the save is not supported» (английский текст, без подсказки обновить игру) |
| Неизвестный ключ / поле (`Switches`, `RulesJson`, `Extra`) | Лишние `Switches` пропускаются (`GetProperty(...)?.SetValue`), лишние поля `RulesJson` и `Extra` пропускаются `System.Text.Json` | Загружается нормально |
| Число вне границ (`MapNumber`, `Left`) | Несуществующий `MapNumber`: `LoadGame` пишет в лог «её файлов нет в проекте» и возвращает `false` (без `Notice`!). Битый `Left.Saved` падает при возврате на ту карту | При неверном `MapNumber` на экране ничего не появляется (сообщение только в логе); при битом `Left` — падение при переходе |
| Только для чтения | **При чтении:** `FileSaveDos` (`0x3d`) открывает с `FileAccess.ReadWrite` → **`UnauthorizedAccessException`**! **При записи:** `File.Delete(path)` кидает `UnauthorizedAccessException` (ловится в `SaveGame`) | Невозможно даже **загрузить** файл только для чтения («Access to the path … is denied»); при записи — техническая ошибка ОС |
| Диск полон | `SkirmishSave.Write` сначала **удаляет старый файл** (`File.Delete(path)`), затем `FileSaveDos` **глотает `IOException`** при `Write` (`r.Cf = true`) — `SaveGame` возвращает `true`! | Игрок видит **«Игра сохранена (F5).»**, хотя старое целое сохранение уже удалено, а на диске лежит обрезанный файл |
| Закрытие посреди записи | `SkirmishSave.Write` удаляет и пишет прямо в `game_NN.sav` / `bak_NN.sav` без временного файла | Старое сохранение потеряно, на диске обрывок |

### 5. Автосохранения (`return1..3` в ремейке; `auto`, `auto1..3` в порте) и места (`place1..6` в ремейке)

| Случай | Что делает код | Что увидит игрок |
| --- | --- | --- |
| Файла нет | `ReturnPoints.Read` возвращает `null` (место показывается как «Свободно»); `ReturnPoint` в порте пропускает | Пустой слот или отсутствие автосохранения |
| Пустой / обрезан / из более новой игры | В `ReturnPoints.Read`: `IOException`/`InvalidDataException`/`UnauthorizedAccessException` → карточка `"Файл не читается"`; **но** `OverflowException`/`JsonException` из `Decode` **не ловятся** → падение при открытии `F8`! Битый `.jpg` безопасно даёт `picture = null` | При `InvalidDataException` — «Файл не читается» (без причины); при битой длине/JSON — **падение прямо при нажатии F8** |
| Только для чтения | Чтение падает на `FileAccess.ReadWrite` → «Файл не читается». Запись: `ReturnPoints.Shift` (`File.Move`) и `Clear` (`File.Delete`) **без `try/catch`**; в порте `Checkpoint()`/`ShiftCheckpoints()`/`SaveBySlotKey()`/`LoadBackup()` (`File.Move`/`File.Copy`) тоже **без `try/catch`** | **Падение игры** при автосохранении каждые 5 минут, при сохранении в место, при новой кампании (`Clear`) или при выходе из миссии (`Checkpoint`) |
| Диск полон | В `SaveGame(fresh, ...)`: `FileSaveDos` глотает `IOException`, оставляя усечённый `return0`/`place0`/`auto_new` и возвращая `true`! Затем `Shift` двигает этот битый файл поверх `return1` / `placeN` / `auto`! | Ремейк говорит «Игра сохранена», затирая целое место `placeN` или сдвигая битый `return1` и выкидывая старое целое автосохранение `return3` |
| Закрытие посреди записи | Запись идёт через временный `return0`/`place0`/`auto_new`, затем `File.Move` (хорошо, если запись не была молча усечена `FileSaveDos`) | При обрыве на стадии записи временного файла прежние слоты остаются целы |

### 6. Запись кампании `campaign_NN.sav` (`CampaignState`, `SkirmishMain`, порт и ремейк)

| Случай | Что делает код | Что увидит игрок |
| --- | --- | --- |
| Файла нет | `Campaign.Read` возвращает `false` → `new CampaignState()`. Но при переходе между картами `File.ReadAllBytes(CampaignSavePath)` (`SkirmishMain.cs:167`) **без `try/catch`** | При загрузке сохранения без `Campaign` — тихий сброс прогресса кампании; при переходе с пропавшим файлом — **падение** |
| Пустой / обрезан / мусор | `Campaign.Read` проверяет `ds[0x1cc5] != Columns` и `box.Cf` → возвращает `false` → `new CampaignState()` | Тихий сброс карты похода, счётчика и флага победы без предупреждения |
| Только для чтения | `FileSaveDos` открывает на `ReadWrite`, а `LoadGame` (`SkirmishMain.cs:368`) вызывает `File.WriteAllBytes(CampaignSavePath, data.Campaign)` **вне `try/catch`** | **Падение игры** при старте, переходе, сохранении карты или загрузке сохранения |
| Диск полон / закрытие посреди записи | `Campaign.Write`/`WriteRegions` пишут поверх `campaign_NN.sav` напрямую через `FileSaveDos` (который глотает `IOException`) | Молча испорченный `campaign_NN.sav`; при следующем чтении — потеря данных похода |

---

## Список ошибок

### B01. F5 и F2 удаляют целое сохранение до записи нового, а `FileSaveDos` глотает `IOException` при полном диске — порт и ремейк (критично)
- **Где:** [`scripts/SkirmishReplay.cs`](../scripts/SkirmishReplay.cs) (`SkirmishSave.Write`, `FileSaveDos.Int21`), [`scripts/SkirmishMain.cs`](../scripts/SkirmishMain.cs) (`SaveGame`), [`scripts/SkirmishCheckpoints.cs`](../scripts/SkirmishCheckpoints.cs) (`SaveBackup`, `Checkpoint`), [`remake/ReturnPoints.cs`](../remake/ReturnPoints.cs) (`Save`, `SaveTo`).
- **Суть:** `SkirmishSave.Write` удаляет `path` (`File.Delete(path)`) до записи нового содержимого, и `F5`/`F2` передают туда конечный файл напрямую (при падении или полном диске старое сохранение уничтожено). Кроме того, `FileSaveDos.Int21` ловит `IOException` и не пробрасывает его наружу (`r.Cf = true`), из-за чего при полном диске `SaveGame` возвращает `true` и рапортует «Игра сохранена», оставляя обрезанный файл — в `ReturnPoints.Save`/`SaveTo` и `Checkpoint` этот обрезанный временный файл затем затирает целое место `placeN` или `return1`/`auto`.

### B02. Невозможно загрузить файл сохранения «только для чтения» — порт и ремейк (критично)
- **Где:** [`scripts/SkirmishReplay.cs`](../scripts/SkirmishReplay.cs) (`FileSaveDos.Int21`, ветка `0x3d`).
- **Суть:** DOS-открытие `0x3d` всегда открывает `FileStream` с `FileAccess.ReadWrite`, даже когда `SkirmishSave.Read`, `VerifyState` или `CampaignState.Read` только читают файл (и `al & 3` передаёт режим доступа). Любой файл с атрибутом «только для чтения» кидает `UnauthorizedAccessException`.

### B03. Неперехваченные падения при загрузке битого сохранения и в `LoadGame` — порт и ремейк (критично)
- **Где:** [`scripts/SkirmishReplay.cs`](../scripts/SkirmishReplay.cs) (`SkirmishSave.Read`, `Decode`, `Restore`), [`scripts/SkirmishMain.cs`](../scripts/SkirmishMain.cs) (`LoadGame`), [`remake/ReturnPoints.cs`](../remake/ReturnPoints.cs) (`Read`).
- **Суть:** `Decode` не проверяет длины массивов (отрицательная длина → `OverflowException`), `WithOldRules` и `Restore` вызывают `JsonSerializer.Deserialize` без защиты (`JsonException`), `Read` выделяет `new byte[size]` по непроверенному `uint32` (`OutOfMemoryException`). Ни `LoadGame`, ни `ReturnPoints.Read` не ловят `OverflowException` и `JsonException`, а в `LoadGame` запись `CampaignSavePath` (`File.WriteAllBytes`) и `RestoreSkirmish` вообще стоят вне `try/catch`.

### B04. Неперехваченные `IOException`/`UnauthorizedAccessException` в `ReturnPoints`, `SkirmishCheckpoints` и `CampaignSavePath` — порт и ремейк
- **Где:** [`remake/ReturnPoints.cs`](../remake/ReturnPoints.cs) (`Shift`, `Clear`, `Keep`), [`scripts/SkirmishCheckpoints.cs`](../scripts/SkirmishCheckpoints.cs) (`Checkpoint`, `ShiftCheckpoints`, `LoadBackup`, `SaveBySlotKey`), [`scripts/SkirmishMain.cs`](../scripts/SkirmishMain.cs) (`Travel`, `LoadGame`).
- **Суть:** операции `File.Move`, `File.Copy`, `File.Delete`, `File.ReadAllBytes`, `File.WriteAllBytes` не обёрнуты в `try/catch`; один файл «только для чтения» или сбой диска роняет игру при автосохранении, выходе из миссии, новой кампании или переходе на другую карту.

### B05. `CheatSettings.Load` принимает любые числа вне границ — только ремейк
- **Где:** [`remake/CheatSettings.cs`](../remake/CheatSettings.cs) (`Load`).
- **Суть:** `Enum.TryParse<SkirmishCheats>("999999", out var kept)` возвращает `true` и записывает невалидные биты в `Chosen`, не отсекая маской допустимых флагов.

### B06. Тихая потеря настроек и игнорирование ошибок записи — порт и ремейк
- **Где:** [`remake/RemakeSettings.cs`](../remake/RemakeSettings.cs) (`Save`, `Load`, `KeySettings.Read`), [`remake/CheatSettings.cs`](../remake/CheatSettings.cs) (`Set`), [`scripts/DisplaySettings.cs`](../scripts/DisplaySettings.cs) (`Save`, `Load`), [`remake/RemakeState.cs`](../remake/RemakeState.cs) (`Read`).
- **Суть:** ошибки записи (`ConfigFile.Save`, `FileAccess.Open == null`) не проверяются и не показываются игроку; запись идёт напрямую без временного файла (обрыв питания режет файл → тихий сброс при следующем запуске); при чтении битого `remake.cfg`, `display.json`, `cheats.txt` или `Extra` настройки/статистика сбрасываются молча; в `KeySettings.Read` один конфликт клавиш тихо сбрасывает все 38 назначений.

### B07. Непонятные сообщения при ошибке загрузки/сохранения — порт и ремейк
- **Где:** [`scripts/SkirmishMain.cs`](../scripts/SkirmishMain.cs) (`SaveGame`, `LoadGame`), [`scripts/SkirmishReplay.cs`](../scripts/SkirmishReplay.cs) (`Decode`, `Read`), [`remake/ReturnPoints.cs`](../remake/ReturnPoints.cs) (`Read`).
- **Суть:** в `Notice` и лог попадают сырые английские сообщения (`The version 99 of the save is not supported`, `No skirmish record in the save`, `Unable to read beyond the end of the stream.`, системные ошибки .NET); при отсутствующей карте `MapNumber` сообщение пишется только в `Battle.Log`, без `Notice`; на карточке `F8` любая ошибка сводится к «Файл не читается» без указания причины (новая версия / повреждён / нет прав).
