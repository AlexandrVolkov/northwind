# Проверка файлов, попадающих в готовую сборку (G179)

Сверены все обращения кода к файлам во время игры (`scripts/`, `remake/`, `scenes/`, [`project.godot`](../project.godot) и JSON-каталоги ассетов) против обеих сборок в [`export_presets.cfg`](../export_presets.cfg):

- **Ремейк** (`preset.0` — `Windows Desktop`, `custom_features="remake"`): `export_filter="all_resources"`, `include_filter="*.json, *.OBE, *.SCN"`, `exclude_filter="build/*, tests/fixtures/*"`.
- **Порт** (`preset.1` — `Port Windows Desktop`, `custom_features="port"`): `export_filter="all_resources"`, `include_filter="*.json, *.OBE, *.SCN"`, `exclude_filter="build/*, tests/fixtures/*, remake/*"`.

Инструмент проверки: [`tools/export_files_audit.py`](../tools/export_files_audit.py); живой тест без зашитых чисел и хешей: [`tests/test_export_files.py`](../tests/test_export_files.py).

---

## Сводка по категориям проверки

| Проверка | Результат |
| --- | --- |
| Все файлы `res://` существуют на диске | Да (`0` отсутствующих из всех проверенных обращений) |
| Регистр имён (`.SCN`, `.OBE`, каталоги, `res://`) | Совпадает везде (`0` расхождений регистра) |
| Чтение `res://` через `ProjectSettings.GlobalizePath` или `System.IO` | Нет (`0` мест; `GlobalizePath` и `System.IO` используются только для `user://`) |
| Чтение из `tests/fixtures/` или `docs/` во время игры | Нет (`0` мест) |
| Порт читает файлы из `remake/` или ссылается на `Northwind.Remake` | Нет (`0` мест; `run/main_scene.port` ведёт в `scenes/menus.tscn`) |
| Чтение `.csv`, `.txt` и других типов вне `include_filter` | Нет (`remake_frames.csv`, `remake_missing_frames.csv` и `alegreya-sans-LICENSE.txt` игрой не читаются) |
| Импортируемые ресурсы (`GD.Load`, `ResourceLoader`) | Все `.png`, `.webp`, `.wav`, `.woff2` имеют `.import`, `.ogv` (`VideoStreamTheora`) экспортируется напрямую как ресурс Godot |
| Сырое чтение (`FileAccess`) файлов вне `include_filter` | **2 ошибки (`E01`, `E02`) — обе затрагивают и порт, и ремейк** |
| Лишние файлы ремейка в сборке порта | **1 замечание (`E03`) — только порт** |

---

## Найденные ошибки

### E01. Туман войны падает в собранной игре — порт и ремейк (критично)

- **Где:** [`scripts/OriginalFogGraphics.cs`](../scripts/OriginalFogGraphics.cs) (`ReadPng`, `Load`), вызывается из [`scripts/SkirmishFog.cs`](../scripts/SkirmishFog.cs) (`Graphics`) при каждом старте боя.
- **Файлы:** `res://assets/imported/visibility/fog_weights.png`, `res://assets/imported/visibility/shade_indices.png`, `res://assets/imported/visibility/palette.png`.
- **Почему ломается в собранной игре:** `ReadPng` открывает эти `.png` как сырые файлы через `Godot.FileAccess.Open(path, Read)` и декодирует через `Image.LoadPngFromBuffer(...)`. Однако у всех трёх файлов в `.import` стоит `importer="texture"` (`type="CompressedTexture2D"` → `.godot/imported/*.ctex`), а `*.png` нет в `include_filter` (`*.json, *.OBE, *.SCN`). В Godot 4 при `export_filter="all_resources"` в `.pck` пакуются `.png.import` и `.godot/imported/*.ctex`, но **не** исходный сырой `.png`. В редакторе файл лежит на диске и читается; в собранных `Northwind.exe` (порт) и `NorthwindRemake.exe` (ремейк) `Godot.FileAccess.Open` вернёт `null` и бросит `InvalidDataException("Missing prepared fog resource: ...")` на первом же кадре схватки.
- **Как починить:** читать изображения через `GD.Load<Texture2D>(path).GetImage()` (как остальные текстуры), либо перевести их `.import` на `importer="keep"`, либо добавить `assets/imported/visibility/*.png` в `include_filter`.

### E02. `TemplateGallery` не открывается в собранной игре — порт и ремейк

- **Где:** [`scripts/TemplateGallery.cs`](../scripts/TemplateGallery.cs) (конструктор / `FileAccess.FileExists`), вызывается из [`scripts/Main.cs`](../scripts/Main.cs) (`scenes/main.tscn`).
- **Файл:** `res://assets/imported/template_previews.png`.
- **Почему ломается в собранной игре:** перед `GD.Load<Texture2D>("res://assets/imported/template_previews.png")` стоит проверка `Godot.FileAccess.FileExists("res://assets/imported/template_previews.png")`. Как и в `E01`, `template_previews.png` импортирован как `CompressedTexture2D` (`.ctex`), и сырого `.png` в `.pck` нет — `FileAccess.FileExists` вернёт `false`, хотя `ResourceLoader.Exists` и `GD.Load<Texture2D>` сработали бы.
- **Как починить:** заменить `Godot.FileAccess.FileExists("res://assets/imported/template_previews.png")` на `ResourceLoader.Exists("res://assets/imported/template_previews.png")`.

### E03. Сборка порта пакует HD-графику ремейка — только порт (упаковка)

- **Где:** [`export_presets.cfg`](../export_presets.cfg) (`preset.1`, `Port Windows Desktop`).
- **Суть:** `exclude_filter` порта содержит `"build/*, tests/fixtures/*, remake/*"`, но не исключает `assets/remake/*`. Поэтому все файлы `assets/remake/hd/*.webp` и `*.json` (используемые только `remake/HdPictures.cs`) попадают в `Northwind.pck` порта без необходимости.
- **Как починить:** добавить `assets/remake/*` в `exclude_filter` пресета `Port Windows Desktop`.
