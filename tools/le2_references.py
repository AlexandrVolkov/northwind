#!/usr/bin/env python3
"""Index LE:1 address operands relocated into LE:2 and verify LE:2 data tables in NORWIND.EXE (G6)."""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from analyze_executable import EXE_SHA256, INNER_MZ, read_le_objects

ROOT = Path(__file__).resolve().parents[1]
INDEX_DOC_PATH = ROOT / "docs" / "le2-references.md"


@dataclass(frozen=True)
class VerifiedLe2Region:
    ann_id: str
    start: int
    end: int
    name: str
    expected_sha256: str | None
    required_le1_refs: tuple[tuple[int, int], ...]  # (le2_target, le1_operand_offset)
    notes: str


# Every range is half-open [start, end), non-overlapping with existing cx-c78-* annotations
# (19C7..19E0, 2AE0..2AE4, 2AF4..2AF8, 3DFC..3E00) and verified against NORWIND.EXE bytes + LE:1 fixups.
VERIFIED_REGIONS: tuple[VerifiedLe2Region, ...] = (
    VerifiedLe2Region(
        "gm-le2-0004-printf-formats",
        0x0004,
        0x0015,
        "Startup error printf format strings (\\n%s, %s)",
        "a76856462ec204be90c433b6b1e651dd91e8128fe1678cc26d2059965dbc48c8",
        ((0x0004, 0x0008F), (0x0008, 0x000AC), (0x000C, 0x000DD), (0x000F, 0x00106), (0x0012, 0x00130)),
        "Five NUL-terminated printf formats pushed to LE:1 018C in main (0082..0142).",
    ),
    VerifiedLe2Region(
        "gm-le2-0015-error-strings",
        0x0015,
        0x00F6,
        "Fatal/startup error message strings (ASCII + CP866 CD-ROM prompt)",
        "9a59a59dd0774e8abb6be7a186e8d3c1cc29a8f1253c42c5b8c67e27a7c5e270",
        ((0x0314, 0x000D7), (0x0330, 0x00100), (0x0334, 0x0012A), (0x0338, 0x00089)),
        "Nine NUL-terminated messages addressed via the pointer table LE:2 0318..033C.",
    ),
    VerifiedLe2Region(
        "gm-le2-00f8-watcom-errors",
        0x00F8,
        0x014C,
        "Watcom C runtime fatal error strings (file structures, floating-point)",
        "628f4ff42c1f41c452cd44f263719c4dbc641a6d676806b59fffc7ff05188b87",
        ((0x00F8, 0x012C6), (0x0128, 0x01537)),
        "Two CRLF/NUL-terminated Watcom runtime diagnostics referenced at LE:1 012C6 and 01537.",
    ),
    VerifiedLe2Region(
        "gm-le2-014c-asset-filenames",
        0x014C,
        0x0317,
        "Game asset filename templates (map_1.map .. scroll.fnt)",
        "c1356b9885e23014c1ab28ae7ad7cbf6b754175537c62247afaf71ae22eb23d0",
        ((0x0168, 0x03B24), (0x0180, 0x0308E), (0x0190, 0x02E18), (0x01A0, 0x033F7), (0x02B8, 0x0C7AC), (0x030C, 0x18A51)),
        "Mutable/static filename buffers used by INT 21h loaders for MAP/SEG/SPR/DAT/WRK/FX/TRE/PIC/TAB/FNT/SCR/PCX/SAV.",
    ),
    VerifiedLe2Region(
        "gm-le2-0318-error-pointers",
        0x0318,
        0x033C,
        "Error message pointer table (9 dwords into LE:2 0015..00DC)",
        "ec2e80b186e240d9fadfe6acfd6aa4c893eb40582239bfbadc8210b207bba729",
        ((0x0314, 0x000D7), (0x0330, 0x00100), (0x0334, 0x0012A), (0x0338, 0x00089)),
        "Nine 32-bit offsets (0015, 0033, 004F, 0069, 0084, 00A0, 00B7, 00CE, 00DC); entries 1..6 indexed as [edx*4+0314].",
    ),
    VerifiedLe2Region(
        "gm-le2-033c-dirty-map",
        0x033C,
        0x064C,
        "Viewport dirty-tile map (28 × 28 bytes for 16×16 tiles)",
        None,
        ((0x033C, 0x024C1), (0x033C, 0x0393C), (0x033C, 0x03F59)),
        "784-byte zero-initialized map marked by 3F32/1E1EC/1E3BD/1DA89 and consumed by 3F79/390E (docs/sprite-renderer.md).",
    ),
    VerifiedLe2Region(
        "gm-le2-06ca-army-table",
        0x06CA,
        0x097A,
        "Loaded army descriptor table (8 slots × 0x56 bytes)",
        None,
        ((0x06CA, 0x03016), (0x06CA, 0x03518), (0x06CE, 0x07A47), (0x06D7, 0x1D32C)),
        "688-byte zero-initialized array indexed via mul 0x56 + 06CA (SPR/DAT/WRK/FX/TRE pointers; LE:1 3396, 1D3DB, 1D4A7).",
    ),
    VerifiedLe2Region(
        "gm-le2-097a-participant-table",
        0x097A,
        0x18CA,
        "Participant state table (16 slots × 0xF5 bytes)",
        None,
        ((0x097A, 0x025E3), (0x097A, 0x02EE8), (0x097B, 0x1D446), (0x0983, 0x059F5)),
        "3920-byte zero-initialized table indexed via mul 0xF5 + 097A (color ptr +01, hostiles +12, stores +18..+24, diplomacy +B9; LE:1 25E1, 2EE7, 1D43C).",
    ),
    VerifiedLe2Region(
        "gm-le2-19fe-decimal-powers",
        0x19FE,
        0x1A1A,
        "Decimal powers table (10^7 .. 10^1) for AC23 number formatter",
        "60b88195e16190c41059befc9304e02d199e26deba480958df6d3d3acf763cca",
        ((0x19FE, 0x0AC29),),
        "Seven 32-bit unsigned powers of ten (10000000, 1000000, 100000, 10000, 1000, 100, 10) read at LE:1 0AC29.",
    ),
    VerifiedLe2Region(
        "gm-le2-1a20-polyline-scratch",
        0x1A20,
        0x1AC0,
        "Scaled selection outline polyline scratch buffers (2 × 80 bytes)",
        None,
        ((0x1A20, 0x1DBB1), (0x1A20, 0x1DCA5), (0x1A70, 0x1DBB6), (0x1A70, 0x1DD62)),
        "Two 80-byte zero-initialized buffers (1A20..1A70, 1A70..1AC0) filled by 1DB64 for selection outlines 1DCE4.",
    ),
    VerifiedLe2Region(
        "gm-le2-1ac0-selection-polylines",
        0x1AC0,
        0x1C34,
        "Selection corner, bracket, and hidden-unit polyline templates",
        "3ca95e0fe3166fe8685223725150370e435645ed48ee0de54b5e987fc4b04780",
        ((0x1AC0, 0x1DCA0), (0x1ADA, 0x1DCD5), (0x1B06, 0x1DCFA), (0x1B3E, 0x1DD15), (0x1BC6, 0x1DD07), (0x1C22, 0x1DDC2)),
        "Six signed 16-bit polyline definitions (1AC0, 1ADA, 1B06, 1B3E, 1BC6, 1C22) verified by tests/fixtures/sprite-overlays.json.",
    ),
    VerifiedLe2Region(
        "gm-le2-1cc5-episode-buffer",
        0x1CC5,
        0x1EC5,
        "Episode file (.EPI) 512-byte read buffer and campaign map grid",
        None,
        ((0x1CC5, 0x03153), (0x1CC5, 0x033AF), (0x1CDF, 0x0313B), (0x1E2B, 0x0315B)),
        "512-byte buffer filled by INT 21h AH=3Fh from game/demo .epi at LE:1 33AE (mov edx, 1CC5; mov ecx, 200h).",
    ),
    VerifiedLe2Region(
        "gm-le2-1ec7-runtime-strings",
        0x1EC7,
        0x1F08,
        "Runtime helper, CD-check, and episode name strings",
        "db6c9f93b5abffe63f140d4e33961f652447a153921164266a60c86a15ea546e",
        ((0x1ED4, 0x0695D), (0x1EE1, 0x04272), (0x1EE4, 0x0429B), (0x1EF0, 0x0310B), (0x1EF8, 0x03089), (0x1F02, 0x037E1), (0x1F05, 0x037D3)),
        "ASCII strings: our_game.exe, help    .pic, cd, ?:\\7bitlabs, game    , demo    , D2, D1.",
    ),
    VerifiedLe2Region(
        "gm-le2-1f45-sprite-list",
        0x1F45,
        0x272D,
        "Sorted sprite pointer list (506 × 4 bytes) and shared work buffer",
        None,
        ((0x1F45, 0x0590B), (0x1F45, 0x1D3AB), (0x2045, 0x0CDBD), (0x2139, 0x1041E)),
        "2024-byte zero-initialized buffer holding up to 506 dword pointers in 1D1D0/1D3A4 (docs/sprite-renderer.md) and reused as scratch by load/save/fog/AI.",
    ),
    VerifiedLe2Region(
        "gm-le2-279c-placement-scratch",
        0x279C,
        0x27EC,
        "Scaled placement preview polyline scratch buffers (2 × 40 bytes)",
        None,
        ((0x279C, 0x0AE8B), (0x279C, 0x0AECE), (0x27C4, 0x0AE9E), (0x27C4, 0x0AEE1)),
        "Two 40-byte zero-initialized buffers (279C..27C4, 27C4..27EC) filled by AE57 via 1DB64 (docs/sprite-renderer.md).",
    ),
    VerifiedLe2Region(
        "gm-le2-27f5-placement-polylines",
        0x27F5,
        0x2841,
        "Source placement preview polylines (allowed and refused outlines)",
        "e1ec050910e944ae5a7888a54c89ab643d54c1cf649f79e680fe9b3e9c4e0e33",
        ((0x27F5, 0x0AE86), (0x281B, 0x0AE99)),
        "Two 38-byte signed 16-bit polylines (27F5..281B, 281B..2841) verified by tests/fixtures/placement-pixels.json.",
    ),
    VerifiedLe2Region(
        "gm-le2-284f-ui-strings",
        0x284F,
        0x287E,
        "FFh-terminated CP866 status/debug UI strings",
        "5ddd847ca192931ba484fb25aa045bedc5367ee44d98f4484bddf301b2f665a2",
        ((0x284F, 0x036BF), (0x2863, 0x036E1)),
        "CP866 strings terminated by 0xFF: ' Свободная память: ', ' Kb', 'Игра Окончена', 'Ваш ход '.",
    ),
    VerifiedLe2Region(
        "gm-le2-287e-atan-table",
        0x287E,
        0x297E,
        "256-byte angle/arctangent lookup table (0..0x20)",
        "fbefee21115d4c6fb6ae92c8cb4f35f32e1e7ff666de68ac6dea3d023b53c985",
        ((0x287E, 0x069D7), (0x287E, 0x069F3)),
        "256-byte monotonic lookup indexed with (eax & 0xFF) at LE:1 069D5 and 069F1 for octant angle calculation.",
    ),
    VerifiedLe2Region(
        "gm-le2-297e-prng-table",
        0x297E,
        0x2A7E,
        "256-byte pseudorandom byte lookup table",
        "908b529108dcbcd3fe82907cd646e08b12404a893eda2165fe58dadd709a413f",
        ((0x297E, 0x09E4A), (0x297E, 0x09E5E), (0x297E, 0x09E72)),
        "256-byte RNG table read at LE:1 09E41..09E72 (verified by tests/fixtures/rng-sequence.json).",
    ),
    VerifiedLe2Region(
        "gm-le2-2a7e-half-sine-table",
        0x2A7E,
        0x2AC0,
        "16-bit half-sine lookup table (33 uint16 entries, 0..pi)",
        "e7b0a56180d9bd40f5158679487ca8ec55c6bdd731eb8642154ea7e1f8357573",
        ((0x2A7E, 0x10294), (0x2A7E, 0x102A8), (0x2A7E, 0x1DAFB), (0x2A7E, 0x1DB0F)),
        "32-step symmetric half-sine table (0x0000..0xFFFF..0x0000) indexed via [ebx*2 + 2A7E] at LE:1 10290/102A4/1DAFB/1DB0F.",
    ),
    VerifiedLe2Region(
        "gm-le2-2ac2-stack-overflow-string",
        0x2AC2,
        0x2AD4,
        "Watcom Stack Overflow! error string",
        "f0e21d39675a51a047616dbc661fc1ec8344b8c87c297ebedda9224c3df3e26f",
        ((0x2AC2, 0x0017E),),
        "18-byte ASCII string 'Stack Overflow!\\r\\n\\0' referenced by Watcom __CHK at LE:1 0017E.",
    ),
    VerifiedLe2Region(
        "gm-le2-2de0-watcom-bss",
        0x2DE0,
        0x2E00,
        "Watcom C startup zero-initialized BSS (_edata .. _end)",
        None,
        ((0x2DE0, 0x0040A), (0x2E00, 0x00404)),
        "32-byte BSS segment explicitly zero-filled by rep stosd/stosb in LE:1 00402..00435 (mov edi, 2DE0; mov ecx, 2E00).",
    ),
)


