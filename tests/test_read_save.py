from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from read_save import read_records, write_records, split_state, split_slot_header, TYPE_STATE, TYPE_SLOT_HEADER


def state_record(width=4, segments=1, armies=2, participants=1):
    header = bytearray(0xf9d)
    header[0x22], header[0x23], header[0x2c], header[0x2d], header[0x2e] = width, width, segments, armies, participants
    body = bytearray(header)
    body += bytes(width * width) + bytes(4 * width * width) + bytes(12 * width * width)
    body += bytes(segments * 0x10000) + bytes(segments * 0x2000) + bytes(0x8000) + bytes(participants * 0x1a35)
    body += b'ARMY'
    return bytes(body)


class SaveContainerTests(unittest.TestCase):
    def test_round_trip(self):
        records = [(0x00030011, state_record()), (0x00030099, b'slot')]
        data = write_records(records)
        read = read_records(data)
        self.assertEqual([(k, b) for k, _, b in read], records)
        self.assertEqual(read[0][1], 4 + 8)

    def test_keys_have_the_type_in_the_low_word(self):
        data = write_records([(0x00020099, b'x')])
        key = read_records(data)[0][0]
        self.assertEqual(key & 0xffff, TYPE_SLOT_HEADER)
        self.assertEqual(key >> 16, 2)

    def test_truncated_file_is_rejected(self):
        data = write_records([(0x11, b'abcdef')])
        with self.assertRaises(ValueError):
            read_records(data[:-2])
        with self.assertRaises(ValueError):
            read_records(b'\x01\x00')

    def test_state_blocks(self):
        info = split_state(state_record(width=4, segments=1, armies=2, participants=1))
        self.assertTrue(info['complete'])
        self.assertEqual((info['width'], info['height'], info['segments'], info['participants']), (4, 4, 1, 1))
        self.assertEqual(len(info['blocks']['planes']), 12 * 16)
        self.assertEqual(info['blocks']['armies'], b'ARMY')

    def test_slot_header(self):
        header = bytes([3]) + (0xffffffff).to_bytes(4, 'little') + (7).to_bytes(4, 'little') + bytes(range(16))
        body = header + b'name'.ljust(0x200, b'\0') + b'T' * 0x841 + b'U' * 0x841
        slot = split_slot_header(body)
        self.assertEqual((slot['participant'], slot['dword_1cad'], slot['dword_1cb1']), (3, -1, 7))
        self.assertEqual(len(slot['trees']), 2)
        self.assertEqual(slot['trees'][1][:2], b'UU')
        self.assertEqual(slot['trailing'], 0)
        with self.assertRaises(ValueError):
            split_slot_header(b'short')


if __name__ == '__main__':
    unittest.main()
