#!/usr/bin/env python3
"""The screen «От авторов» (LE:1 1C4B5..1CBF6) pass by pass: the loop of the original runs in Unicorn under random mouse, keys and timer, and after every pass its state goes into the fixture.

The port (scripts/OriginalCreditsScreen.cs, mode credits-screen) runs the same input. The borders (screen, palette, files of the film, sound) are the stubs of tools/credits_screen_oracle.py; the mouse poll is that of 11531..11569.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import random
import struct

from unicorn import UC_HOOK_CODE

import credits_screen_oracle as core
from analyze_executable import INNER_MZ, read_le_objects

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'tests/fixtures/credits-play.json'
KEYS = [0x21, 0x26, 0x22, 0x20, 0xE048, 0xE049, 0xE050, 0xE051, 1, 0x39]
SPOTS = [(150, 80), (150, 150), (150, 210), (70, 250), (230, 340), (290, 340), (320, 240), (122, 80), (123, 80), (185, 80), (186, 80), (150, 115), (240, 318), (240, 319), (314, 340), (315, 340)]


class Play(core.CreditsScreenVM):
    STUBS = {k: v for k, v in core.CreditsScreenVM.STUBS.items() if v != 'poll_input'} | {0x114E8: 'poll'}

    def __init__(self, le1: bytes, le3: bytes) -> None:
        super().__init__(le1, le3)
        self.rows: list[list[int]] = []
        self.film_frames = 0
        self.uc.hook_add(UC_HOOK_CODE, self._row, begin=self.CODE_BASE + 0x1C534, end=self.CODE_BASE + 0x1C534)

    def _on_code(self, uc, address, size, user):
        if address - self.CODE_BASE == 0x15B97:
            self.smk_frames_left = self.film_frames   # a film opened again starts from its first frame
        if address - self.CODE_BASE != 0x114E8:
            return super()._on_code(uc, address, size, user)
        if self.frame_index >= len(self.frame_script):
            uc.emu_stop()
            return
        step = self.frame_script[self.frame_index]
        self.frame_index += 1
        tick, x, y, buttons, key = step
        old = self.r32(0x193A)
        change = (old & 0xFFFF) != buttons
        self.w8(0x194B, old & 0xFF if change else 0)
        if change:
            self.w32(0x193A, buttons)
        self.w32(0x194D, x)
        self.w32(0x1951, y)
        self.next_tick = tick
        if key >= 0:
            self.w16(0x1C35, key)
        self._ret()

    def _row(self, uc, _address, _size, _user):
        clicks = sum(e['op'] == 'menu_click_sound' for e in self.events)
        opened = sum(e['op'] == 'smk_open' for e in self.events)
        closed = sum(e['op'] == 'smk_close' for e in self.events)
        frames = sum(e['op'] == 'smk_next_frame' for e in self.events)
        content = self.content
        for e in self.events:
            if e['op'] == 'restore_rect' and e['rect'] in ([224, 90, 320, 180], [0, 0, 640, 480]):
                content = 0
            elif e['op'] == 'draw_menu_sprite' and 297 <= e['sprite'] <= 306:
                content = e['sprite']
            elif e['op'] == 'smk_next_frame':
                content = 1
        self.content = content
        self.events.clear()
        sprites = [self.r32(0xDC9C + 49 * i + 0x28) for i in range(6)]
        held = sum((self.r8(0xDC9C + 49 * i + 0x12) & 1) << i for i in range(6))
        self.rows.append([*sprites, held, self.r8(0xDDC6), self.r8(0xDDC7), self.r32(0xDDC8), self.r16(0x1C35), self.r8(0x194B), clicks, opened, closed, frames, content])
        self.w8(0x19E4, self.next_tick)

    def play(self, script, frames):
        self.rows, self.content, self.next_tick, self.film_frames = [], 0, 0, frames
        self.run_credits(script, frames)
        return self.rows


def script(rng: random.Random, length: int):
    tick, buttons, spot, key, out = 0, 0, (320, 240), 0, []
    for _ in range(length):
        tick = (tick + rng.choice([1, 1, 1, 2, 3, 4, 7])) & 0xFF
        if rng.random() < .12:
            spot = rng.choice(SPOTS)
        if rng.random() < .2:
            buttons = rng.choices([0, 1, 2, 3], [10, 8, .5, .3])[0]
        send = -1
        if rng.random() < .12:
            send = key = rng.choices(KEYS, [3, .3, 4, .4, 3, 2, 5, 3, .6, 1])[0] if key == 0 else 0
        out.append([tick, *spot, buttons, send])
    return out


def generate(game: Path, runs: int = 60, patch: tuple[int, bytes] | None = None):
    _, objects = read_le_objects((game / 'NORWIND.EXE').read_bytes(), INNER_MZ)
    le1 = bytearray(objects[0]['payload'])
    if patch:
        le1[patch[0]:patch[0] + len(patch[1])] = patch[1]
    vm, cases = Play(bytes(le1), bytes(objects[2]['payload'])), []
    for seed in range(runs):
        rng = random.Random(1000 + seed)
        frames = rng.choice([3, 8, 40])
        steps = script(rng, 160)
        rows = vm.play(steps, frames)
        cases.append(dict(seed=seed, film_frames=frames, input=steps[:len(rows)], rows=rows))
    return dict(format_version=1, source='LE:1 1C4B5..1CBF6', columns='6 sprites, held mask, DDC6, DDC7, DDC8, 1C35, 194B, clicks, opened, closed, film frames, content', cases=cases)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--fixture', type=Path, default=FIXTURE)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    data = generate(args.game)
    text = json.dumps(data, separators=(',', ':')) + '\n'
    if args.check:
        if args.fixture.read_text() != text:
            raise SystemExit('The fixture is stale')
    else:
        args.fixture.write_text(text)
    rows = [r for c in data['cases'] for r in c['rows']]
    print(f"Credits screen: {len(data['cases'])} runs, {len(rows)} passes, clicks {sum(r[12] for r in rows)}, films {sum(r[13] for r in rows)}, pages {sorted({r[16] for r in rows})}, exits {sum(r[8] for r in rows)}")


if __name__ == '__main__':
    main()