def references(raw: bytes, le: int, objects: list[dict]) -> dict[int, list[int]]:
    """Return {le2_target_offset: sorted_list_of_le1_operand_offsets} from the LE fixup table."""

    def u32(at: int) -> int:
        return struct.unpack_from("<I", raw, le + at)[0]

    size, pages, records = u32(0x28), u32(0x68), le + u32(0x6C)
    if size != 4096:
        raise ValueError("Unexpected page size")
    code = objects[0]["payload"]
    le2_size = objects[1]["size"]
    sites: dict[tuple[int, int], set[int]] = defaultdict(set)
    for page in range(len(objects[0]["pages"])):
        pos = records + u32(pages + page * 4)
        end = records + u32(pages + page * 4 + 4)
        if not records <= pos <= end <= len(raw):
            raise ValueError("Invalid page bounds")
        while pos < end:
            kind, flags, delta, obj = struct.unpack_from("<BBhB", raw, pos)
            if (kind, flags, obj) not in {(2, 0, 2), (7, 0, 1), (7, 16, 1), (7, 0, 2), (7, 0, 3)}:
                raise ValueError(f"Unexpected fixup at {pos:X}")
            pos += 5
            if kind == 2:
                continue
            target = struct.unpack_from("<I" if flags else "<H", raw, pos)[0]
            pos += 4 if flags else 2
            if obj != 2:
                continue
            source = page * size + delta
            if not -3 <= delta < size or source < 0 or target >= le2_size:
                raise ValueError(f"Invalid LE:2 reference: {target:X} at {source:X}")
            if code[source : source + 4] != struct.pack("<I", target):
                raise ValueError(f"Operand mismatch at {source:X}")
            if page in sites[source, target]:
                raise ValueError("Duplicate fixup on same page")
            sites[source, target].add(page)
        if pos != end:
            raise ValueError("Truncated fixup")
    result: dict[int, list[int]] = defaultdict(list)
    for (source, target), found in sorted(sites.items()):
        if found != {source // size, (source + 3) // size}:
            raise ValueError(f"Missing split fixup at {source:X}")
        result[target].append(source)
    return dict(result)


def verify_regions(raw: bytes, le: int, objects: list[dict], refs: dict[int, list[int]]) -> None:
    """Verify every VERIFIED_REGIONS entry against NORWIND.EXE LE:2 bytes and LE:1 fixups."""
    le2 = objects[1]["payload"]
    for reg in VERIFIED_REGIONS:
        chunk = le2[reg.start : reg.end]
        if len(chunk) != reg.end - reg.start:
            raise ValueError(f"Out of bounds LE:2 region {reg.ann_id}")
        if reg.expected_sha256 is not None:
            actual = hashlib.sha256(chunk).hexdigest()
            if actual != reg.expected_sha256:
                raise ValueError(f"SHA-256 mismatch for {reg.ann_id}: expected {reg.expected_sha256}, got {actual}")
        else:
            if any(b != 0 for b in chunk):
                raise ValueError(f"Expected zero-initialized LE:2 buffer for {reg.ann_id}")
        for target, site in reg.required_le1_refs:
            if target not in refs or site not in refs[target]:
                raise ValueError(f"Missing LE:1 fixup {site:05X} -> LE:2 {target:04X} for {reg.ann_id}")


def report(refs: dict[int, list[int]], excluded: set[int] = set()) -> list[str]:
    lines = [
        "# Адресные поправки LE:1 → LE:2",
        "",
        "Отчёт сгенерирован автоматически командой `python3 tools/le2_references.py --game \"$GAME\" --write-index`.",
        f"Всего уникальных адресов LE:2 в таблице поправок LE:1: **{len(refs)}**, всего ссылок: **{sum(len(v) for v in refs.values())}**.",
        "",
        "Слева указано смещение в LE:2, справа — адреса начала четырёхбайтовых операндов в LE:1.",
        "",
        "| LE:2 | Число | LE:1 |",
        "|---|---:|---|",
    ]
    for target in sorted(refs.keys() - set(excluded)):
        sites = refs[target]
        preview = ", ".join(f"{s:05X}" for s in sites[:12])
        if len(sites) > 12:
            preview += f", … (+{len(sites) - 12})"
        lines.append(f"| {target:04X} | {len(sites)} | {preview} |")
    lines.append("")
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--unreviewed", action="store_true")
    parser.add_argument("--verify", action="store_true", help="Verify all VERIFIED_REGIONS against NORWIND.EXE")
    parser.add_argument("--write-index", action="store_true", help="Write docs/le2-references.md")
    parser.add_argument("--check", action="store_true", help="Exit non-zero if docs/le2-references.md is out of date")
    args = parser.parse_args()

    raw = (args.game / "NORWIND.EXE").read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXE_SHA256:
        raise ValueError("Unexpected NORWIND.EXE")
    le, objects = read_le_objects(raw, INNER_MZ)
    refs = references(raw, le, objects)
    if args.verify:
        verify_regions(raw, le, objects, refs)
        print(f"Verified {len(VERIFIED_REGIONS)} LE:2 regions ({sum(r.end - r.start for r in VERIFIED_REGIONS)} bytes)")
    excluded: set[int] = set()
    if args.unreviewed:
        path = ROOT / "data" / "reverse_engineering" / "annotations.json"
        for row in json.loads(path.read_text(encoding="utf-8"))["regions"]:
            if row["module"] == "LE:2" and row["status"] != "unreviewed":
                excluded.update(range(row["start"], row["end"]))
    text = "\n".join(report(refs, excluded))
    if args.check:
        actual = INDEX_DOC_PATH.read_text(encoding="utf-8") if INDEX_DOC_PATH.is_file() else ""
        if actual != text:
            print(
                f"{INDEX_DOC_PATH.relative_to(ROOT)} is out of date; "
                're-run: python3 tools/le2_references.py --game "$GAME" --write-index',
                file=sys.stderr,
            )
            return 1
        print(f"OK: {INDEX_DOC_PATH.relative_to(ROOT)} is up to date.")
        return 0
    if args.write_index:
        INDEX_DOC_PATH.write_text(text, encoding="utf-8")
        print(f"Wrote {INDEX_DOC_PATH.relative_to(ROOT)}")
    elif not args.verify:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
