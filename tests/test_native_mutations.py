"""C89. Perturb operands in private Unicorn instances only."""
import importlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tools'))

MAP_SCRIPTS = [
    ('object_scripts', 'obj-rockfall', 0x196, 0xbf, 0xbe),
    ('hermit', 'onis', 0xde0, 127, 126),
    ('rufin', 'rufin', 0x90d, 127, 126),
]
# Army number, instruction operand, original byte, replacement, affected entry.
WRK_CASES = {
    'wrk_worker': [(2, 0x764, 128, 64, '756'), (2, 0x98a, 1, 2, '986'),
                   (2, 0xa79, 1, 2, 'a75')],
    'effect_sparks': [(0, 0x70a, 8, 4, '6fe'), (0, 0x73e, 125, 126, '735')],
    'tower_tail': [(1, 0x781, 64, 32, '77f'), (2, 0xd66, 64, 32, 'd64')],
    'volcano_script': [(4, 0xa9, 1, 2, 'a0'), (4, 0xdc, 36, 37, 'd3'),
                       (4, 0x116, 1, 2, '10a')],
}


PAYLOAD = {
    "c27_ascii_byte": (0x15d2, 0x61, 0x62),
    "block16": (0x16a91, 0xe2, 0xe6),
    "block16_caller": (0x176ed, 0xc5, 0xc1),
    "block16_row_step": (0x17706, 0x51, 0x55),
}

WORKERS = {
    'worker_animation': (0x9466, 7, 6),
    'worker_approach': (0x9665, 4, 3),
    'worker_delivery': (0x900a, 0xf3, 0xe3),
    'worker_receivers': (0x8fa3, 0x91, 0x90),
}

SERVICES = {
    'update_tail': (0x434f, 25, 26),
    'wind': (0x9e7e, 232, 231),
    'music': (0x1cc0c, 1, 2),
    'ai_init': (0x1e554, 0, 1),
    'ai_squad_states': (0x1f0d1, 0xcd, 0xc9),
    'ai_garrison': (0x209b6, 1, 0),
    'command_panel': (0x6eda, 6, 5),
    'lab_screen': (0xbf58, 1, 2),
    'load_dialog': (0x12e6d, 0x60, 0x61),
    'victory_text': (0x1cce8, 0x8f, 0x90),
    'items': (0x11f28, 24, 25),
    'campaign_arrival': (0x107b9, 32, 33),
    'cursor_animation': (0x3dca, 4, 3),
    'spatial': (0x7206, 2, 3),
    'sound': (0x14191, 8, 9),
    'status_bars': (0x63ec, 34, 35),
}

BATTLE = {
    'arrow': (0x9a45, 4, 5),
    'attack': (0x8bb0, 5, 6),
    'catapult': (0xd70b, 8, 9),
    'corpse': (0x9858, 7, 0),
    'death': (0x95e5, 244, 245),
    'fire': (0xd70b, 8, 9),
    'route_pool': (0x7fc3, 15, 14),
}

MOVEMENT = {
    'visit': (0x9036, 8, 7),
    'neighbors': (0xbc46, 5, 6),
    'movement_admission': (0x7d02, 0xc7, 0xc8),
    'motion_preparation': (0x9b13, 32, 31),
    'combat': (0xbffd, 1, 2),
    'probe': (0x7a7a, 3, 2),
    'unit_motion': (0x9227, 64, 65),
    'unit_move': (0x1295b, 255, 254),
    'unit_orders': (0x8caa, 15, 14),
    'unit_walk': (0x70f2, 255, 254),
}

BUILDINGS = {
    'building_kernel': (0xbe29, 0xe0, 0xf0),
    'building_lifecycle': (0xc8ce, 3, 2),
    'construction': (0xb09a, 24, 28),
}

ECONOMY = {
    'resources': (0x2f05, 21, 25),
    'occupancy': (0x43d9, 4, 0),
    'population': (0xd42d, 5, 6),
    'production': (0xa94b, 0, 1),
    'production_step': (0xa94b, 0, 1),
    'tech': (0xa6d0, 128, 64),
}

CLEAR_ROUTES = {
    'route_search': (0x7459, 5, 6),
    'route_plan': (0x73cb, 255, 254),
}

