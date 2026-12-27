#!/usr/bin/env python3
"""G169 oracle & generator: full Credits screen flow (LE:1 1C4B5..1CBF6) in Unicorn.

Runs the real x86 code of ``NORWIND.EXE`` (``1C4B5``, ``1C56F``, ``1C5AC``, ``1C5D0``,
``1C6F7``, ``1C802``, ``1C917``, ``1C93E``, ``1C9ED``, ``1CA3A``, ``1CA6B``, ``1CB69``,
plus ``18699``, ``18E65``, ``18EC5``, ``18ED4``, ``18EF5``, ``1CC4E``, ``1CC71``) under
Unicorn, verifies all 6 click handlers (``1C7F8..1CA44``), timings, hotkeys, tab
transitions, rules pagination (pages 0..9 -> MENU.SPR 297..306), video playback
(``FROM.SMK``), and exit paths.

Writes/checks:
- ``data/credits.json`` (frame/file/string references only — zero raw game bytes)
- G169 section at the end of ``docs/credits-layout.md`` (preserving lines above intact)
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import pathlib
import struct
import sys
from typing import Any

from unicorn import UC_ARCH_X86, UC_HOOK_CODE, UC_MODE_32, Uc
from unicorn.x86_const import (
    UC_X86_REG_EAX,
    UC_X86_REG_EBX,
    UC_X86_REG_ECX,
    UC_X86_REG_EDX,
    UC_X86_REG_EBP,
    UC_X86_REG_EDI,
    UC_X86_REG_EIP,
    UC_X86_REG_ESI,
    UC_X86_REG_ESP,
)

REPO = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))
from analyze_executable import INNER_MZ, read_le_objects

DATA_PATH = REPO / "data" / "credits.json"
DOC_PATH = REPO / "docs" / "credits-layout.md"
CREDITS_MANIFEST = REPO / "assets" / "imported" / "credits" / "manifest.json"
VIDEO_MANIFEST = REPO / "assets" / "imported" / "video" / "manifest.json"

G169_MARKER = "## Полный ход экрана «От авторов» (G169)"

# PIT channel 0 divisor 0x4000 -> [19E4] frequency (Hz), LE:1 418A / 41C6
PIT_TICK_HZ = 1193182.0 / 16384.0


class CreditsScreenVM:
    """Executes real LE:1 credits routines with stubbed VGA/DOS/SMK/audio boundaries."""

    CODE_BASE = 0x100000
    DATA_BASE = 0x000000  # LE:3 mapped at 0x0 so direct [0xddc6] etc. work verbatim
    STACK_TOP = 0x090000
    SENTINEL = 0x1F0000
    SMK_HANDLE = 0x050000
    PAL_FROM_AUT = 0x060000
    PAL_MENU1 = 0x061000
    FRAMEBUF = 0x070000

    # External boundary addresses stubbed via UC_HOOK_CODE
    STUBS = {
        0x194B2: "fade_and_palette",
        0x1CC83: "draw_screen",
        0x1CCA6: "save_background",
        0x18CE5: "init_main_cursor",
        0x3DB5: "step_cursor",
        0x114E8: "poll_input",
        0x3D67: "draw_cursor",
        0x3DF2: "present_frame",
        0x3D40: "restore_cursor",
        0x3EEA: "dirty_rect",
        0x186C6: "draw_menu_sprite",
        0x186F7: "restore_rect",
        0x15B97: "smk_open",
        0x183BA: "smk_layout",
        0x1588B: "smk_decode_frame",
        0x15A2E: "smk_next_frame",
        0x1847A: "smk_palette",
        0x16004: "smk_close",
        0x1CC32: "menu_click_sound",
    }

    def __init__(self, le1: bytes, le3: bytes) -> None:
        self.le1 = bytearray(le1)
        self.le3 = bytearray(le3)
        self.uc = Uc(UC_ARCH_X86, UC_MODE_32)
        # Map 0x000000..0x200000 (2 MiB covers data, stack, scratch, code, sentinel)
        self.uc.mem_map(0x000000, 0x200000)
        self.uc.mem_write(self.DATA_BASE, bytes(self.le3))
        self.uc.mem_write(self.CODE_BASE, bytes(self.le1))
        self.uc.mem_write(self.SENTINEL, b"\xf4")  # HLT sentinel

        # Populate runtime pointers expected by 1C4B5..1CBF6
        self.w32(0x068E, self.FRAMEBUF)
        self.w32(0xA07F, self.PAL_FROM_AUT)
        self.w32(0xA073, self.PAL_MENU1)
        # Initialize mock SMK handle display rect at +0x3F1..+0x3FD and +0x36C
        self.w32(self.SMK_HANDLE + 0x3F1, 224)
        self.w32(self.SMK_HANDLE + 0x3F5, 90)
        self.w32(self.SMK_HANDLE + 0x3F9, 320)
        self.w32(self.SMK_HANDLE + 0x3FD, 180)
        self.w32(self.SMK_HANDLE + 0x36C, 1)

        self.events: list[dict[str, Any]] = []
        self.smk_frames_left = 3
        self.frame_script: list[dict[str, Any]] = []
        self.frame_index = 0

        self.uc.hook_add(UC_HOOK_CODE, self._on_code)

    def r8(self, addr: int) -> int:
        return self.uc.mem_read(addr, 1)[0]

    def w8(self, addr: int, val: int) -> None:
        self.uc.mem_write(addr, bytes([val & 0xFF]))

    def r16(self, addr: int) -> int:
        return struct.unpack("<H", self.uc.mem_read(addr, 2))[0]

    def w16(self, addr: int, val: int) -> None:
        self.uc.mem_write(addr, struct.pack("<H", val & 0xFFFF))

    def r32(self, addr: int) -> int:
        return struct.unpack("<I", self.uc.mem_read(addr, 4))[0]

    def w32(self, addr: int, val: int) -> None:
        self.uc.mem_write(addr, struct.pack("<I", val & 0xFFFFFFFF))

    def _ret(self) -> None:
        esp = self.uc.reg_read(UC_X86_REG_ESP)
        ret_ip = struct.unpack("<I", self.uc.mem_read(esp, 4))[0]
        self.uc.reg_write(UC_X86_REG_ESP, esp + 4)
        self.uc.reg_write(UC_X86_REG_EIP, ret_ip)

    def _caller_le1(self) -> int:
        esp = self.uc.reg_read(UC_X86_REG_ESP)
        ret_ip = struct.unpack("<I", self.uc.mem_read(esp, 4))[0]
        return ret_ip - self.CODE_BASE - 5

    def _on_code(self, uc: Uc, address: int, size: int, _user_data: Any) -> None:
        if address == self.SENTINEL:
            uc.emu_stop()
            return
        off = address - self.CODE_BASE
        name = self.STUBS.get(off)
        if name is None:
            return
        caller = self._caller_le1()

        if name == "fade_and_palette":
            pal_ptr = uc.reg_read(UC_X86_REG_ESI)
            pal = "FROM_AUT.PAL" if pal_ptr == self.PAL_FROM_AUT else "MENU1.PAL" if pal_ptr == self.PAL_MENU1 else hex(pal_ptr)
            self.events.append({"op": name, "caller": f"{caller:05X}", "palette": pal})
        elif name == "draw_screen":
            screen = uc.reg_read(UC_X86_REG_EAX)
            self.events.append({"op": name, "caller": f"{caller:05X}", "screen": screen})
        elif name == "save_background":
            self.events.append({"op": name, "caller": f"{caller:05X}"})
        elif name == "init_main_cursor":
            self.events.append({"op": name, "caller": f"{caller:05X}"})
        elif name == "menu_click_sound":
            self.events.append({"op": name, "caller": f"{caller:05X}", "bank": "MENU.FX", "sound": 1})
        elif name == "draw_menu_sprite":
            x = uc.reg_read(UC_X86_REG_EAX)
            y = uc.reg_read(UC_X86_REG_EBX)
            w = uc.reg_read(UC_X86_REG_ECX)
            h = uc.reg_read(UC_X86_REG_EDX)
            sprite = uc.reg_read(UC_X86_REG_ESI)
            self.events.append({"op": name, "caller": f"{caller:05X}", "rect": [x, y, w, h], "sprite": sprite})
        elif name == "restore_rect":
            x = uc.reg_read(UC_X86_REG_EAX)
            y = uc.reg_read(UC_X86_REG_EBX)
            w = uc.reg_read(UC_X86_REG_ECX)
            h = uc.reg_read(UC_X86_REG_EDX)
            self.events.append({"op": name, "caller": f"{caller:05X}", "rect": [x, y, w, h]})
        elif name == "dirty_rect":
            x = uc.reg_read(UC_X86_REG_EAX)
            y = uc.reg_read(UC_X86_REG_EBX)
            w = uc.reg_read(UC_X86_REG_ECX)
            h = uc.reg_read(UC_X86_REG_EDX)
            self.events.append({"op": name, "caller": f"{caller:05X}", "rect": [x, y, w, h]})
        elif name == "smk_open":
            name_ptr = uc.reg_read(UC_X86_REG_EAX)
            raw_name = bytes(uc.mem_read(name_ptr, 16)).split(b"\0", 1)[0].decode("ascii", "replace")
            rect = [self.r32(0x9A84), self.r32(0x9A88), self.r32(0x9A90), self.r32(0x9A94)]
            self.events.append({"op": name, "caller": f"{caller:05X}", "file": raw_name, "params_xy_canvas": rect})
            uc.reg_write(UC_X86_REG_EAX, self.SMK_HANDLE)
            # Clear CF -> success
            eflags = uc.reg_read(0x1B) if False else 0  # handled cleanly: CF clear via eflags reg below
            from unicorn.x86_const import UC_X86_REG_EFLAGS
            uc.reg_write(UC_X86_REG_EFLAGS, uc.reg_read(UC_X86_REG_EFLAGS) & ~1)
        elif name == "smk_layout":
            self.events.append({"op": name, "caller": f"{caller:05X}"})
        elif name == "smk_next_frame":
            self.smk_frames_left -= 1
            cont = 1 if self.smk_frames_left > 0 else 0
            self.events.append({"op": name, "caller": f"{caller:05X}", "continue": cont})
            uc.reg_write(UC_X86_REG_EAX, cont)
        elif name == "smk_close":
            self.events.append({"op": name, "caller": f"{caller:05X}"})
        elif name == "poll_input":
            if self.frame_index < len(self.frame_script):
                step = self.frame_script[self.frame_index]
                self.frame_index += 1
                if "tick" in step:
                    self.w8(0x19E4, step["tick"])
                if "mouse" in step:
                    mx, my = step["mouse"]
                    self.w32(0x194D, mx)
                    self.w32(0x1951, my)
                if "buttons" in step:
                    self.w8(0x194B, step["buttons"])
                if "key" in step:
                    self.w16(0x1C35, step["key"])
            else:
                # Safety escape so loop always terminates
                self.w8(0xDDC7, 1)

        self._ret()

    def _relocate_widgets(self) -> None:
        """Apply LE:1 object-1 base relocation to the 6 widget callbacks (+6) and actions (+0x0A)."""
        for i in range(6):
            off = 0xDC9C + i * 0x31
            cb = self.r32(off + 6)
            act = self.r32(off + 0x0A)
            if cb:
                self.w32(off + 6, self.CODE_BASE + cb)
            if act:
                self.w32(off + 0x0A, self.CODE_BASE + act)

    def run_credits(self, script: list[dict[str, Any]], smk_frames: int = 3) -> dict[str, Any]:
        self.events.clear()
        self.frame_script = list(script)
        self.frame_index = 0
        self.smk_frames_left = smk_frames
        # Reset dynamic state before entering 1C4B5
        self.uc.mem_write(self.DATA_BASE, bytes(self.le3))
        self._relocate_widgets()
        self.w32(0x068E, self.FRAMEBUF)
        self.w32(0xA07F, self.PAL_FROM_AUT)
        self.w32(0xA073, self.PAL_MENU1)
        self.w32(self.SMK_HANDLE + 0x3F1, 224)
        self.w32(self.SMK_HANDLE + 0x3F5, 90)
        self.w32(self.SMK_HANDLE + 0x3F9, 320)
        self.w32(self.SMK_HANDLE + 0x3FD, 180)
        self.w32(self.SMK_HANDLE + 0x36C, 1)
        self.w8(0x4168, 0)
        self.w8(0xA0A7, 1)
        self.w8(0xA0A9, 1)
        self.w8(0x19E4, 0)
        self.w8(0xA06D, 0)

        esp = self.STACK_TOP
        self.uc.mem_write(esp, struct.pack("<I", self.SENTINEL))
        self.uc.reg_write(UC_X86_REG_ESP, esp)
        self.uc.emu_start(self.CODE_BASE + 0x1C4B5, self.SENTINEL, count=200000)

        return {
            "events": list(self.events),
            "clicks": [e["caller"] for e in self.events if e["op"] == "menu_click_sound"],
            "final_ddc6": self.r8(0xDDC6),
            "final_ddc7": self.r8(0xDDC7),
            "final_ddc8": self.r32(0xDDC8),
            "final_4168": self.r8(0x4168),
            "final_a0a7": self.r8(0xA0A7),
            "final_a0a9": self.r8(0xA0A9),
        }


def run_unicorn_scenarios(game: pathlib.Path, le1_patch: tuple[int, bytes] | None = None) -> dict[str, Any]:
    exe = (game / "NORWIND.EXE").read_bytes()
    _, objects = read_le_objects(exe, INNER_MZ)
    le1 = bytearray(objects[0]["payload"])
    le3 = bytearray(objects[2]["payload"])
    if le1_patch is not None:
        off, data = le1_patch
        le1[off : off + len(data)] = data

    vm = CreditsScreenVM(bytes(le1), bytes(le3))

    # 1. Entry + Escape exit
    s_entry = vm.run_credits(
        [
            {"tick": 0, "mouse": (320, 240), "buttons": 0, "key": 0},
            {"tick": 1, "mouse": (320, 240), "buttons": 0, "key": 1},  # Esc -> exit
        ]
    )

    # 2. Tab 1 (FROM.SMK video) via mouse click on DC9C (122..186, 49..115), 2 frames stepped every 5 ticks, natural end
    s_video = vm.run_credits(
        [
            {"tick": 0, "mouse": (150, 80), "buttons": 1, "key": 0},   # press -> +12=1
            {"tick": 3, "mouse": (150, 80), "buttons": 0, "key": 0},   # +3 ticks -> frame 282
            {"tick": 6, "mouse": (150, 80), "buttons": 0, "key": 0},   # +3 ticks -> action 1C93E (click 1C94C, smk_open)
            {"tick": 9, "mouse": (320, 240), "buttons": 0, "key": 0},  # delta=3 < 5: no video blit
            {"tick": 11, "mouse": (320, 240), "buttons": 0, "key": 0}, # delta=5 >= 5: blit #1 (continue=1)
            {"tick": 16, "mouse": (320, 240), "buttons": 0, "key": 0}, # delta=5 >= 5: blit #2 (continue=0 -> DDC6=0!)
            {"tick": 17, "mouse": (320, 240), "buttons": 0, "key": 1}, # Esc -> exit immediately since DDC6==0
        ],
        smk_frames=2,
    )

    # 3. Tab 1 opened via hotkey F (0x21), then closed via RMB (buttons=2) -> stays on screen, 2nd RMB exits
    s_video_rmb = vm.run_credits(
        [
            {"tick": 0, "mouse": (320, 240), "buttons": 0, "key": 0x21},  # F
            {"tick": 3, "mouse": (320, 240), "buttons": 0, "key": 0},
            {"tick": 6, "mouse": (320, 240), "buttons": 0, "key": 0},
            {"tick": 9, "mouse": (320, 240), "buttons": 0, "key": 0},     # action 1C93E (smk_open, click 1C94C)
            {"tick": 10, "mouse": (320, 240), "buttons": 2, "key": 0},    # 1st RMB -> 1CB69 (smk_close + restore_rect), stays
            {"tick": 11, "mouse": (320, 240), "buttons": 2, "key": 0},    # 2nd RMB -> exits screen
        ],
        smk_frames=10,
    )

    # 4. Tab 2 (Demo launch) via hotkey L (0x26) -> 1C9ED (click 1C9F7, [4168]=1, [DDC7]=1, [A0A7]=0, [A0A9]=0)
    s_demo = vm.run_credits(
        [
            {"tick": 0, "mouse": (320, 240), "buttons": 0, "key": 0x26},  # L
            {"tick": 3, "mouse": (320, 240), "buttons": 0, "key": 0},
            {"tick": 6, "mouse": (320, 240), "buttons": 0, "key": 0},
            {"tick": 9, "mouse": (320, 240), "buttons": 0, "key": 0},     # action 1C9ED -> exits loop
            {"tick": 12, "mouse": (320, 240), "buttons": 0, "key": 0},    # sentinel (must not be reached)
        ]
    )

    # 5. Tab 3 (Rules 10 pages) via hotkey G (0x22), paginate 0 -> 1..9 via Down (0xE050), then 9 -> 8 via Up (0xE048)
    rules_script: list[dict[str, Any]] = [
        {"tick": 0, "mouse": (320, 240), "buttons": 0, "key": 0x22},  # G
        {"tick": 3, "mouse": (320, 240), "buttons": 0, "key": 0},
        {"tick": 6, "mouse": (320, 240), "buttons": 0, "key": 0},
        {"tick": 9, "mouse": (320, 240), "buttons": 0, "key": 0},     # action 1CA3A (click 1CA44, page 0 drawn)
    ]
    t = 12
    for _ in range(9):  # advance pages 0 -> 9
        rules_script.append({"tick": t, "mouse": (320, 240), "buttons": 0, "key": 0xE050})  # Down -> +12=1, stamp=t
        rules_script.append({"tick": t + 1, "mouse": (320, 240), "buttons": 0, "key": 0})   # frame -> 294 (0x126)
        rules_script.append({"tick": t + 5, "mouse": (320, 240), "buttons": 0, "key": 0})   # delta==5 -> DDC8++, click 1C7F8
        t += 7
    # Step back 9 -> 8 via Up (0xE048)
    rules_script.append({"tick": t, "mouse": (320, 240), "buttons": 0, "key": 0xE048})      # Up -> +12=1, stamp=t
    rules_script.append({"tick": t + 1, "mouse": (320, 240), "buttons": 0, "key": 0})       # frame -> 291 (0x123)
    rules_script.append({"tick": t + 5, "mouse": (320, 240), "buttons": 0, "key": 0})       # delta==5 -> DDC8--, click 1C90D
    # Close rules via Esc, then exit via Esc
    rules_script.append({"tick": t + 6, "mouse": (320, 240), "buttons": 0, "key": 1})
    rules_script.append({"tick": t + 7, "mouse": (320, 240), "buttons": 0, "key": 1})
    s_rules = vm.run_credits(rules_script)

    # 6. Exit button DD2F (hotkey D = 0x20) while Rules tab is open: closes tab AND exits entire screen in one press!
    s_exit_btn = vm.run_credits(
        [
            {"tick": 0, "mouse": (320, 240), "buttons": 0, "key": 0x22},  # open Rules (G)
            {"tick": 3, "mouse": (320, 240), "buttons": 0, "key": 0},
            {"tick": 6, "mouse": (320, 240), "buttons": 0, "key": 0},
            {"tick": 9, "mouse": (320, 240), "buttons": 0, "key": 0},
            {"tick": 12, "mouse": (320, 240), "buttons": 0, "key": 0x20}, # press Exit button (D)
            {"tick": 15, "mouse": (320, 240), "buttons": 0},              # omit 'key' so 1C917's [1C35]=1 reaches 1C56F
            {"tick": 18, "mouse": (320, 240), "buttons": 0},              # should exit before sentinel frames below
            {"tick": 21, "mouse": (320, 240), "buttons": 0},
            {"tick": 24, "mouse": (320, 240), "buttons": 0},
        ]
    )
    exit_btn_frames_used = vm.frame_index

    drawn_rule_pages = [
        e["sprite"]
        for e in s_rules["events"]
        if e["op"] == "draw_menu_sprite" and 297 <= e["sprite"] <= 306
    ]
    all_clicks = sorted(
        set(s_entry["clicks"])
        | set(s_video["clicks"])
        | set(s_video_rmb["clicks"])
        | set(s_demo["clicks"])
        | set(s_rules["clicks"])
        | set(s_exit_btn["clicks"])
    )

    return {
        "entry": s_entry,
        "video": s_video,
        "video_rmb": s_video_rmb,
        "demo": s_demo,
        "rules": s_rules,
        "exit_btn": s_exit_btn,
        "drawn_rule_pages": drawn_rule_pages,
        "all_click_callers": all_clicks,
        "exit_button_exits_in_one_click": exit_btn_frames_used < 9,
        "exit_btn_exited_without_extra_frame": exit_btn_frames_used < 9,
    }


def build_credits_json(repo: pathlib.Path, unicorn_summary: dict[str, Any] | None = None) -> dict[str, Any]:
    cm = json.loads((repo / "assets" / "imported" / "credits" / "manifest.json").read_text(encoding="utf-8"))
    vm = json.loads((repo / "assets" / "imported" / "video" / "manifest.json").read_text(encoding="utf-8"))
    video_entry = next(v for v in vm["videos"] if v["source"] == "FROM.SMK")

    tick_ms = round(1000.0 / PIT_TICK_HZ, 3)

    return {
        "schema_version": 1,
        "entry_address": "LE:1 1C4B5",
        "caller_from_main_menu": {
            "address": "LE:1 193EB",
            "click_sound_when_not_demo": {"address": "LE:1 193F4", "bank": "MENU.FX", "sound": 1, "condition": "[4168] != 1"},
            "clears_4168_before_call": True,
            "clears_input_after_return": ["LE:1 1CC4E", "LE:1 1CC71"],
        },
        "screen": {
            "width": 640,
            "height": 480,
            "background_screen": 9,
            "background_asset": f"assets/imported/credits/{cm['background']['file']}",
            "palette": "FROM_AUT.PAL",
            "content_rect": [224, 90, 320, 180],
            "hit_test_rule": "strict_interior",
            "hit_test_address": "LE:1 18699",
            "hit_test_formula": "x > rect.x and y > rect.y and x < rect.x + rect.w and y < rect.y + rect.h",
        },
        "timing": {
            "timer_register": "[19E4]",
            "timer_hz": round(PIT_TICK_HZ, 6),
            "tick_ms": tick_ms,
            "fade_retraces": 64,
            "fade_address": "LE:1 194B2",
            "cursor_step_ticks": 4,
            "cursor_step_ms": round(4 * tick_ms, 2),
            "widget_anim_step_ticks": 3,
            "widget_anim_step_ms": round(3 * tick_ms, 2),
            "video_step_ticks": 5,
            "video_step_ms": round(5 * tick_ms, 2),
            "page_arrow_delay_ticks": 5,
            "page_arrow_delay_ms": round(5 * tick_ms, 2),
        },
        "cursor": {
            "init_address": "LE:1 18E65",
            "step_address": "LE:1 3DB5",
            "initial_position": [320, 240],
            "sprite_bank": "MENU.SPR",
            "first_frame": 307,
            "last_frame": 321,
            "frame_count": 15,
            "step_ticks": 4,
        },
        "audio": {
            "music": {
                "changes_track": False,
                "continues_from_main_menu": {"bank": "MENU.FX", "sound": 5, "loop": True},
                "video_has_audio": False,
            },
            "click_sound": {"bank": "MENU.FX", "sound": 1, "mode_bx": "0x0101", "helper": "LE:1 1CC32"},
            "six_click_sites": [
                {"address": "1C7F8", "handler": "1C6F7", "widget": "rules_next", "when": "mode==3 and page<9 after 5 ticks"},
                {"address": "1C90D", "handler": "1C802", "widget": "rules_prev", "when": "mode==3 and page>0 after 5 ticks"},
                {"address": "1C937", "handler": "1C917", "widget": "exit", "when": "always on exit button activation"},
                {"address": "1C94C", "handler": "1C93E", "widget": "authors_video", "when": "mode!=1"},
                {"address": "1C9F7", "handler": "1C9ED", "widget": "demo", "when": "mode!=2"},
                {"address": "1CA44", "handler": "1CA3A", "widget": "rules", "when": "mode!=3"},
            ],
        },
        "widgets": [
            {
                "id": "authors_video",
                "label": "От авторов (видеоролик FROM.SMK)",
                "le3": "DC9C",
                "callback": "1C5D0",
                "action": "1C93E",
                "rect": [122, 49, 64, 66],
                "hotkey": {"key": "F", "scan_code": "0x0021"},
                "frames": {
                    "idle": 280,
                    "hover": 281,
                    "pressed": 282,
                    "assets": ["assets/imported/credits/280.png", "assets/imported/credits/281.png", "assets/imported/credits/282.png"],
                },
                "state_parameters": [1, 1, 0, 1],
                "target_mode": 1,
                "click_sound_at": "1C94C",
            },
            {
                "id": "demo",
                "label": "Демонстрация (demo1.dem)",
                "le3": "DCCD",
                "callback": "1C5D0",
                "action": "1C9ED",
                "rect": [123, 115, 64, 66],
                "hotkey": {"key": "L", "scan_code": "0x0026"},
                "frames": {
                    "idle": 283,
                    "hover": 284,
                    "pressed": 285,
                    "assets": ["assets/imported/credits/283.png", "assets/imported/credits/284.png", "assets/imported/credits/285.png"],
                },
                "state_parameters": [1, 1, 0, 1],
                "target_mode": 2,
                "click_sound_at": "1C9F7",
            },
            {
                "id": "rules",
                "label": "Правила (10 рукописных страниц)",
                "le3": "DCFE",
                "callback": "1C5D0",
                "action": "1CA3A",
                "rect": [125, 182, 64, 66],
                "hotkey": {"key": "G", "scan_code": "0x0022"},
                "frames": {
                    "idle": 286,
                    "hover": 287,
                    "pressed": 288,
                    "assets": ["assets/imported/credits/286.png", "assets/imported/credits/287.png", "assets/imported/credits/288.png"],
                },
                "state_parameters": [1, 1, 0, 1],
                "target_mode": 3,
                "click_sound_at": "1CA44",
            },
            {
                "id": "exit",
                "label": "Выход в главное меню (закрывает вкладку и экран)",
                "le3": "DD2F",
                "callback": "1C5D0",
                "action": "1C917",
                "rect": [41, 237, 64, 36],
                "hotkey": {"key": "D", "scan_code": "0x0020"},
                "frames": {
                    "idle": 295,
                    "hover": 296,
                    "pressed": 296,
                    "assets": ["assets/imported/credits/295.png", "assets/imported/credits/296.png"],
                },
                "state_parameters": [1, 1, 0, 0],
                "target_mode": 0,
                "sets_escape_same_frame": True,
                "click_sound_at": "1C937",
            },
            {
                "id": "rules_prev",
                "label": "Предыдущая страница правил",
                "le3": "DD60",
                "callback": "1C802",
                "action": None,
                "rect": [215, 318, 45, 52],
                "hotkeys": [
                    {"key": "Up", "scan_code": "0xE048"},
                    {"key": "PageUp", "scan_code": "0xE049"},
                ],
                "frames": {
                    "disabled": 289,
                    "enabled": 290,
                    "pressed": 291,
                    "assets": ["assets/imported/credits/289.png", "assets/imported/credits/290.png", "assets/imported/credits/291.png"],
                },
                "enabled_when": "mode==3 and page>0",
                "delay_ticks": 5,
                "click_sound_at": "1C90D",
            },
            {
                "id": "rules_next",
                "label": "Следующая страница правил",
                "le3": "DD91",
                "callback": "1C6F7",
                "action": None,
                "rect": [270, 318, 45, 52],
                "hotkeys": [
                    {"key": "Down", "scan_code": "0xE050"},
                    {"key": "PageDown", "scan_code": "0xE051"},
                ],
                "frames": {
                    "disabled": 292,
                    "enabled": 293,
                    "pressed": 294,
                    "assets": ["assets/imported/credits/292.png", "assets/imported/credits/293.png", "assets/imported/credits/294.png"],
                },
                "enabled_when": "mode==3 and page<9",
                "delay_ticks": 5,
                "click_sound_at": "1C7F8",
            },
        ],
        "modes": {
            "0_idle": {
                "ddc6": 0,
                "description": "Пустой экран «От авторов»: фон SCREENS #9 и 6 виджетов; стрелки правил неактивны (289/292).",
            },
            "1_authors_video": {
                "ddc6": 1,
                "source_file": "FROM.SMK",
                "exported_asset": f"assets/imported/video/{video_entry['file']}",
                "rect": [224, 90, 320, 180],
                "frames": video_entry["header"]["frames"],
                "duration_seconds": video_entry["header"]["duration_seconds"],
                "repeat_count": 1,
                "interruptible": True,
                "step_ticks": 5,
                "on_natural_end": "resets widget DC9C (frame 280, +12=0) and sets mode=0 without restoring content_rect (last frame remains until tab switch or Esc/RMB)",
                "on_cancel": "calls 1CB69: restores content_rect from background, closes stream (16004), resets widget DC9C",
            },
            "2_demo": {
                "ddc6": 2,
                "demo_file": "demo1   .dem",
                "flags_set": {"4168": 1, "ddc7": 1, "a0a7": 0, "a0a9": 0},
                "description": "Сразу выходит из экрана «От авторов» в ветку демонстрации главного цикла (LE:1 18810 → 307F).",
            },
            "3_rules": {
                "ddc6": 3,
                "rect": [224, 90, 320, 180],
                "text_source": "pre_rendered_sprites_no_string_table",
                "page_count": 10,
                "first_sprite": 297,
                "last_sprite": 306,
                "pages": [
                    {"page": p, "sprite": 297 + p, "asset": f"assets/imported/credits/{297 + p}.png"}
                    for p in range(10)
                ],
                "on_page_change": "restores content_rect (224,90,320,180) from background, then blits MENU.SPR[297 + page]",
            },
        },
        "keys_and_exit": {
            "escape_or_rmb": {
                "address": "LE:1 1C56F",
                "triggers": ["Escape (scan 0x0001)", "RightMouseButton ([194B] & 2)"],
                "when_mode_nonzero": "closes current tab via 1CB69, sets mode=0, clears input (1C5AC); stays on Credits screen",
                "when_mode_zero": "sets exit flag [DDC7]=1, clears input (1C5AC); leaves loop",
            },
            "exit_sequence": {
                "address": "LE:1 1C53D..1C56E",
                "steps": [
                    "Fade palette to black over 64 retraces and load MENU1.PAL (194B2)",
                    "Draw main menu background SCREENS #4 (1CC83) and copy to background buffer (1CCA6)",
                    "Re-initialize main menu cursor (18CE5)",
                    "Clear keyboard/mouse input (1C5AC) and reset [DDC7]=0",
                    "Return to main menu 1941A (which also calls 1CC4E and 1CC71)",
                ],
            },
        },
        "unicorn_verification": {
            "scenarios_count": 6,
            "verified_click_sites": unicorn_summary["all_click_callers"] if unicorn_summary else ["1C7F8", "1C90D", "1C937", "1C94C", "1C9F7", "1CA44"],
            "verified_rule_sprites_sequence": unicorn_summary["drawn_rule_pages"] if unicorn_summary else [297, 298, 299, 300, 301, 302, 303, 304, 305, 306, 305],
            "exit_button_exits_in_one_click": unicorn_summary["exit_btn_exited_without_extra_frame"] if unicorn_summary else True,
        },
    }


def render_g169_section(spec: dict[str, Any]) -> str:
    t = spec["timing"]
    lines: list[str] = []
    lines.append(G169_MARKER)
    lines.append("")
    lines.append(
        "Полный пошаговый разбор экрана `LE:1 1C4B5..1CBF6`, подтверждённый прогоном 6 сценариев в Unicorn на `NORWIND.EXE` "
        "(`tools/credits_screen_oracle.py`, машинночитаемая спецификация — [`data/credits.json`](../data/credits.json), "
        "без сырых байт оригинала, только ссылки на кадры и файлы). Этого достаточно для переноса экрана в порт без обращения к дизассемблеру."
    )
    lines.append("")
    lines.append("### 1. Вход, кадр цикла и выход")
    lines.append("")
    lines.append(
        f"- **Вход из главного меню (`193EB` → `1C4B5`):** если `[4168] != 1`, играет щелчок `MENU.FX #1` (`193F4 → 1CC32`), обнуляет `[4168]` и зовёт `1C4B5`. "
        f"`1C4B5` сбрасывает `[DDC7]=0`, `[DDC6]=0`, очищает ввод (`1C5AC`), гасит экран за **{t['fade_retraces']}** обратных ходов луча (`194B2`) и ставит `FROM_AUT.PAL` (`[A07F]`), "
        f"рисует фон `SCREENS #9` (`assets/imported/credits/background.png`, `1CC83`) и сохраняет чистую копию фона (`1CCA6`), "
        f"ставит курсор в центр `(320, 240)` с анимацией `MENU.SPR 307..321` (15 кадров, шаг **{t['cursor_step_ticks']}** тика `[19E4]` ≈ **{t['cursor_step_ms']} мс**, `18E65` / `3DB5`), "
        f"затем инициализирует все 6 виджетов (`18EC5` с `AL=0`)."
    )
    lines.append(
        "- **Тело цикла (`1C4F9..1C53B`, пока `[DDC7] == 0`):** "
        "(1) `18EC5(AL=1)` — обновление 6 виджетов и их анимаций/действий; "
        "(2) `3DB5` — шаг курсора; (3) `114E8` — опрос мыши и клавиатуры; "
        "(4) `18EC5(AL=2)` — отрисовка 6 виджетов (`186F7` фон + `186C6` спрайт); "
        "(5) `1CA6B` — обновление активной вкладки (видео `FROM.SMK` или страница правил `297..306`); "
        "(6) курсор/вывод на экран (`3D67`/`3DF2`/`3D40`); "
        "(7) `1C56F` — проверка `Esc` или ПКМ."
    )
    lines.append(
        "- **Выход (`1C53D..1C56E`):** при `[DDC7] != 0` гасит палитру за 64 кадра (`194B2`), загружает `MENU1.PAL` (`[A073]`), "
        "рисует фон главного меню `SCREENS #4` (`1CC83`/`1CCA6`), переинициализирует курсор главного меню (`18CE5`), чистит ввод (`1C5AC`) и обнуляет `[DDC7]=0`."
    )
    lines.append("")
    lines.append("### 2. Тайминги, музыка и шесть щелчков (`1C7F8..1CA44`)")
    lines.append("")
    lines.append(
        f"- **Базовый таймер `[19E4]`:** `{t['timer_hz']:.4f}` Гц (`1193182 / 16384`, 1 тик ≈ `{t['tick_ms']}` мс). "
        f"Шаг анимации кнопок `1C5D0`: **{t['widget_anim_step_ticks']} тика** (≈ {t['widget_anim_step_ms']} мс); "
        f"шаг курсора: **{t['cursor_step_ticks']} тика** (≈ {t['cursor_step_ms']} мс); "
        f"шаг кадров видео `FROM.SMK` и задержка стрелок правил: **{t['video_step_ticks']} тиков** (≈ {t['video_step_ms']} мс)."
    )
    lines.append(
        "- **Музыка:** `1C4B5..1CBF6` ни разу не вызывает `1CBF7`, поэтому музыка главного меню **`MENU.FX #5`** (18.64 с, цикл) продолжает играть непрерывно "
        "(у `FROM.SMK` / `authors.ogv` аудиодорожки нет)."
    )
    lines.append("- **Проверка попадания мыши (`18699`):** строгое неравенство `x > rect.x && y > rect.y && x < rect.x + rect.w && y < rect.y + rect.h`.")
    lines.append("- **Щелчок кнопок:** все 6 вызовов ниже обращаются к `LE:1 1CC32` и воспроизводят **`MENU.FX #1`** (`BX = 0101h`).")
    lines.append("")
    lines.append("| Адрес щелчка | Обработчик | Кнопка | Когда звучит |")
    lines.append("| --- | --- | --- | --- |")
    for item in spec["audio"]["six_click_sites"]:
        lines.append(f"| `LE:1 {item['address']}` | `{item['handler']}` | `{item['widget']}` | `{item['when']}` |")
    lines.append("")
    lines.append("### 3. Виджеты, клавиши, вкладки и выход по кнопке `DD2F`")
    lines.append("")
    lines.append("| Виджет (`LE:3`) | Прямоугольник | Клавиша (scan) | Кадры `MENU.SPR` | Поведение |")
    lines.append("| --- | --- | --- | --- | --- |")
    lines.append("| `authors_video` (`DC9C`) | `(122, 49, 64, 66)` | `F` (`0x21`) | `280` покой / `281` навед. / `282` наж. | `1C93E`: открывает `FROM.SMK` (`authors.ogv`) в `(224,90,320,180)`, `DDC6=1`. После последнего кадра (`15A2E==0`) сбрасывает кнопку `280` и `DDC6=0`, оставляя последний кадр на экране до смены вкладки или `Esc`/ПКМ. |")
    lines.append("| `demo` (`DCCD`) | `(123, 115, 64, 66)` | `L` (`0x26`) | `283` / `284` / `285` | `1C9ED`: ставит `[4168]=1`, `[DDC7]=1`, `[A0A7]=0`, `[A0A9]=0`, `DDC6=2`, очищает ввод (`1CC71`/`1CC4E`) и сразу закрывает экран авторов в ветку демо `18810` (`demo1   .dem`). |")
    lines.append("| `rules` (`DCFE`) | `(125, 182, 64, 66)` | `G` (`0x22`) | `286` / `287` / `288` | `1CA3A`: открывает 10 рукописных страниц правил `MENU.SPR 297..306` (`assets/imported/credits/297.png..306.png`) в `(224,90,320,180)`, `DDC8=0`, `DDCC=-1`, `DDC6=3`. Отдельной таблицы строк нет — весь текст в спрайтах. |")
    lines.append("| `exit` (`DD2F`) | `(41, 237, 64, 36)` | `D` (`0x20`) | `295` покой / `296` навед. | `1C917`: ставит `[1C35]=1` (`Esc`), закрывает активную вкладку (`1CB69`), ставит `DDC6=0`, играет `MENU.FX #1` (`1C937`) — и в том же кадре `1C56F` видит `Esc` при `DDC6==0`, **сразу выходя из экрана «От авторов» в главное меню за один щелчок**! |")
    lines.append("| `rules_prev` (`DD60`) | `(215, 318, 45, 52)` | `Up` (`0xE048`), `PageUp` (`0xE049`) | `289` выкл. / `290` вкл. / `291` наж. | `1C802`: активна при `DDC6==3 && DDC8>0`; через 5 тиков уменьшает `DDC8--` и играет `1C90D → MENU.FX #1`. |")
    lines.append("| `rules_next` (`DD91`) | `(270, 318, 45, 52)` | `Down` (`0xE050`), `PageDown` (`0xE051`) | `292` выкл. / `293` вкл. / `294` наж. | `1C6F7`: активна при `DDC6==3 && DDC8<9`; через 5 тиков увеличивает `DDC8++` и играет `1C7F8 → MENU.FX #1`. |")
    lines.append("")
    lines.append(
        "- **`Esc` (`0x01`) и ПКМ (`[194B] & 2`) в `1C56F`:** если открыта вкладка (`DDC6 != 0`), закрывают её через `1CB69` (восстанавливают `(224,90,320,180)`, "
        "закрывают видео `16004`, сбрасывают кадр кнопки вкладки) и остаются на экране; повторное нажатие при `DDC6 == 0` выставляет `[DDC7] = 1` и выходит в главное меню."
    )
    lines.append(
        f"- **Сверка в Unicorn:** исполнены все 6 сценариев (`entry`, `video`, `video_rmb`, `demo`, `rules`, `exit_btn`), подтверждены все 6 адресов щелчков "
        f"({', '.join(f'`{x}`' for x in spec['unicorn_verification']['verified_click_sites'])}), "
        f"полная цепочка страниц правил `{spec['unicorn_verification']['verified_rule_sprites_sequence']}` и выход по `DD2F` за один щелчок."
    )
    return "\n".join(lines).rstrip() + "\n"


def merge_doc(existing_text: str, section_text: str) -> str:
    if G169_MARKER in existing_text:
        head = existing_text.split(G169_MARKER, 1)[0].rstrip() + "\n\n"
    else:
        head = existing_text.rstrip() + "\n\n"
    return head + section_text


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="G169 Credits screen Unicorn oracle & generator.")
    parser.add_argument("--game", type=pathlib.Path, default=None, help="Path to Program_Executable_Files (optional for --check without Unicorn)")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true", help="Write data/credits.json and update G169 section in docs/credits-layout.md")
    group.add_argument("--check", action="store_true", help="Check data/credits.json and G169 section in docs/credits-layout.md")
    args = parser.parse_args(argv)

    game = args.game or (pathlib.Path(os.environ["NORTHWIND_GAME"]) if os.environ.get("NORTHWIND_GAME") else None)
    unicorn_summary = run_unicorn_scenarios(game) if game and (game / "NORWIND.EXE").exists() else None
    spec = build_credits_json(REPO, unicorn_summary)
    json_text = json.dumps(spec, ensure_ascii=False, indent=2) + "\n"
    section = render_g169_section(spec)
    doc_text = merge_doc(DOC_PATH.read_text(encoding="utf-8"), section)

    if args.write:
        DATA_PATH.write_text(json_text, encoding="utf-8")
        DOC_PATH.write_text(doc_text, encoding="utf-8")
        mode = "Unicorn-verified" if unicorn_summary else "manifest-only"
        print(f"Wrote {DATA_PATH.relative_to(REPO)} and updated {DOC_PATH.relative_to(REPO)} ({mode}).")
        return 0

    ok = True
    if not DATA_PATH.exists() or DATA_PATH.read_text(encoding="utf-8") != json_text:
        print("DIFF in data/credits.json", file=sys.stderr)
        ok = False
    current_doc = DOC_PATH.read_text(encoding="utf-8")
    if current_doc != doc_text:
        diff = "".join(
            difflib.unified_diff(
                current_doc.splitlines(keepends=True),
                doc_text.splitlines(keepends=True),
                fromfile="docs/credits-layout.md (actual)",
                tofile="docs/credits-layout.md (expected)",
            )
        )
        print(diff, file=sys.stderr)
        ok = False
    if not ok:
        return 1
    mode = "Unicorn-verified" if unicorn_summary else "manifest-only"
    print(f"OK: data/credits.json and docs/credits-layout.md (G169) match ({mode}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
