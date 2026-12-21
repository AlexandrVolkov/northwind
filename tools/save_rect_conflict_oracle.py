#!/usr/bin/env python3
"""G31: Audit and unpatched Unicorn oracle for the w*w (FAB4/FC63) vs w*h (1045D/10A32) save conflict.

Checks all shipped MAP_*.MAP / SCENA_*.SCN / *.EPI / assets/imported maps for non-square dimensions,
then executes real unpatched LE:1 FAB4 (save writer) and FC63 (save reader) in Unicorn (with an
in-memory INT 21h file host) on:
  1. Square 16x16 map (W == H): exact roundtrip, 0 canary corruption, 0 truncation, 1045D/10A32 aligned.
  2. Wide 32x16 map (W > H): FAB4 over-reads +8704 B past plane buffers; FC63 corrupts canaries;
     1045D/10A32 seek offset is off by -8704 B (lands inside occupancy plane instead of object pool!).
  3. Tall 16x32 map (W < H): FAB4 truncates bottom half (rows 16..31 = 4352 B lost on FC63 reload);
     1045D/10A32 seek offset is off by +4352 B (overshoots object pool start!).

Usage:
    python3 tools/save_rect_conflict_oracle.py --game "$NORTHWIND_GAME" --write
    python3 tools/save_rect_conflict_oracle.py --game "$NORTHWIND_GAME" --check
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
from typing import Any

from unicorn import UC_HOOK_INTR
from unicorn.x86_const import (
    UC_X86_REG_EAX,
    UC_X86_REG_EBX,
    UC_X86_REG_ECX,
    UC_X86_REG_EDX,
    UC_X86_REG_EFLAGS,
    UC_X86_REG_EIP,
    UC_X86_REG_ESI,
    UC_X86_REG_ESP,
)

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects  # noqa: E402
from verify_campaign_marks import BASE, STOP, machine  # noqa: E402

FIXTURE_PATH = ROOT / "tests" / "fixtures" / "save-rect-conflict-oracle.json"
DOC_PATH = ROOT / "docs" / "save-rect-conflict-audit.md"

STACK_TOP = 0x80000
IO_BUF = 0x30000
FOG_ADDR = 0x200000
TILES_ADDR = 0x210000
OCC_ADDR = 0x220000  # 3 contiguous planes (18CE, 18D2, 18D6) -> 12 bytes/cell
POOL_ADDR = 0x240000
ROUTES_ADDR = 0x280000
FX_ADDR = 0x2A0000
AI_ADDR = 0x2B0000
TRE_ADDR = 0x2C0000


def _inventory_maps(game: Path) -> dict[str, Any]:
    original_maps = []
    for p in sorted(game.glob("MAP_*.MAP")):
        raw = p.read_bytes()
        magic = raw[:4].decode("ascii", errors="replace")
        w, h = struct.unpack_from("<II", raw, 17)
        original_maps.append(
            {
                "file": p.name,
                "magic": magic,
                "size": len(raw),
                "width": w,
                "height": h,
                "square": w == h,
            }
        )
    imported_maps = []
    for p in sorted((ROOT / "assets" / "imported").rglob("map.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        imported_maps.append(
            {
                "file": p.relative_to(ROOT).as_posix(),
                "width": d["width"],
                "height": d["height"],
                "square": d["width"] == d["height"],
            }
        )
    epis = []
    for p in sorted(game.glob("*.EPI")):
        raw = p.read_bytes()
        epis.append({"file": p.name, "size": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    return {
        "original_maps": original_maps,
        "imported_maps": imported_maps,
        "episodes": epis,
        "any_non_square_shipped": any(not m["square"] for m in original_maps)
        or any(not m["square"] for m in imported_maps),
    }


def _attach_dos_file_host(cpu, files: dict[str, bytearray]) -> dict[int, list[Any]]:
    handles: dict[int, list[Any]] = {}
    next_fd = [10]

    def read_cstr(addr: int) -> str:
        out = bytearray()
        while len(out) < 64:
            b = cpu.mem_read(addr + len(out), 1)[0]
            if b == 0:
                break
            out.append(b)
        return out.decode("ascii", errors="replace").strip().lower()

    def set_cf(uc, carry: bool) -> None:
        ef = uc.reg_read(UC_X86_REG_EFLAGS)
        uc.reg_write(UC_X86_REG_EFLAGS, (ef | 1) if carry else (ef & ~1))

    def on_int(uc, intno: int, _ud) -> None:
        if intno != 0x21:
            raise RuntimeError(f"Unexpected INT 0x{intno:X}")
        eax = uc.reg_read(UC_X86_REG_EAX)
        ah = (eax >> 8) & 0xFF
        al = eax & 0xFF
        ebx = uc.reg_read(UC_X86_REG_EBX)
        ecx = uc.reg_read(UC_X86_REG_ECX)
        edx = uc.reg_read(UC_X86_REG_EDX)
        if ah == 0x3C:
            name = read_cstr(edx)
            files[name] = bytearray()
            fd = next_fd[0]
            next_fd[0] += 1
            handles[fd] = [name, 0]
            uc.reg_write(UC_X86_REG_EAX, fd)
            set_cf(uc, False)
        elif ah == 0x3D:
            name = read_cstr(edx)
            if name not in files:
                uc.reg_write(UC_X86_REG_EAX, 2)
                set_cf(uc, True)
                return
            fd = next_fd[0]
            next_fd[0] += 1
            handles[fd] = [name, 0]
            uc.reg_write(UC_X86_REG_EAX, fd)
            set_cf(uc, False)
        elif ah == 0x3E:
            handles.pop(ebx & 0xFFFF, None)
            set_cf(uc, False)
        elif ah == 0x3F:
            h = handles[ebx & 0xFFFF]
            buf = files[h[0]]
            chunk = bytes(buf[h[1] : h[1] + ecx])
            if chunk:
                uc.mem_write(edx, chunk)
            h[1] += len(chunk)
            uc.reg_write(UC_X86_REG_EAX, len(chunk))
            set_cf(uc, False)
        elif ah == 0x40:
            h = handles[ebx & 0xFFFF]
            buf = files[h[0]]
            data = bytes(uc.mem_read(edx, ecx))
            end = h[1] + len(data)
            if end > len(buf):
                buf.extend(b"\x00" * (end - len(buf)))
            buf[h[1] : end] = data
            h[1] = end
            uc.reg_write(UC_X86_REG_EAX, len(data))
            set_cf(uc, False)
        elif ah == 0x42:
            h = handles[ebx & 0xFFFF]
            off = struct.unpack("<i", struct.pack("<HH", edx & 0xFFFF, ecx & 0xFFFF))[0]
            buf = files[h[0]]
            pos = off if al == 0 else (h[1] + off if al == 1 else len(buf) + off)
            h[1] = pos
            uc.reg_write(UC_X86_REG_EAX, pos & 0xFFFF)
            uc.reg_write(UC_X86_REG_EDX, (pos >> 16) & 0xFFFF)
            set_cf(uc, False)
        else:
            raise RuntimeError(f"Unhandled DOS INT 21h AH=0x{ah:02X}")

    cpu.hook_add(UC_HOOK_INTR, on_int)
    return handles


def run_save_roundtrip_clean(game: Path, *, width: int, height: int) -> dict[str, Any]:
    """Execute unpatched FAB4 (0xFAB4..0xFC3F) and FC63 (0xFE02..0xFE9E) on WxH map in Unicorn."""
    cpu = machine(game)
    cpu.mem_map(0x200000, 0x100000)
    w = cpu.mem_write
    put = lambda p, *vals: w(p, struct.pack(f"<{len(vals)}I", *vals))

    files: dict[str, bytearray] = {"test.sav": bytearray()}
    handles = _attach_dos_file_host(cpu, files)

    n_cells = width * height
    n_ww = width * width

    w(0x180, b"game    .epi\0")
    w(0x9099, b"\xff" * 19)
    put(0x696, IO_BUF)
    put(0x18DA, FOG_ADDR, width, height, width * 32, height * 32, TILES_ADDR)
    put(0x18CE, OCC_ADDR, OCC_ADDR + n_cells * 4, OCC_ADDR + n_cells * 8)
    put(0x6AA, POOL_ADDR)
    put(0x6B6, ROUTES_ADDR)
    put(0x6B2, FX_ADDR)
    put(0x6BA, AI_ADDR)
    w(0x6C6, bytes([1]))
    w(0x6C7, bytes([1]))
    w(0x6C8, bytes([1]))
    w(0x1EC5, bytes([1]))
    w(0x1972, bytes([0]))

    w(POOL_ADDR, b"POOLMARK" + bytes(0x10000 - 8))
    w(ROUTES_ADDR, b"ROUTMARK" + bytes(0x2000 - 8))
    w(FX_ADDR, b"FX__MARK" + bytes(0x8000 - 8))
    w(AI_ADDR, b"AI__MARK" + bytes(0x1A35 - 8))

    fog_orig = bytes(((i * 3 + 1) & 0xFF) for i in range(n_cells))
    tiles_orig = bytes(((i * 5 + 2) & 0xFF) for i in range(n_cells * 4))
    occ_orig = bytes(((i * 7 + 3) & 0xFF) for i in range(n_cells * 12))
    canary_len = 0x4000
    w(FOG_ADDR, fog_orig + b"\xC1" * canary_len)
    w(TILES_ADDR, tiles_orig + b"\xC2" * canary_len)
    w(OCC_ADDR, occ_orig + b"\xC3" * canary_len)

    handles[10] = ["test.sav", 0]
    put(0x3CFC, 10, 0, 0, 0)  # [3CFC]=fd, [3D00]=pos, [3D04]=base, [3D08]=size
    put(STACK_TOP, STOP)
    cpu.reg_write(UC_X86_REG_ESP, STACK_TOP)
    # 1) Build 0xF9D record-0x11 header at [0x696] (FAB9..FB84)
    cpu.emu_start(BASE + 0xFAB9, BASE + 0xFB84, count=500000)
    assert cpu.reg_read(UC_X86_REG_EIP) == BASE + 0xFB84
    # 2) Write record-0x11 body (FB9C..FC3F: header + fog + tiles + occupancy + pool + routes + fx + ai)
    cpu.emu_start(BASE + 0xFB9C, BASE + 0xFC3F, count=500000)
    assert cpu.reg_read(UC_X86_REG_EIP) == BASE + 0xFC3F, f"FAB4 stopped at 0x{cpu.reg_read(UC_X86_REG_EIP)-BASE:X}"

    rec11_bytes = bytes(files["test.sav"])
    actual_pool_off = rec11_bytes.find(b"POOLMARK")
    actual_ai_off = rec11_bytes.find(b"AI__MARK")
    assert actual_pool_off == 0xF9D + 17 * n_ww, f"pool off {actual_pool_off} != {0xF9D + 17 * n_ww}"
    assert actual_ai_off == 0xF9D + 17 * n_ww + 0x10000 + 0x2000 + 0x8000

    hdr_w = rec11_bytes[0x22]
    hdr_h = rec11_bytes[0x23]
    assert (hdr_w, hdr_h) == (width, height)
    seek_1045d_pool = 0xF9D + 17 * hdr_w * hdr_h
    seek_10a32_ai = 0x8F9D + 17 * hdr_w * hdr_h + 0x10000 + 0x2000

    w(FOG_ADDR, bytes(b ^ 0xFF for b in fog_orig) + b"\xDD" * canary_len)
    w(TILES_ADDR, bytes(b ^ 0xFF for b in tiles_orig) + b"\xDD" * canary_len)
    w(OCC_ADDR, bytes(b ^ 0xFF for b in occ_orig) + b"\xDD" * canary_len)
    w(POOL_ADDR, bytes(0x10000))
    w(AI_ADDR, bytes(0x1A35))
    handles[10] = ["test.sav", 0xF9D]
    put(0x3CFC, 10, 0xF9D, 0, len(rec11_bytes))
    put(STACK_TOP, STOP)
    cpu.reg_write(UC_X86_REG_ESP, STACK_TOP)
    # Run FC63 plane + pool + routes + fx + ai read (stop at 0xFE9E before TRE loop)
    cpu.emu_start(BASE + 0xFE02, BASE + 0xFE9E, count=500000)
    assert cpu.reg_read(UC_X86_REG_EIP) == BASE + 0xFE9E

    fog_after = bytes(cpu.mem_read(FOG_ADDR, n_cells))
    tiles_after = bytes(cpu.mem_read(TILES_ADDR, n_cells * 4))
    occ_after = bytes(cpu.mem_read(OCC_ADDR, n_cells * 12))
    fog_canary_corrupted = sum(1 for b in cpu.mem_read(FOG_ADDR + n_cells, canary_len) if b != 0xDD)
    tiles_canary_corrupted = sum(1 for b in cpu.mem_read(TILES_ADDR + n_cells * 4, canary_len) if b != 0xDD)
    occ_canary_corrupted = sum(1 for b in cpu.mem_read(OCC_ADDR + n_cells * 12, canary_len) if b != 0xDD)
    fog_lost_bytes = sum(1 for a, b in zip(fog_orig, fog_after) if a != b)
    tiles_lost_bytes = sum(1 for a, b in zip(tiles_orig, tiles_after) if a != b)
    occ_lost_bytes = sum(1 for a, b in zip(occ_orig, occ_after) if a != b)

    return {
        "id": f"map_{width}x{height}",
        "width": width,
        "height": height,
        "w_times_w": n_ww,
        "w_times_h": n_cells,
        "fab4_record11_bytes": len(rec11_bytes),
        "fab4_map_plane_bytes_written": 17 * n_ww,
        "expected_rect_plane_bytes": 17 * n_cells,
        "actual_pool_offset_in_rec11": actual_pool_off,
        "seek_1045d_pool_offset": seek_1045d_pool,
        "seek_1045d_error_bytes": seek_1045d_pool - actual_pool_off,
        "actual_ai_offset_in_rec11": actual_ai_off,
        "seek_10a32_ai_offset": seek_10a32_ai,
        "seek_10a32_error_bytes": seek_10a32_ai - actual_ai_off,
        "fc63_pool_restored_ok": bytes(cpu.mem_read(POOL_ADDR, 8)) == b"POOLMARK",
        "fc63_ai_restored_ok": bytes(cpu.mem_read(AI_ADDR, 8)) == b"AI__MARK",
        "fc63_heap_canary_overwritten_bytes": {
            "fog": fog_canary_corrupted,
            "tiles": tiles_canary_corrupted,
            "occupancy": occ_canary_corrupted,
            "total": fog_canary_corrupted + tiles_canary_corrupted + occ_canary_corrupted,
        },
        "fc63_map_bytes_lost_truncation": {
            "fog": fog_lost_bytes,
            "tiles": tiles_lost_bytes,
            "occupancy": occ_lost_bytes,
            "total": fog_lost_bytes + tiles_lost_bytes + occ_lost_bytes,
        },
    }


def collect(game: Path) -> dict[str, Any]:
    raw = (game / "NORWIND.EXE").read_bytes()
    exe_sha = hashlib.sha256(raw).hexdigest()
    if exe_sha != EXE_SHA256:
        raise ValueError(f"Unexpected NORWIND.EXE SHA-256: {exe_sha}")

    _, objs = read_le_objects(raw, INNER_MZ)
    code = objs[0]["payload"]
    # Verify exact instruction bytes of the w*w bug in FAB4 (FBB2..FBBC) and FC63 (FE08..FE12)
    # and the correct w*h math in 1045D (10491..10497) and 10A32 (10A51..10A57)
    assert code[0xFBB2:0xFBBD] == bytes.fromhex("a1de180000f625de180000")
    assert code[0xFE08:0xFE13] == bytes.fromhex("a1de180000f625de180000")
    assert code[0x10491:0x10498] == bytes.fromhex("0fb64722f66723")
    assert code[0x10A51:0x10A58] == bytes.fromhex("0fb64622f66623")

    inv = _inventory_maps(game)
    cases = [
        run_save_roundtrip_clean(game, width=16, height=16),
        run_save_roundtrip_clean(game, width=32, height=16),
        run_save_roundtrip_clean(game, width=16, height=32),
    ]

    return {
        "format_version": 1,
        "task": "G31",
        "source_exe_sha256": exe_sha,
        "verified_le1_bytes": {
            "FAB4_FBB2_FBB7_mul_w_by_w": code[0xFBB2:0xFBBD].hex(),
            "FC63_FE08_FE0D_mul_w_by_w": code[0xFE08:0xFE13].hex(),
            "1045D_10491_10495_mul_w_by_h": code[0x10491:0x10498].hex(),
            "10A32_10A51_10A55_mul_w_by_h": code[0x10A51:0x10A58].hex(),
        },
        "map_inventory": inv,
        "unicorn_roundtrips": cases,
    }


def render_doc(data: dict[str, Any]) -> str:
    inv = data["map_inventory"]
    lines = [
        "# G31. Конфликт `w×w` (`FAB4`/`FC63`) и `w×h` (`1045D`/`10A32`) в формате сохранения",
        "",
        "Инструмент: [`tools/save_rect_conflict_oracle.py`](../tools/save_rect_conflict_oracle.py), "
        "фикстура: [`tests/fixtures/save-rect-conflict-oracle.json`](../tests/fixtures/save-rect-conflict-oracle.json), "
        "тест: [`tests/test_save_rect_conflict_oracle.py`](../tests/test_save_rect_conflict_oracle.py).",
        "",
        "## 1. Главный вывод (ошибка оригинала или разные записи?)",
        "",
        "1. **Это ОДНА И ТА ЖЕ запись `0x11` и настоящая опечатка в `NORWIND.EXE` (`FAB4` и `FC63`)**:",
        "   - `FAB4` (`0xFBB2..0xFBB7`: `mov eax, [0x18DE]; mul byte ptr [0x18DE]`) и `FC63` (`0xFE08..0xFE0D`: `mov eax, [0x18DE]; mul byte ptr [0x18DE]`) дважды обращаются к ширине `[0x18DE]` вместо высоты `[0x18E2]`, записывая и читая `17 × W × W` байт плоскостей карты (туман `1·W²`, тайлы `4·W²`, три плоскости занятости `12·W²`).",
        "   - `1045D` (`0x10491..0x10495`: `movzx eax, [edi+0x22]; mul byte ptr [edi+0x23]`) и `10A32` (`0x10A51..0x10A55`: `movzx eax, [esi+0x22]; mul byte ptr [esi+0x23]`) работают с **той же самой записью `0x11`**, но считают смещение пула объектов и блоков ИИ правильно — как `17 × W × H`.",
        f"2. **Неквадратных карт в оригинальной игре НЕТ (`0` из {len(inv['original_maps'])}):**",
        f"   - Все **{len(inv['original_maps'])}** оригинальных `MAP_*.MAP` (`MAP_1.MAP..MAP_10.MAP`, `MAP_21.MAP`, `MAP_22.MAP`, по 65 561 Б) и все **{len(inv['imported_maps'])}** импортированных `assets/imported/**/map.json` — строго квадратные **`128 × 128`** (`W = H = 128`, `W×W = W×H = 16 384`). Поэтому в поставляемой игре (и во всех 3 эпизодах `GAME.EPI`, `DEMO.EPI`, `DEMO2.EPI`) конфликт никогда не проявляется.",
        "3. **На неквадратной карте (`W ≠ H`) оригинал реально портит память или обрезает карту (доказано в Unicorn):**",
        "   - При **`W > H`** (`32 × 16`): `FAB4` перечитывает `+8704` Б за концом буферов плоскостей, `FC63` **затирает `+8704` Б чужой памяти за буферами** (переполнение кучи!), а `1045D`/`10A32` промахиваются на `-8704` Б (попадают внутрь плоскости занятости вместо пула объектов).",
        "   - При **`W < H`** (`16 × 32`): `FAB4` **обрезает нижнюю половину карты** (`y = 16..31`: `4352` Б тумана, тайлов и занятости навсегда теряются при `FC63`), а `1045D`/`10A32` промахиваются на `+4352` Б (перелетают начало пула объектов).",
        "",
        "## 2. Оракул Unicorn (`FAB4` + `FC63` + расчёт смещений `1045D`/`10A32`)",
        "",
        "| Карта (`W×H`) | `FAB4` плоскостей (`17·W²`) | Ожидалось (`17·W·H`) | Затёрто за буфером (`FC63`) | Потеряно байт карты (`FC63`) | Ошибка смещения `1045D`/`10A32` | Пул / ИИ восстановлены (`FC63`) |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for c in data["unicorn_roundtrips"]:
        lines.append(
            f"| `{c['width']}×{c['height']}` | {c['fab4_map_plane_bytes_written']} Б | {c['expected_rect_plane_bytes']} Б | "
            f"**{c['fc63_heap_canary_overwritten_bytes']['total']} Б** | **{c['fc63_map_bytes_lost_truncation']['total']} Б** | "
            f"**`{c['seek_1045d_error_bytes']:+d}` Б** | `{c['fc63_pool_restored_ok']}` / `{c['fc63_ai_restored_ok']}` |"
        )

    lines.extend(
        [
            "",
            "## Что сделать Claude (и вывод для Codex)",
            "",
            "1. **Сохранить побайтовую верность `FAB4`/`FC63` (`W × W`) по правилу `AGENTS.md`:**",
            "   - В [`scripts/OriginalStateWriter.cs`](../scripts/OriginalStateWriter.cs), [`scripts/OriginalSaveLoad.cs`](../scripts/OriginalSaveLoad.cs) и [`scripts/OriginalBlockSave.cs`](../scripts/OriginalBlockSave.cs) **НЕ менять** `W × W` на `W × H` в штатном режиме: на всех 12 картах оригинала (`128 × 128`) формулы тождественны, а побайтовое соответствие оригинальным процедурам `.sav` сохраняется.",
            "2. **Зафиксировать инвариант `width == height` на границе записи/чтения `.sav` (в [`scripts/OriginalSaveLoad.cs`](../scripts/OriginalSaveLoad.cs) и [`scripts/OriginalStateWriter.cs`](../scripts/OriginalStateWriter.cs)):**",
            "   - При вызове `OriginalStateWriter`/`OriginalSaveLoad` (если добавится пользовательский редактор с неквадратными картами) либо явно проверять `width == height` с понятным `InvalidOperationException` (чтобы не допустить порчи памяти/усечения карты), либо документировать в [`docs/save-format.md`](save-format.md), что `FAB4`/`FC63` содержат опечатку `W×W`, из-за которой оригинальный `.sav` совместим только с квадратными картами (все 12 карт игры квадратные `128×128`).",
            "3. **Чем проверить:**",
            "   - Python-оракул и поломка: `NORTHWIND_GAME=\"$NORTHWIND_GAME\" python3 tools/save_rect_conflict_oracle.py --game \"$NORTHWIND_GAME\" --check && NORTHWIND_GAME=\"$NORTHWIND_GAME\" python3 -m unittest tests/test_save_rect_conflict_oracle.py`.",
            "   - C#-проверка сохранений: `godot --headless --path . tests/TestRunner.tscn -- scenario-save-read` и `scenario-campaign-roundtrip`.",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--fixture", type=Path, default=FIXTURE_PATH)
    parser.add_argument("--doc", type=Path, default=DOC_PATH)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    data = collect(args.game)
    fixture_text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    doc_text = render_doc(data)

    if args.write:
        args.fixture.write_text(fixture_text, encoding="utf-8")
        args.doc.write_text(doc_text, encoding="utf-8")
        print(f"Wrote {args.fixture} and {args.doc}")
        return 0
    if args.check:
        ok = True
        if not args.fixture.is_file() or args.fixture.read_text(encoding="utf-8") != fixture_text:
            print(f"OUT OF DATE: {args.fixture}", file=sys.stderr)
            ok = False
        if not args.doc.is_file() or args.doc.read_text(encoding="utf-8") != doc_text:
            print(f"OUT OF DATE: {args.doc}", file=sys.stderr)
            ok = False
        if ok:
            print(f"OK: {args.fixture.relative_to(ROOT)} and {args.doc.relative_to(ROOT)} are up to date (3 roundtrip cases)")
        return 0 if ok else 1
    print(doc_text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