MENU = {
    'order_dispatch': (0x61c6, 1, 2),
    'ai_visibility_filter': (0x2057e, 32, 33),
    'work_sprites': (0x1df20, 128, 127),
    'credits': (0x19481, 128, 127),
    'fog_minimap': (0xa21c, 128, 129),
    'texts': (0x692a, 31, 30),
    'menu_animation': (0x18ede, 19, 18),
    'menu_button_hover': (0x18ee8, 40, 36),
    'menu_button_press': (0x18ede, 19, 18),
    'menu_cursor': (0x18ceb, 64, 65),
    'menu_hourglass': (0x18ee8, 40, 36),
    'menu_orb': (0x1944d, 3, 2),
    'menu_widgets': (0x18ee8, 40, 36),
}

HARVEST = {
    'mine_deposits': (0xb3fa, 5, 6),
    'ore_extraction': (0xccad, 191, 255),
    'forestry': (0xd127, 7, 6),
}

DIPLOMACY = (0xe7b0, 1, 0)
LUMBERMILL = (0x40a, 10, 11)

CHANGES = {
    'campaign_windows': (0x1a8d7, 2, 3),
    'dat_wrk': (0x359b, 4, 5),
    'entry_fragments': (0x2480, 0xfc, 0xfd),
    'episode_files': (0x3324, 0, 1),
    'smacker_blocks': (0x176ed, 0xc5, 0xc1),
    'c27_extenders': (0x249, 0xfc, 0xf8),
    'c27_format_fixed': (0x14ab, 0x30, 0x31),
    'block16_loops': (0x176d1, 255, 254),
    'c27_exit': (0x489, 255, 254),
    'callback_loops': (0xe567, 30, 60),
    'clipped_rows': (0x1e051, 128, 127),
    'fog_readers': (0x5b0f, 5, 6),
    'ground_items': (0x125c8, 20, 19),
    'inventory_window': (0x125e2, 20, 19),
    'manuscript_window': (0x11f06, 3, 4),
    'message_loop': (0x1c419, 0, 1),
    'campaign_leaders': (0x1a67b, 16, 17),
    'campaign_marks': (0x1a566, 128, 129),
    'defeat_input': (0x11571, 16, 17),
    'palette_cycles': (0x1951e, 63, 62),
    'victory_services': (0x18e0b, 64, 65),
    'audio_interrupt': (0x142b2, 1, 0),
    'building_dispatch': (0xc8a2, 64, 65),
    'building_effect_services': (0xd799, 1, 0),
    'building_services': (0x8149, 40, 41),
    'c27_startup': (0x390, 240, 241),
    'campaign_roles': (0x110da, 1, 0),
    'campaign_totals': (0x1a3f4, 1, 0),
    'campaign_transitions': (0x18936, 4, 5),
    'fog_raster': (0x9f5a, 1, 0),
    'footstep_frames': (0x727c, 15, 14),
    'format_dispatch': (0xd46, 105, 104),
    'goods_dispatch': (0x11eb2, 2, 3),
    'input_interrupts': (0x4109, 224, 225),
    'mage_dispatch': (0x8248, 64, 65),
    'occupancy_claim': (0x4439, 3, 2),
    'placement_entries': (0x6a3a, 6, 7),
    'player_screen': (0x1b594, 1, 0),
    'runtime_entries': (0xae6, 104, 105),
    'screen_players': (0x1b604, 1, 0),
    'sound_environment': (0x13cfd, 61, 60),
    'stereo_mixer': (0x13f57, 128, 129),
    'waiting_visitor': (0xc5bc, 3, 2),
    'ambient_classes': (0x14886, 7, 3),
    'ambient_weights': (0x149b1, 14, 13),
    'demo_playback': (0x11623, 6, 5),
    'demo_recording': (0x11512, 3, 2),
    'worker_motion': (0x93c2, 5, 4),
    'object_cycle': (0x42da, 2, 3),
    'worker_cycle': (0x85d8, 5, 4),
    'route_contact': (0x811e, 32, 33),
    'pool_allocator': (0xa83c, 128, 64),
    'population_pool': (0xd42d, 5, 4),
}


def fixture_output(module, *inputs):
    # Compare exactly what the generator serializes (integer keys and tuple rows included).
    output = module.generate(*inputs)
    if module.__name__ in ("verify_inventory_window", "verify_manuscript_window"):
        _, output = output  # The other export is widget data.
    if module.__name__ == "verify_occupancy":
        output, _ = output  # The scenario registration profile is a separate export.
    if module.__name__ == "verify_production":
        output, _ = output  # The second export contains recruitment tables.
    return json.loads(json.dumps(output))


