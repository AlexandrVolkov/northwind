import struct
import json
import sys
import unittest
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from interface_source import unpack_screen, glyphs, spr_records, spr_image, dialog_widgets  # noqa: E402


class InterfaceSourceTest(unittest.TestCase):
    def test_bundled_arrow_frames_are_complete(self):
        root = Path(__file__).resolve().parents[1] / 'assets/imported/interface'
        cursor = json.loads((root / 'interface.json').read_text())['arrow_cursor']
        self.assertEqual(cursor['sprites'], list(range(15)))
        self.assertEqual(cursor['cell'], [32, 32])
        with Image.open(root / cursor['atlas']) as atlas:
            self.assertEqual(atlas.size, (256, 64))
            for k in range(15):
                frame = atlas.crop((k % 8 * 32, k // 8 * 32, k % 8 * 32 + 32, k // 8 * 32 + 32))
                self.assertIsNotNone(frame.getchannel('A').getbbox())

    def test_packaged_command_metadata_matches_verified_dat_import(self):
        root = Path(__file__).resolve().parents[1]
        interface = json.loads((root / 'assets/imported/interface/interface.json').read_text())
        templates = json.loads((root / 'assets/imported/templates.json').read_text())['armies']['ARMY__02.DAT']['templates']
        self.assertEqual(interface['format_version'], 3)
        for panel, template in zip(interface['armies'][0]['templates'], templates):
            self.assertEqual(len(panel['slots']), 6)
            for slot, command in zip(panel['slots'], template['commands']):
                self.assertNotIn('handler', slot)  # The relative pointer is text, not executable WRK.
                self.assertEqual(slot['sprite'], command['icon_frame'])
                for key in ['present', 'mode', 'raw_group', 'label', 'hotkey_scan_code']:
                    self.assertEqual(slot[key], command[key])

    def test_dialog_widgets(self):
        widget = bytes([0x80, 0x32, 1, 0]) + struct.pack('<IIIBBHHB', 262, 301, 0xbbd, 8, 8, 86, 57, 0) + struct.pack('<HBHH', 0x69b, 0, 0x69b, 10)
        size, widgets = dialog_widgets(struct.pack('<IIB', 0x1e, 0xbbc, 0x32) + widget)
        self.assertEqual(size, 0x1e)
        self.assertEqual({k: widgets[0][k] for k in ['type', 'flags', 'key', 'id', 'x', 'y', 'handler', 'blit', 'width', 'height', 'frame', 'low', 'count']},
                         {'type': 0, 'flags': 0x80, 'key': 0x32, 'id': 1, 'x': 262, 'y': 301, 'handler': 0xbbd, 'blit': 8, 'width': 86, 'height': 57, 'frame': 0x69b, 'low': 0x69b, 'count': 10})
        with self.assertRaises(ValueError): dialog_widgets(struct.pack('<IIB', 0x1e, 0, 0) + widget[:-1])

    def test_bundled_laboratory_screen(self):
        root = Path(__file__).resolve().parents[1] / 'assets/imported/interface'
        lab = json.loads((root / 'interface.json').read_text())['lab_screen']
        self.assertEqual((lab['table'], lab['block'], lab['block_size'], lab['origin'], lab['size']), (0xb51, 0xb59, 0x5a, [16, 16], [448, 448]))
        self.assertEqual([(w['name'], w['x'], w['y'], w['width'], w['height'], w['first_frame'], w['last_frame']) for w in lab['widgets']],
                         [('rate', 262, 301, 86, 57, 0x69b, 0x6a4), ('staff', 373, 263, 88, 94, 0x6a5, 0x6b2), ('animation', 242, 16, 61, 106, 0x6b3, 0x6d0)])
        self.assertEqual(len(bytes.fromhex(lab['block_hex'])), 9 + 0x5a)
        with Image.open(root / lab['screen']) as screen: self.assertEqual(screen.size, (448, 448))
        for w in lab['widgets']:
            with Image.open(root / w['atlas']) as atlas:
                count = w['last_frame'] - w['first_frame'] + 1
                self.assertEqual(atlas.size, (8 * w['width'], -(-count // 8) * w['height']))

    def test_screen_rle(self):
        packed = bytes([0xc3, 7, 5, 0xc1, 0xc8, 0xc3, 1])   # 3×7, 5, literal C8h escaped as a run of one, 3×1
        data = struct.pack('<IHH', len(packed), 4, 2) + packed
        self.assertEqual(unpack_screen(data, 0), (4, 2, bytes([7, 7, 7, 5, 0xc8, 1, 1, 1])))

    def test_short_screen_is_rejected(self):
        with self.assertRaises(ValueError):
            unpack_screen(struct.pack('<IHH', 1, 4, 4) + b'\x05', 0)

    def test_spr_with_omitted_trailing_transparency(self):
        record = bytes([1, 0x82, 5, 6, 0x81, 7])   # 1 clear, 2 pixels, then 1 pixel; the rest of 2x3 is omitted
        data = struct.pack('<H', 1) + (0).to_bytes(3, 'little') + record
        [only] = spr_records(data)
        im = spr_image(only, 2, 3, bytes(v for i in range(256) for v in (i, i, i)))
        self.assertEqual([im.getpixel((x, y))[3] for y in range(3) for x in range(2)], [0, 255, 255, 255, 0, 0])
        self.assertEqual(im.getpixel((0, 1))[0], 6)

    def test_spr_through_a_colour_table(self):
        record = bytes([1, 0x82, 5, 6])   # 1E153: the skipped pixel stays clear, every drawn index goes through the table
        [only] = spr_records(struct.pack('<H', 1) + (0).to_bytes(3, 'little') + record)
        grey = bytes(v for i in range(256) for v in (i, i, i)); table = bytes((i + 100) % 256 for i in range(256))
        im = spr_image(only, 3, 1, grey, table)
        self.assertEqual([im.getpixel((x, 0)) for x in range(3)], [(0, 0, 0, 0), (105, 105, 105, 255), (106, 106, 106, 255)])

    def test_glyphs(self):
        table = bytearray(512); body = bytearray()
        for code in range(256):
            struct.pack_into('<H', table, 2 * code, 512 + len(body))
            body += bytes([2, 2, 1, 9, 0]) if code == 0x41 else bytes([0, 3, 0])
        g = glyphs(bytes(table + body))
        self.assertEqual(g[0x41], (2, 2, 1, bytes([9, 0])))
        self.assertEqual(g[0x20][:3], (0, 3, 0))


if __name__ == '__main__':
    unittest.main()
