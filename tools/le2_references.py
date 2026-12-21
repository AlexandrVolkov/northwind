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
        "gm-le2-064c-dpmi-rmcs",
        0x064C,
        0x0682,
        "DPMI scratch pointer (064C) and 50-byte DPMI Real-Mode Call Structure RMCS (0650..0682)",
        None,
        ((0x064C, 0x024CE), (0x0650, 0x03AAD), (0x0654, 0x13D6B), (0x066C, 0x13D4F), (0x0674, 0x13D79)),
        "54-byte zero-initialized block: linear buffer pointer 064C (24CC/27DA/3DF2) and INT 31h AX=0300h RMCS 0650..0681 (3AAC VBE, 13D32..13DD3).",
    ),
    VerifiedLe2Region(
        "gm-le2-0682-pool-pointers",
        0x0682,
        0x06CA,
        "DPMI selectors/handles and core runtime pool pointers (VBE/FS/army/object/effect/route/AI)",
        None,
        ((0x068E, 0x0272D), (0x0696, 0x02737), (0x069E, 0x027AC), (0x06A2, 0x034FC), (0x06AA, 0x02632), (0x06B2, 0x024A2), (0x06B6, 0x02483), (0x06BA, 0x04553), (0x06C2, 0x02EE3), (0x06C6, 0x0248F)),
        "72-byte zero-initialized runtime pointer table: real-mode/VBE/screen buffers (0682..069D), FS base 069E (G8/G15), army block 06A2 (G41), object/effect/route/AI pools 06AA..06C5, counts 06C6..06C9.",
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
        "gm-le2-18ca-map-camera-state",
        0x18CA,
        0x1932,
        "Map occupancy/fog planes, dimensions, terrain tables, camera/viewport, and UI sprite pointers",
        None,
        ((0x18CE, 0x024FA), (0x18DA, 0x024E8), (0x18DE, 0x024E0), (0x18E2, 0x024DA), (0x18E6, 0x0261E), (0x18EA, 0x02614), (0x18EE, 0x038E9), (0x18FE, 0x038C7), (0x1906, 0x03928), (0x190A, 0x0391C), (0x190E, 0x0409F), (0x1912, 0x040AE)),
        "104-byte zero-initialized map & viewport descriptor: 3 occupancy planes 18CE..18D9, fog 18DA, map cells/pixels 18DE..18ED, tile/terrain tables 18EE..1905, camera/viewport 1906..1915, sprite/font pointers 1916..1931.",
    ),
    VerifiedLe2Region(
        "gm-le2-1932-input-player-slots",
        0x1932,
        0x1973,
        "Mouse/cursor/drag state, FS:135 state block (1969..1970), neutral slot (1971), and local player slot (1972)",
        None,
        ((0x1932, 0x03FD9), (0x193A, 0x045B3), (0x1946, 0x02517), (0x194B, 0x045AA), (0x1965, 0x02521), (0x1969, 0x02536), (0x1971, 0x026D9), (0x1972, 0x025DD)),
        "65-byte zero-initialized input & slot state: pointer/drag coordinates and hotspots (1932..1968, read by SkirmishMain.cs at 0x1965), FS:135 target 1969..1970, neutral slot 1971, local player slot 1972.",
    ),
    VerifiedLe2Region(
        "gm-le2-1974-leader-order-slots",
        0x1974,
        0x19C0,
        "Player leader death-watch pointer (1974..1977) and 6 × 12-byte HUD order-button slots (1978..19BF)",
        None,
        ((0x1974, 0x044CB), (0x1978, 0x05807), (0x1986, 0x046DA), (0x1992, 0x04D1C), (0x199E, 0x04C61), (0x19AA, 0x04CD5)),
        "76-byte zero-initialized block: player leader pointer 1974 (checked in 44C9) followed by 6 HUD order-button records of 12 bytes starting at 1978 (5806, 46D8..4D27).",
    ),
    VerifiedLe2Region(
        "gm-le2-19c0-command-wrk-target",
        0x19C0,
        0x19C7,
        "Active pointer command code (19C0), redraw flag/timer (19C1..19C2), and indirect WRK call target (19C3..19C6)",
        "5de16aef7fb6985446959d10ab9984ed7c1d9d05db7277410184084add4518d6",
        ((0x19C0, 0x046EC), (0x19C1, 0x03FBF), (0x19C2, 0x03FA3), (0x19C3, 0x0433F)),
        "7-byte block (initial 19C2=1): active command byte 19C0 (46EA/473A), redraw countdown/flag 19C1..19C2, and indirect WRK/effect call dword 19C3 (433D/4346, 9794/97A6).",
    ),
    VerifiedLe2Region(
        "gm-le2-19e0-ticks-rng-sound",
        0x19E0,
        0x19FE,
        "Effect pool high-water mark (19E0), frame/tick/PRNG counters (19E4..19ED), and sound/DMA pointers (19EE..19FD)",
        None,
        ((0x19E0, 0x024AE), (0x19E4, 0x03DBC), (0x19E7, 0x05B7D), (0x19E9, 0x09C0A), (0x19EA, 0x02628), (0x19EB, 0x0255A), (0x19EE, 0x06B55), (0x19F6, 0x027A0)),
        "30-byte zero-initialized timing/audio block: effect pool watermark 19E0 (9716/97AE), tick counters 19E4..19EA (EEBB reads 19E9), PRNG indices 19EB..19ED (9E43..9E6B), sound pointers 19EE..19FD.",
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
        "gm-le2-1a1a-outline-anim",
        0x1A1A,
        0x1A20,
        "Selection outline animation phase and color-cycle counters (1A1A..1A1F)",
        None,
        ((0x1A1A, 0x1DBC4), (0x1A1B, 0x0252C), (0x1A1C, 0x1DBE9), (0x1A1D, 0x1DBF1), (0x1A1E, 0x1DBD4), (0x1A1F, 0x1DC05)),
        "6-byte zero-initialized outline animation state read/updated in 1DBC2..1DC6A right before polyline scratch 1A20.",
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
        "gm-le2-1c34-isr-active-template",
        0x1C34,
        0x1C50,
        "ISR vectors (1C34..1C47), render layer (1C48), active DAT template pointer (1C49..1C4C), and pool tick flags (1C4D..1C4F)",
        "88f46e6c67e111bcfb416bcacbfcbbe17f705db42457386044db5d614021e5ad",
        ((0x1C34, 0x040F8), (0x1C35, 0x02D94), (0x1C3B, 0x040D6), (0x1C42, 0x041AE), (0x1C48, 0x1D264), (0x1C49, 0x0432C), (0x1C4E, 0x042BD)),
        "28-byte state block (initial 1C34=1, 1C4E=1): saved keyboard/timer ISR state 1C34..1C47, render layer 1C48, active DAT template pointer 1C49 (written by SkirmishActionWorld/BuildingScripts/Pits/Rockfall), effect-pool active flags 1C4D..1C4F.",
    ),
    VerifiedLe2Region(
        "gm-le2-1c50-minimap-colors",
        0x1C50,
        0x1C58,
        "Minimap participant color palette (8 bytes: 26 87 95 C0 04 53 42 60)",
        "25bcff5e4e91f20b486296463d97bb5b8276a95c6c717df9bdfa9110760aecd3",
        ((0x1C50, 0x0A317),),
        "8-byte initialized palette table indexed by participant index at LE:1 A315 (mov al, [eax + 0x1C50]).",
    ),
    VerifiedLe2Region(
        "gm-le2-1c58-selection-group",
        0x1C58,
        0x1C8A,
        "Minimap/viewport scroll offset (1C58..1C60), AI/route timers (1C61..1C6D), search bounds (1C6E..1C7D), and selection box/group state (1C7E..1C89)",
        "983456a3792c066ddc61f58402012d7c2453154664b525affade1c2752fce2e5",
        ((0x1C58, 0x025A7), (0x1C60, 0x025B3), (0x1C6E, 0x06C6F), (0x1C72, 0x0D49A), (0x1C7E, 0x04AA6), (0x1C86, 0x02531), (0x1C87, 0x0253B), (0x1C89, 0x04742)),
        "50-byte block (initial 1C60=1): viewport/minimap offsets 1C58..1C60, timers 1C61..1C6D, bounds 1C6E..1C7D, box coords 1C7E..1C85, selection mode 1C86, active player group id 1C87, flag 1C88, group count 1C89 (G39).",
    ),
    VerifiedLe2Region(
        "gm-le2-1c8e-wind-d895-clock",
        0x1C8E,
        0x1CC5,
        "Wind state FS:0C (1C8E..1C9E), walk flag (1C9F), D895 scratch (1CA1..1CA8), mission clock (1CA9), and hotseat turn timer/order (1CAD..1CC4)",
        "e2b89e332a1311b82e6f2271dd9b0d863d39c8934fa7c57dfed50c76f9f1bcf3",
        ((0x1C8E, 0x02605), (0x1C9F, 0x070BD), (0x1CA1, 0x0D8B2), (0x1CA2, 0x0D8A6), (0x1CA6, 0x0D8BA), (0x1CA9, 0x0256E), (0x1CAD, 0x036A4), (0x1CB4, 0x04495), (0x1CB5, 0x09CBA)),
        "55-byte block (initial 1CAD=-1): wind state 1C8E..1C9E (FS:0C), walk state 1C9F..1CA0, D895 target-search scratch 1CA1..1CA8 (G45), mission clock 1CA9 (EDD5/EEBB), hotseat countdown/order list 1CAD..1CC4.",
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
        "gm-le2-1ec5-mission-outcome",
        0x1EC5,
        0x1EC7,
        "Active campaign region index (1EC5) and mission outcome/exit code (1EC6)",
        None,
        ((0x1EC5, 0x02DFF), (0x1EC6, 0x030E9)),
        "2-byte zero-initialized campaign state: current region byte 1EC5 (2DFE/30C2) and mission exit/defeat/victory code 1EC6 (30E7/3198/9CDF).",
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
        "gm-le2-1f08-search-num-scratch",
        0x1F08,
        0x1F45,
        "Route/collision scratch (1F08..1F10), AC23 decimal string buffer (1F11..1F2E), and D895/AI search result scratch (1F2F..1F44)",
        None,
        ((0x1F08, 0x06D4C), (0x1F0A, 0x07DA7), (0x1F10, 0x06C68), (0x1F11, 0x0AC24), (0x1F31, 0x02668), (0x1F35, 0x0266D), (0x1F39, 0x0BA8D), (0x1F3D, 0x0BA93), (0x1F41, 0x05906)),
        "61-byte zero-initialized scratch block: route/collision flags 1F08..1F10, AC23 formatted number buffer 1F11..1F2E, D895 best-target/distance/enemy/other counts 1F31..1F40, and D7B1/AI byte scratch 1F41..1F44.",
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
        "gm-le2-272d-pathfinder-state",
        0x272D,
        0x279C,
        "Pathfinder and route-probe state block (7310..7A68), including unit footprint width/height (273F..2740)",
        "9ed86ec0a819f7708dd16bc9531817e96dd39c70e3ba4f3a7cf9241d24c9a0f6",
        ((0x272D, 0x0749A), (0x2730, 0x0739C), (0x273F, 0x04336), (0x2740, 0x043CB), (0x2744, 0x07514), (0x274E, 0x0735F), (0x278D, 0x0751C), (0x2794, 0x07331)),
        "111-byte pathfinder state block (initial 2730=FFh, 2735=FFh): footprint width/height 273F..2740 (written by SkirmishActionWorld/Rockfall/GroundItems/Pits), wave/route cursors 272D..279B.",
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
        "gm-le2-27ec-placement-offset",
        0x27EC,
        0x27F5,
        "Building placement preview pixel offset (27EC..27F3) and active placement flag (27F4)",
        None,
        ((0x27EC, 0x0AE71), (0x27F0, 0x0AE7D), (0x27F4, 0x05030)),
        "9-byte zero-initialized placement preview offset (AE70/AE7C/1D6A4/1D6AA) and active placement flag 27F4 (502E/5228).",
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
        "gm-le2-2841-placement-target",
        0x2841,
        0x284F,
        "Building placement snapped world coordinates (2841..2848), template pointer (2849..284C), and grid cell (284D..284E)",
        None,
        ((0x2841, 0x0AEBE), (0x2845, 0x0AEC4), (0x2849, 0x04FEB), (0x284D, 0x04FDA), (0x284E, 0x04FE0)),
        "14-byte zero-initialized building placement target state written in 4FD9..4FE9 and read by AEBC..AEEF.",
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
        "gm-le2-2ac0-crt-stack-seg",
        0x2AC0,
        0x2AC2,
        "Watcom CRT saved stack segment selector (mov [2AC0], ss in __xi 0144; checked by __CHK 0173)",
        None,
        ((0x2AC0, 0x00147), (0x2AC0, 0x00176)),
        "2-byte zero-initialized selector saved by LE:1 0144 (__xi entry 0) and compared with SS in __CHK (0173).",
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
        "gm-le2-2ad4-crt-startup-scalars",
        0x2AD4,
        0x2AE0,
        "Watcom CRT startup scalars and saved initial ESP (2AD4..2ADF)",
        "3552a0e7a21886ca3dd9199b0760bba8a3dc1b452fe1e1bde6836745e3d2ddbc",
        ((0x2AD4, 0x002D0), (0x2AD8, 0x0031B), (0x2ADC, 0x003FE)),
        "12-byte Watcom CRT startup state: 2AD4 (002D0), 2AD8=0x20 (0031B), 2ADC saved ESP (003FC).",
    ),
    VerifiedLe2Region(
        "gm-le2-2ae4-crt-argv-stacklow",
        0x2AE4,
        0x2AF4,
        "Watcom CRT _LpCmdLine (2AE4), _LpPgmName (2AE8), _psp selector (2AEC), and __STACKLOW (2AF0)",
        None,
        ((0x2AE4, 0x00442), (0x2AE8, 0x00448), (0x2AEC, 0x0025E), (0x2AF0, 0x00169), (0x2AF0, 0x003F8)),
        "16-byte zero-initialized Watcom startup pointers filled in cstart (LE:1 0025C..00446); 2AF0 is checked by __CHK (00167).",
    ),
    VerifiedLe2Region(
        "gm-le2-2af8-crt-env-os-flags",
        0x2AF8,
        0x2B20,
        "Watcom CRT startup/DOS/extender flags, _osmajor/_osminor (2B17..2B18), and callback ptr (2B19)",
        "8f979537c3fd0064f7cd5f861f319a3ac717c50ace85a9e799b494c53bd01b45",
        ((0x2AF8, 0x00560), (0x2AFC, 0x00586), (0x2B0C, 0x003F2), (0x2B0E, 0x0035C), (0x2B11, 0x00372), (0x2B17, 0x0026E), (0x2B19, 0x01392)),
        "40-byte Watcom CRT block: stack-probe/exit flags (2AF8..2B0B), no87 flag (2B0C), extender flags (2B0E..2B10), env ptr/seg (2B11..2B16), DOS version (2B17..2B18), callback dword (2B19=0x04C3).",
    ),
    VerifiedLe2Region(
        "gm-le2-2b20-crt-iob-table",
        0x2B20,
        0x2D28,
        "Watcom CRT __iob stdio stream table (20 × 26 bytes)",
        "fcb70001608cc9b46ecbc00115fb8f83eecb04e37c2a1a90353bf6988c67ad88",
        ((0x2B20, 0x01299), (0x2B20, 0x0131B), (0x2B20, 0x016C4), (0x2B3A, 0x00196), (0x2B61, 0x01286), (0x2D28, 0x016EC)),
        "520-byte Watcom FILE array (20 entries of 0x1A bytes starting at 2B20, loop bound cmp ecx, 0x2D28 at LE:1 016EA).",
    ),
    VerifiedLe2Region(
        "gm-le2-2d28-crt-stdio-tail",
        0x2D28,
        0x2D38,
        "Watcom CRT stdio tail marker / atexit metadata (2D28..2D37)",
        "fe9facf9e904e880b8da305220ce8c1c874125ebd829e28e4f8b015278099b6f",
        ((0x2D28, 0x016EC), (0x2D34, 0x00646)),
        "16-byte CRT block immediately after __iob: sentinel/pointer to 2DE4 and runtime pointer slot 2D34 (LE:1 00646).",
    ),
    VerifiedLe2Region(
        "gm-le2-2d38-crt-hook-ptrs",
        0x2D38,
        0x2D44,
        "Watcom CRT indirect hook pointers (3 × dword = LE:1 0x1252)",
        "58f57a9025053d2b4540982becf4b6f40bb7b3a32ce72cb0111f183729b22b30",
        ((0x2D38, 0x01258), (0x2D3C, 0x0125E), (0x2D40, 0x01276)),
        "Three 32-bit function pointers initialized to LE:1 1252 (ret), invoked indirectly in LE:1 01256..01274.",
    ),
    VerifiedLe2Region(
        "gm-le2-2d44-crt-atexit-heap",
        0x2D44,
        0x2D50,
        "Watcom CRT heap/allocator list pointers (2D44..2D4F)",
        None,
        ((0x2D44, 0x013E9), (0x2D48, 0x01411), (0x2D4C, 0x01409)),
        "12-byte zero-initialized Watcom allocator/list head pointers updated by LE:1 013E9..01458 and 01ABD..01ADD.",
    ),
    VerifiedLe2Region(
        "gm-le2-2d50-crt-signal-ptrs",
        0x2D50,
        0x2D58,
        "Watcom CRT runtime handler pointers (2 × dword = LE:1 0x1535)",
        "715a95823ed74ab116a13c10b264f0b3ba69c3987fa024979123cf8512438dc4",
        ((0x2D50, 0x00D19),),
        "Two 32-bit pointers initialized to LE:1 1535; referenced at LE:1 00D19.",
    ),
    VerifiedLe2Region(
        "gm-le2-2d58-crt-nfile-limits",
        0x2D58,
        0x2D60,
        "Watcom CRT heap granularity (2D58) and open-file handle limit _nfile (2D5C=20)",
        "be0fdbadf6d54b8ba0fca4f43574b8f5b74526107aa1dcc58706b32066f9a8e7",
        ((0x2D58, 0x01249), (0x2D58, 0x02011), (0x2D5C, 0x02049)),
        "8-byte block: 2D58 (initial 0x10, set to 0x8000 at LE:1 01249) and 2D5C=0x14 (20 open-file slots checked at LE:1 02047).",
    ),
    VerifiedLe2Region(
        "gm-le2-2d60-crt-handle-flags",
        0x2D60,
        0x2DB0,
        "Watcom CRT low-level file handle attribute table (20 × 4 bytes)",
        "457ea4059f2d280a0059ca95adc6a6ea3d783d0d87a5ff9a1b3832cf3be95834",
        ((0x2DB0, 0x0205D),),
        "80-byte table addressed indirectly through pointer [2DB0]=0x2D60 in LE:1 0205C..020A7 (stdin/stdout/stderr/stdaux/stdprn flags in entries 0..4).",
    ),
    VerifiedLe2Region(
        "gm-le2-2db0-crt-handle-table-ptr",
        0x2DB0,
        0x2DB4,
        "Watcom CRT pointer to file handle attribute table (0x2D60)",
        "16330a215ccee3460f44e474f40b144f8166ec4dd5fdacc0712a73f4fbde433f",
        ((0x2DB0, 0x0205D), (0x2DB0, 0x02082), (0x2DB0, 0x020A0)),
        "32-bit pointer initialized to LE:2 0x2D60, read at LE:1 0205C/02081/0208B/0209F.",
    ),
    VerifiedLe2Region(
        "gm-le2-2db4-crt-dos-errno-map",
        0x2DB4,
        0x2DC8,
        "Watcom CRT DOS-to-errno translation table (20 signed bytes)",
        "c5b3f92d8220eb241a64032a663efed95f0b2d23ef126cbd3e22659c7d52f2b0",
        ((0x2DB1, 0x020FE),),
        "20-byte signed error-map read via mov eax, [edx+0x2DB1]; sar eax, 24 at LE:1 020FC..02102 (effective base 0x2DB4).",
    ),
    VerifiedLe2Region(
        "gm-le2-2dc8-crt-mode-flag",
        0x2DC8,
        0x2DCC,
        "Watcom CRT runtime mode flag dword (initial 1)",
        "67abdd721024f0ff4e0b3f4c2fc13bc5bad42d0b7851d456d88d203d15aaa450",
        ((0x2DC8, 0x01DDD), (0x2DC8, 0x01EB4), (0x2DC8, 0x02207), (0x2DC8, 0x0220D)),
        "4-byte runtime flag initialized to 1, tested/updated in LE:1 01DDD/01EB4/02207/0220D.",
    ),
    VerifiedLe2Region(
        "gm-le2-2dcc-crt-init-fini-table",
        0x2DCC,
        0x2DE0,
        "Watcom CRT __xi/__yi init-fini tables (2 init + 1 fini 6-byte entries + 2 pad bytes)",
        "efda103e5b4aee23bc016fa8a1273812c915c635ea2ba2b3f2ed2fdf80c00019",
        ((0x2DCC, 0x005B3), (0x2DD8, 0x005B9), (0x2DD8, 0x005FF), (0x2DDE, 0x00605)),
        "20-byte table: __xi 2DCC..2DD8 (LE:1 0144, 1281), __yi 2DD8..2DDE (LE:1 12F9), 2 trailing zero bytes; walked by LE:1 005B1..00608.",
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
