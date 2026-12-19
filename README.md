# Файлы оригинальной игры для Northwind

По разрешению автора проекта (19.12) в этой отдельной ветке хранятся образ оригинала и его дизассемблированные распечатки. Ветка `main` их не содержит.

- `iso/Horde.iso` — образ «Орда: Северный ветер» (SHA-256 в `SHA256SUMS`).
- `install.sh` — распаковка в `/opt/game` (`7z x`, затем `unshield` по `Setup/data1.cab`). Файлы игры появятся в `/opt/game/install/Program_Executable_Files`, ISO — в `/opt/game/iso/Horde.iso`.
- `disasm/` — линейные распечатки capstone:
  - `NORWIND.LE1.asm` — объект кода LE:1;
  - `NORWIND.LE2.*`, `NORWIND.LE3.*` — объекты данных LE:2/LE:3, распечатка и шестнадцатеричный дамп;
  - `ARMY__0*.WRK.asm` — скрипты WRK.
  
  Адреса указаны относительно объекта или файла, как в `data/reverse_engineering/annotations.json`. Строки `; ==== адрес: имя [статус] (id)` — области из annotations.json на момент построения. Линейный проход принимает данные внутри кода за инструкции: таблицы после вызовов в WRK и таблицы переходов.
- `tools/dump_disassembly.py` — пересборка распечаток после обновления annotations.json:

```bash
python3 tools/dump_disassembly.py --game /opt/game/install/Program_Executable_Files --repo /home/user/northwind --out disasm
```

Восстановление в облачной сессии:

```bash
git fetch --depth 1 origin game-files:refs/remotes/origin/game-files && git worktree add /tmp/gf origin/game-files && bash /tmp/gf/install.sh
```
