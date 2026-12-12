import sqlite3
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from indirect_jumps import actions, widgets


class DispatchTables(unittest.TestCase):
    def test_widget_stride(self):
        records = struct.pack('<III', 8, 11, 12) + struct.pack('<III', 31, 0, 0xffffffff)
        self.assertEqual(list(widgets(records, 0, 0, 4)), [11, 31])
        self.assertEqual(list(widgets(struct.pack('<III', 42, 56, 0xffffffff), 0, 4, 0)), [42, 56])
        with self.assertRaises(ValueError):
            list(widgets(bytes(16), 0, 0, 4))

    def test_signed_offsets_from_return_address(self):
        with sqlite3.connect(':memory:') as db:
            db.executescript("""
                CREATE TABLE edges(module,address,target_module,target);
                CREATE TABLE instructions(module,address,size,view);
                INSERT INTO edges VALUES('a',2,'LE:1',1);
                INSERT INTO instructions VALUES('a',2,6,'flow-candidate'),('a',2,5,'linear-candidate');
            """)
            data = bytes(8) + struct.pack('<6i', -8, 1, 1, 2, 3, 23)
            self.assertEqual(list(actions(db, {'a': data}, 1)), [('a', 8, [0, 9, 9, 10, 11, 31])])
            with self.assertRaises(ValueError):
                list(actions(db, {'a': data[:-4] + struct.pack('<i', 24)}, 1))