def private_verifier(name):
    """Give each mutation test its own preset and oracle class boundaries."""
    spec = importlib.util.spec_from_file_location("_c89_" + name, ROOT / "tools" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@unittest.skipUnless(os.environ.get('NORTHWIND_GAME'), 'needs original GAME directory')
class NativeMutations(unittest.TestCase):
    def test_group_templates(self):
        import runpy
        from tempfile import TemporaryDirectory
        checker = ROOT/'tools/verify_group_panel.py'
        source = ROOT/'scripts/OriginalGroupPanel.cs'

        def verify(path):
            with patch.object(sys, 'argv', [str(checker), '--game', os.environ['NORTHWIND_GAME'],
                                            '--source', str(path)]):
                runpy.run_path(str(checker), run_name='__main__')

        verify(source)
        with TemporaryDirectory() as directory:
            copy = Path(directory)/source.name
            for before, after, name in [('853300', '843300', 'RowTemplate'),
                                        ('0A2CFA00', '0B2CFA00', 'InfoTemplate')]:
                copy.write_text(source.read_text().replace(before, after, 1))
                with self.assertRaisesRegex(SystemExit, name+' differs'):
                    verify(copy)

    def test_extended_flags(self):
        import verify_extended_flags as mod
        expected = json.loads((ROOT/'tests/fixtures/extended-flags.json').read_bytes())
        self.assertEqual(mod.generate(), expected)
        write = mod.Uc.mem_write

        def replace_adc(cpu, address, data):
            if address == 0x1000 and data == bytes.fromhex('10d8'):
                data = bytes.fromhex('00d8')  # ADD AL,BL loses carry-in.
            return write(cpu, address, data)

        with patch.object(mod.Uc, 'mem_write', replace_adc):
            changed = mod.generate()
        self.assertEqual([name for name in expected if changed[name] != expected[name]], ['adc'])

    def test_pixel_shuffles(self):
        import hashlib
        import verify_pixel_shuffles as mod
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/pixel-shuffles.json').read_bytes())
        _, code = mod.analyze(game)
        entries = [proc[0].address for proc in mod.functions(code)]
        self.assertEqual(entries, expected['addresses'])

        def replay(raw):
            cpu = mod.Uc(mod.UC_ARCH_X86, mod.UC_MODE_32)
            cpu.mem_map(0, 0x400000)
            cpu.mem_write(0, bytes(raw))
            digest = hashlib.sha256()
            per = {}
            for entry in entries:
                block = b''.join(mod.run(cpu, entry, mod.inputs(entry, k)) for k in range(mod.INPUTS))
                per[f'{entry:x}'] = hashlib.sha256(block).hexdigest()[:10]
                digest.update(block)
            return digest.hexdigest(), per

        self.assertEqual(replay(code), (expected['sha256'], expected['per_function']))
        changed = bytearray(code)
        self.assertEqual(changed[0x16a91], 0xe2)
        changed[0x16a91] = 0xe6
        digest, per = replay(changed)
        self.assertNotEqual(digest, expected['sha256'])
        self.assertEqual([k for k in per if per[k] != expected['per_function'][k]], ['16a8e'])

    def test_building_calls(self):
        import verify_building_calls as mod
        game = Path(os.environ['NORTHWIND_GAME'])
        mod.sites(game)
        mod.registrations(game)
        mod.castles(game)
        # Disable the DAT+40 predicate for the B319 loop.
        with self.replace_instruction(mod, 0xb343, bytes([8]), bytes([0])):
            with self.assertRaises(ValueError) as error:
                mod.castles(game)
        records = error.exception.args[0]
        self.assertEqual(len(records), 18)
        self.assertFalse(any(records.values()))

    def test_fog_pass(self):
        import verify_fog_pass as mod
        import verify_fog_raster as raster
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/fog-pass.json').read_bytes())
        self.assertEqual(mod.generate(game), expected)
        with self.replace_instruction(raster, 0x9f5a, bytes([1]), bytes([0])):
            changed = mod.generate(game)
        self.assertNotEqual(changed['scratch'], expected['scratch'])
        self.assertNotEqual(changed['pixels'], expected['pixels'])

    def test_unit_action_mask(self):
        import verify_unit_actions as mod
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/unit-actions.json').read_bytes())
        # Only one of the 2500 saved cases enters 8E3C. Do not reuse its output.
        case, = [row for row in expected['cases'] if row['fn'] == 'f8e3c']

        def replay():
            inputs = {k: v for k, v in case.items() if k != 'sha256_prefix'}
            with patch.object(mod, 'cases', return_value=[inputs]):
                return mod.generate(game, list(mod.FUNCS))

        baseline = replay()
        self.assertEqual(baseline['cases'], [case])
        start = mod.ActionOracle.run

        def changed(oracle, address):
            if not getattr(oracle, '_mask_changed', False):
                site = oracle.CODE+0x8e3f
                self.assertEqual(oracle.cpu.mem_read(site, 1), bytes([15]))
                oracle.cpu.mem_write(site, bytes([0]))
                oracle._mask_changed = True
            return start(oracle, address)

        with patch.object(mod.ActionOracle, 'run', changed):
            altered = replay()
        self.assertNotEqual(altered['results'], baseline['results'])
        self.assertNotEqual(altered['cases'][0]['sha256_prefix'], case['sha256_prefix'])

    def test_map_scripts(self):
        game = Path(os.environ['NORTHWIND_GAME'])
        for name, fixture, site, before, after in MAP_SCRIPTS:
            with self.subTest(name=name):
                mod = private_verifier('verify_'+name)
                cls = {"object_scripts": "ObjectOracle", "hermit": "HermitOracle", "rufin": "RufinOracle"}[name]
                oracle_type = getattr(mod, cls)
                start = oracle_type.run
                expected = json.loads((ROOT/f'tests/fixtures/{fixture}.json').read_bytes())
                def replay():
                    if name != 'object_scripts':
                        return fixture_output(mod, game)
                    # The generator now draws an extra tflags value for later presets.
                    # Replay exactly the original inputs, discarding saved output prefixes.
                    cases = [{k: v for k, v in c.items() if k != 'sha256_prefix'}
                             for c in expected['cases']]
                    with patch.object(mod, 'cases', return_value=cases):
                        return fixture_output(mod, game)

                self.assertTrue(replay() == expected, name)
                def changed(oracle, *args, **kwargs):
                    if not getattr(oracle, '_script_changed', False):
                        address = oracle.WRK + site
                        self.assertEqual(oracle.cpu.mem_read(address, 1), bytes([before]))
                        oracle.cpu.mem_write(address, bytes([after]))
                        oracle._script_changed = True
                    return start(oracle, *args, **kwargs)

                with patch.object(oracle_type, 'run', changed):
                    result = replay()
                self.assertEqual(result['source_sha256'], expected['source_sha256'])
                self.assertNotEqual(result['results'], expected['results'])

    def test_map_scripts_ignore_another_audits_hermit_boundary(self):
        # G135's final mage-blast probe uses this narrower range on its shared
        # HermitOracle. C89 must execute its original kernels independently.
        shared = importlib.import_module("verify_hermit")
        foreign = {"hermit": ([(0xee38, 0xee49)], [(0x2f75, 0x3010)])}
        with patch.object(shared.HermitOracle, "RANGES", foreign):
            self.test_map_scripts()
            self.assertIs(shared.HermitOracle.RANGES, foreign)

    def test_snapshot_byte_routes(self):
        from tempfile import TemporaryDirectory
        import struct
        import verify_snapshot_route as snap
        from analyze_executable import INNER_MZ, read_le_objects
        from verify_campaign_marks import EXE_SHA256
        import hashlib
        game = Path(os.environ['NORTHWIND_GAME'])
        exe = (game/'NORWIND.EXE').read_bytes()
        self.assertEqual(hashlib.sha256(exe).hexdigest(), EXE_SHA256)
        objects = read_le_objects(exe, INNER_MZ)[1]
        base = 0x1b7153
        # A flat synthetic snapshot with the executable and DS at the DOS offsets.
        with TemporaryDirectory() as directory:
            path = Path(directory)/'snapshot'
            with path.open('wb') as stream:
                stream.truncate(0x2000000)

                def put(address, raw):
                    stream.seek(address)
                    stream.write(raw)

                put(base, objects[0]['payload'])
                put(snap.DS+0x19c7, objects[1]['payload'][0x19c7:0x19e0])
                for slot, value in ((0x18de, 8), (0x18e2, 8), (0x6aa, 0x400000),
                                    (0x6ce+2*0x56, 0x500000), (0x18ee, 0x600000),
                                    (0x18fe, 0x700000), (0x18d2, 0x800000)):
                    put(snap.DS+slot, struct.pack('<I', value))
                put(0x500003, bytes([1, 1]))
                put(0x500058, bytes([8]))
                put(0x400001, bytes([2]))
                put(0x400005, struct.pack('<II', 48, 48))
                put(0x40000e, bytes([1]))
            cpu, data = snap.load(path, base)

        for goal, expected in [((6, 1), [2]*5), ((6, 6), [3]*5), ((6, 2), [3, 2, 2, 2, 2]),
                               ((3, 2), [3, 2]), ((1, 1), [])]:
            address, steps = snap.search(cpu, data, base, 1, goal)
            self.assertEqual(steps, expected)
            if steps:
                self.assertEqual(cpu.mem_read(address, len(steps)+1), bytes(steps+[255]))
            else:
                self.assertEqual(address, 0xffffffff)
        self.assertEqual(cpu.mem_read(base+0x7459, 1), bytes([5]))
        cpu.mem_write(base+0x7459, bytes([6]))
        cpu.ctl_remove_cache(base+0x73f5, base+0x7a03)
        self.assertEqual(snap.search(cpu, data, base, 1, (6, 1))[1], [3, 2, 2, 2, 2])

    def replace_instruction(self, mod, site, before, after):
        make = mod.machine

        def altered(path):
            cpu = make(path)
            self.assertEqual(cpu.mem_read(mod.BASE+site, len(before)), before)
            cpu.mem_write(mod.BASE+site, after)
            return cpu

        return patch.object(mod, 'machine', altered)

    def test_screen_images(self):
        from tempfile import TemporaryDirectory
        import verify_campaign_window_assets as icons
        import verify_transition_screens as screens
        import verify_work_358 as work
        game = Path(os.environ['NORTHWIND_GAME'])
        icons.verify(game, icons.OUTPUT)
        with self.replace_instruction(icons, 0x19481, b'\x80', b'\x7f'):
            with self.assertRaisesRegex(ValueError, 'Pixel mismatch 1B0A8'):
                icons.verify(game, icons.OUTPUT)

        with TemporaryDirectory() as path:
            rows = screens.capture(game, Path(path))
            self.assertEqual([r['screen'] for r in rows], [8, 9, 13])
            with self.replace_instruction(screens, 0x1c4cb, b'\x7f', b'\x83'):
                with self.assertRaisesRegex(ValueError, 'Screen 9 indices or palette mismatch'):
                    screens.capture(game, Path(path))

        def events():
            cpu = work.machine(game)
            cpu.reg_write(work.UC_X86_REG_ESP, 0x80000)
            data = work.read_le_objects((game/'NORWIND.EXE').read_bytes(), work.INNER_MZ)[1][2]['payload']
            work.check_widget_events(cpu, data)

        events()
        with self.replace_instruction(work, 0x11221, bytes([2]), bytes([4])):
            with self.assertRaises(ValueError) as error:
                events()
        self.assertEqual(error.exception.args[0][1], 3)

    def test_screen_transitions(self):
        import verify_screen_exit as exits
        import verify_campaign_audio as audio
        import verify_menu_cycle as menu
        game = Path(os.environ['NORTHWIND_GAME'])
        hashes = json.loads((ROOT/'tests/fixtures/screen-exit.json').read_bytes())['hashes']

        for entry in (0x32bb, 0x32db):
            self.assertEqual(exits.exits(game, entry), hashes[f'{entry:X}'])
        # Only 32DB issues the final 11460 call.
        with self.replace_instruction(exits, 0x32f9, bytes.fromhex('32c0'), bytes.fromhex('b001')):
            self.assertEqual(exits.exits(game, 0x32bb), hashes['32BB'])
            self.assertNotEqual(exits.exits(game, 0x32db), hashes['32DB'])

        audio.check(game)
        with self.replace_instruction(audio, 0x1cc0c, bytes([1]), bytes([2])):
            with self.assertRaisesRegex(ValueError, 'Mixer mismatch in case 0, 1CBF7'):
                audio.check(game)

        menu.replay(game, 0)
        with self.replace_instruction(menu, 0x18c94, bytes([0]), bytes([2])):
            with self.assertRaisesRegex(ValueError, 'Unexpected menu sequence'):
                menu.replay(game, 0)

    def test_scenario_read_size(self):
        import verify_scenario_tail as mod
        game = Path(os.environ['NORTHWIND_GAME'])
        mod.verify(game)
        create = mod.machine

        def changed(path):
            cpu = create(path)
            self.assertEqual(cpu.mem_read(mod.BASE+0x2e36, 4), bytes.fromhex('00040000'))
            cpu.mem_write(mod.BASE+0x2e36, bytes([1]))
            return cpu

        with patch.object(mod, 'machine', changed):
            with self.assertRaises(ValueError) as failure:
                mod.verify(game)
        self.assertEqual(failure.exception.args, ((1, [(0x30000, 1025)]),))

    def test_non_code_spans(self):
        import verify_entry_padding as padding
        import verify_le_data as data
        from analyze_executable import INNER_MZ, read_le_objects
        game = Path(os.environ['NORTHWIND_GAME'])
        code = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][0]['payload']
        padding.verify(code)
        data.check(code)
        for start, length, _, _ in padding.PADDING:
            for address in range(start-1, start+length+1):
                altered = bytearray(code)
                altered[address] ^= 1
                with self.assertRaisesRegex(ValueError, f'layout at {start:X}$'):
                    padding.verify(altered)
        for start, expected in data.SPANS.items():
            for address in range(start, start+len(expected)):
                altered = bytearray(code)
                altered[address] ^= 1
                with self.subTest(address=address), self.assertRaises(ValueError):
                    data.check(altered)

    def test_cfac_argument(self):
        import verify_cfac_calls as mod
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/cfac-calls.json').read_bytes())
        self.assertEqual(mod.generate(game), expected)
        original = Path.read_bytes

        def changed(path):
            data = original(path)
            if path != game/'ARMY__00.WRK':
                return data
            self.assertEqual(data[0x8c2:0x8c6], bytes.fromhex('32c0b403'))
            return data[:0x8c5]+bytes([0])+data[0x8c6:]

        with patch.object(Path, 'read_bytes', changed):
            actual = mod.generate(game)
        # AX now aliases LE:1+11BD3. Only three distinct inputs remain.
        self.assertEqual(expected['sites']['ARMY__00.WRK+8CB'], 768)
        expected['sites']['ARMY__00.WRK+8CB'] = 0
        expected['hashes'].pop('768')
        self.assertEqual(actual, expected)

    def test_wrk_entries(self):
        game = Path(os.environ['NORTHWIND_GAME'])
        original = Path.read_bytes
        for name, mutations in WRK_CASES.items():
            mod = importlib.import_module('verify_'+name)
            stem = name.replace('_', '-')
            baseline = json.loads((ROOT/f'tests/fixtures/{stem}.json').read_bytes())
            self.assertEqual(mod.generate(game), baseline)
            for army, address, before, after, entry in mutations:
                def changed(path):
                    data = original(path)
                    if path != game/f'ARMY__{army:02}.WRK':
                        return data
                    self.assertEqual(data[address], before)
                    return data[:address]+bytes([after])+data[address+1:]

                with self.subTest(name=name, entry=entry), patch.object(Path, 'read_bytes', changed):
                    result = mod.generate(game)
                    self.assertEqual(result.keys(), baseline.keys())
                    self.assertEqual([k for k in result if result[k] != baseline[k]], [entry])

    def test_participant_capacity(self):
        import verify_participant_capacity as mod
        game = Path(os.environ['NORTHWIND_GAME'])
        mod.verify(game)
        create = mod.machine
        for site, old, new, error in (
            (0x2e4c, 0xc8, 0xc0, 'Unexpected participant count for 1$'),
            (0xfae8, 0x50, 0x4f, 'Save snapshot mismatch'),
            (0xfdbe, 16, 15, 'Load mismatch at 0$'),
        ):
            def changed(path):
                cpu = create(path)
                self.assertEqual(cpu.mem_read(mod.BASE+site, 1), bytes([old]))
                cpu.mem_write(mod.BASE+site, bytes([new]))
                return cpu

            with self.subTest(site=site), patch.object(mod, 'machine', changed):
                with self.assertRaisesRegex(ValueError, error):
                    mod.verify(game)

    def test_route_reachability(self):
        import verify_route_reachability as mod
        game = Path(os.environ['NORTHWIND_GAME'])
        self.assertGreater(mod.verify(game), 0)
        header, objects = mod.read_le_objects((game/'NORWIND.EXE').read_bytes(), mod.INNER_MZ)
        code = bytearray(objects[0]['payload'])
        self.assertEqual(code[0x7971:0x7976], bytes.fromhex('e912ffffff'))
        # Remove the backward edge. The tail at 7976 now becomes reachable.
        code[0x7972:0x7976] = bytes(4)
        objects[0]['payload'] = bytes(code)
        with patch.object(mod, 'read_le_objects', return_value=(header, objects)):
            with self.assertRaisesRegex(ValueError, 'reachable tail .*31094'):
                mod.verify(game)

    def test_payload_operands(self):
        from analyze_executable import read_le_objects
        game = Path(os.environ['NORTHWIND_GAME'])
        for name, (address, before, after) in PAYLOAD.items():
            module = importlib.import_module('verify_'+name)
            variants = ('masked', 'direct') if name == 'block16_row_step' else (None,)
            for variant in variants:
                with self.subTest(name=name, variant=variant):
                    stem = 'block16-pixel-dispatch' if name == 'block16' else name.replace('_', '-')
                    if variant == 'direct':
                        stem += '-direct'
                        address = 0x17783
                    args = (game, variant) if variant else (game,)
                    expected = json.loads((ROOT/f'tests/fixtures/{stem}.json').read_bytes())
                    self.assertEqual(fixture_output(module, *args), expected)

                    def altered(*inputs):
                        header, objects = read_le_objects(*inputs)
                        code = bytearray(objects[0]['payload'])
                        self.assertEqual(code[address], before)
                        code[address] = after
                        objects[0]['payload'] = bytes(code)
                        return header, objects

                    with patch.object(module, 'read_le_objects', altered):
                        changed = fixture_output(module, *args)
                    self.assertNotEqual(changed['output_sha256'], expected['output_sha256'])

    def test_watcom_tables(self):
        import verify_c27_digits as digits
        import verify_c27_watcom_banner as banner
        from analyze_executable import INNER_MZ, read_le_objects
        game = Path(os.environ['NORTHWIND_GAME'])
        exe = (game/'NORWIND.EXE').read_bytes()
        header, objects = read_le_objects(exe, INNER_MZ)
        code = objects[0]['payload']
        digits.check(code)
        self.assertEqual(banner.verify(game)[0], 107)
        for address, error in ((0x14ab, 'table'), (0x1547, 'table'),
                               (0x14f7, 'load'), (0x1596, 'load')):
            changed = bytearray(code)
            changed[address] ^= 1
            with self.assertRaisesRegex(ValueError, error):
                digits.check(changed)
        for address, error in ((0x1cd, 'targets 247'), (0x1ce, 'banner'),
                               (0x242, 'service'), (0x246, 'reentry')):
            changed = bytearray(code)
            changed[address] ^= 1
            objects[0]['payload'] = bytes(changed)
            with patch.object(banner, 'read_le_objects', return_value=(header, objects)):
                with self.assertRaisesRegex(ValueError, error):
                    banner.verify(game)

    def test_worker_operands(self):
        self.check_oracles(WORKERS)

    def test_service_operands(self):
        self.check_oracles(SERVICES)

    def test_battle_operands(self):
        self.check_oracles(BATTLE)

    def test_movement_operands(self):
        self.check_oracles(MOVEMENT)

    def test_building_operands(self):
        from verify_building_kernel import OriginalKernel
        self.check_oracles(BUILDINGS, OriginalKernel)

    def test_economy_operands(self):
        self.check_oracles(ECONOMY)

    def test_clear_routes(self):
        self.check_oracles(CLEAR_ROUTES)

    def test_menu_operands(self):
        self.check_oracles(MENU)

    def test_harvest_operands(self):
        self.check_oracles(HARVEST)

    def test_diplomacy_callback(self):
        import verify_diplomacy_windows as mod
        from analyze_executable import INNER_MZ, read_le_objects
        game = Path(os.environ['NORTHWIND_GAME'])
        data = read_le_objects((game/'NORWIND.EXE').read_bytes(), INNER_MZ)[1][2]['payload']
        expected = json.loads((ROOT/'tests/fixtures/diplomacy-windows.json').read_bytes())
        baseline = mod.generate(mod.machine(game), data)
        baseline['hashes']['EBD8'] = mod.gate(mod.machine(game))
        self.assertEqual(baseline, expected)
        site, old, new = DIPLOMACY
        cpu = mod.machine(game)
        self.assertEqual(cpu.mem_read(mod.BASE + site, 1)[0], old)
        cpu.mem_write(mod.BASE + site, bytes([new]))
        altered = mod.generate(cpu, data)['hashes']
        self.assertEqual([k for k, v in altered.items() if v != expected['hashes'][k]], ['E717'])

    def test_lumbermill_credit(self):
        import verify_lumbermill as mod
        game = Path(os.environ['NORTHWIND_GAME'])
        expected = json.loads((ROOT/'tests/fixtures/lumbermill.json').read_bytes())
        self.assertEqual(fixture_output(mod, game), expected)
        site, old, new = LUMBERMILL
        start = mod.LumbermillOracle.start

        def changed(oracle, entry):
            # The generator loads ARMY__02.WRK after constructing the oracle.
            if not getattr(oracle, '_credit_changed', False):
                address = oracle.WRK + site
                self.assertEqual(oracle.cpu.mem_read(address, 1)[0], old)
                oracle.cpu.mem_write(address, bytes([new]))
                oracle._credit_changed = True
            return start(oracle, entry)

        with patch.object(mod.LumbermillOracle, 'start', changed):
            actual = fixture_output(mod, game)
        self.assertNotEqual(actual['process']['sha256'], expected['process']['sha256'])
        self.assertEqual(actual['receive'], expected['receive'])

    def check_oracles(self, changes, base=None):
        from verify_occupancy import OccupancyOracle
        game = Path(os.environ['NORTHWIND_GAME'])
        from verify_texts import TextsOracle
        if base is None:
            base = TextsOracle if changes.keys() <= MENU.keys() else OccupancyOracle
        init = base.__init__
        for name, (site, old, new) in changes.items():
            with self.subTest(name=name):
                mod = importlib.import_module('verify_' + name)
                saved = ROOT/'tests/fixtures'/(name.replace('_', '-') + '.json')
                if name == 'fog_minimap':
                    saved = saved.with_name('fog-minimap-native.json')
                expected = json.loads(saved.read_bytes())
                inputs = (game, ROOT) if name in ('mine_deposits', 'ore_extraction') else (game,)
                if name == 'credits':
                    inputs = (game, json.loads((ROOT/'assets/imported/credits/manifest.json').read_bytes()))
                elif name == 'resources':
                    inputs = (game, ROOT/'assets/imported/scenario.json', ROOT/'tests/fixtures/construction.json')

                def replay():
                    if name not in CLEAR_ROUTES:
                        return fixture_output(mod, *inputs)
                    make = mod.make_cases
                    with patch.object(mod, 'make_cases', lambda: make()[:64]):
                        return fixture_output(mod, *inputs)['cases']

                if name in CLEAR_ROUTES:
                    expected = expected['cases'][:64]
                    self.assertEqual({c['name'] for c in expected},
                                     {f'clear-{x}-{y}' for x in range(8) for y in range(8)})
                self.assertTrue(replay() == expected, f"Baseline mismatch: {name}")

                def changed(oracle, *args, **kwargs):
                    init(oracle, *args, **kwargs)
                    address = oracle.CODE + site
                    self.assertEqual(oracle.cpu.mem_read(address, 1)[0], old)
                    oracle.cpu.mem_write(address, bytes([new]))

                with patch.object(base, '__init__', changed):
                    if name == 'work_sprites':
                        with self.assertRaisesRegex(ValueError, '^WORK 227: converter differs from native blitter$'):
                            replay()
                    elif name == 'credits':
                        with self.assertRaisesRegex(ValueError, '^Sprite 280 differs from native RLE renderer$'):
                            replay()
                    elif name == 'music':
                        with self.assertRaisesRegex(ValueError, '^Menu profile differs from native dispatch$'):
                            replay()
                    elif name == 'sound':
                        # The converter catches the bad index before the generator returns.
                        with self.assertRaisesRegex(ValueError, r'^Converter disagrees with native selection: WORK\.FX/18/52$'):
                            fixture_output(mod, *inputs)
                    elif name == 'menu_button_hover':
                        with self.assertRaises(ValueError) as error:
                            replay()
                        self.assertEqual(str(error.exception),
                                         'Mismatch (0, True, False, False, 3, 0, 0): '
                                         'native (254, 3, 0, 0) expected (255, 3, 0, 0)')
                    elif name == 'menu_orb':
                        with self.assertRaises(ValueError) as error:
                            replay()
                        changed_phase = dict(expected, phase=2)
                        self.assertEqual(str(error.exception), f'Unexpected native orb action: {changed_phase}')
                    else:
                        self.assertTrue(replay() != expected, f"Undetected mutation: {name}")

    def test_immediate_operands(self):
        game = Path(os.environ['NORTHWIND_GAME'])
        cases = [('verify_'+name, name.replace('_', '-'), *change) for name, change in CHANGES.items()]
        cases.extend([
            ('make_pointer_oracle', 'pointer-commands', 0x49a3, 4, 2),
            ('make_pointer_oracle', 'pointer-commands', 0x4c50, 1, 0),
            ('make_mission_rules', 'mission-rules', 0x44d6, 0, 1),
            ('make_mission_rules', 'mission-rules', 0x4524, 44, 45),
            ('make_timing', 'timing', 0xa155, 255, 254),
        ])
        for name, fixture, site, old, new in cases:
            with self.subTest(name=name, site=hex(site)):
                mod = importlib.import_module(name)
                saved = ROOT/'tests/fixtures'/(fixture+'.json')
                expected = json.loads(saved.read_bytes())
                self.assertEqual(fixture_output(mod, game), expected)
                create = mod.machine

                def changed(path):
                    cpu = create(path)
                    address = mod.BASE + site
                    self.assertEqual(cpu.mem_read(address, 1)[0], old)
                    cpu.mem_write(address, bytes([new]))
                    return cpu

                with patch.object(mod, 'machine', changed):
                    self.assertNotEqual(fixture_output(mod, game), expected)
