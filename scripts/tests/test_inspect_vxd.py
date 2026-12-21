#!/usr/bin/env python3
"""Bounded MZ/LE inspector regression tests, using artificial fixtures only."""
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "inspect-vxd.py"
SPEC = importlib.util.spec_from_file_location("inspect_vxd", SOURCE)
mod = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = mod
SPEC.loader.exec_module(mod)


def sample():
    b = bytearray(0x240)
    b[:2] = b"MZ"
    struct.pack_into("<I", b, 0x3c, 0x80)
    off = 0x80
    b[off:off + 2] = b"LE"
    struct.pack_into("<H", b, off + 0x08, 2)  # 80386
    struct.pack_into("<I", b, off + 0x40, 0xac)
    struct.pack_into("<I", b, off + 0x44, 1)
    struct.pack_into("<I", b, off + 0x58, 0xc4)
    struct.pack_into("<I", b, off + 0x5c, 0xe0)
    pos = off + 0xc4
    b[pos] = 7
    b[pos + 1:pos + 8] = b"CWBMIDI"
    struct.pack_into("<H", b, pos + 8, 0)
    b[pos + 10] = 0
    return b


class InspectorTests(unittest.TestCase):
    def test_valid_and_stable(self):
        result = mod.inspect(bytes(sample()))
        self.assertEqual(result["format"], "MZ/LE")
        self.assertEqual(result["cpu_type"], 2)
        self.assertEqual(result["object_count"], 1)
        self.assertEqual(result["resident_names"],
                         [{"name": "CWBMIDI", "ordinal": 0}])
        self.assertIsNone(result["vxd_device_id"])
        self.assertEqual(len(result["sha256"]), 64)

    def test_win386_header_declarations(self):
        b = sample()
        struct.pack_into("<H", b, 0x80 + 0x0a, 4)
        struct.pack_into("<I", b, 0x80 + 0x40, 0xc4)
        struct.pack_into("<I", b, 0x80 + 0x58, 0xdc)
        struct.pack_into("<I", b, 0x80 + 0x5c, 0xe4)
        b[0x80 + 0xdc:0x80 + 0xe0] = b"\x01V\x00\x00"
        struct.pack_into("<HH", b, 0x80 + 0xc0, 0x1234, 0x030a)
        result = mod.inspect(b)
        self.assertEqual(result["vxd_header"],
                         {"device_id": 0x1234, "ddk_version": 0x030a})
        self.assertIsNone(result["vxd_device_id"])
        struct.pack_into("<H", b, 0x80 + 0x0a, 1)
        self.assertIsNone(mod.inspect(b)["vxd_header"])

    def test_short_win386_header_does_not_decode_object_bytes(self):
        b = sample()
        struct.pack_into("<H", b, 0x80 + 0x0a, 4)
        struct.pack_into("<HH", b, 0x80 + 0xc0, 0x1234, 0x030a)
        self.assertIsNone(mod.inspect(b)["vxd_header"])

    def test_resident_names_stop_before_page_data(self):
        b = sample()
        struct.pack_into("<I", b, 0x80 + 0x5c, 0)
        # The first data page starts just before the name terminator.
        struct.pack_into("<I", b, 0x80 + 0x80, 0x80 + 0xc4 + 10)
        with self.assertRaisesRegex(mod.VxdError, "unterminated"):
            mod.inspect(b)

    def test_wrong_magic(self):
        b = sample()
        b[0] = 0
        with self.assertRaisesRegex(mod.VxdError, "MZ"):
            mod.inspect(b)
        b = sample()
        b[0x80:0x82] = b"PE"
        with self.assertRaisesRegex(mod.VxdError, "LE image"):
            mod.inspect(b)

    def test_truncated_and_out_of_bounds(self):
        with self.assertRaises(mod.VxdError):
            mod.inspect(b"MZ")
        b = sample()
        struct.pack_into("<I", b, 0x3c, 0xffffff00)
        with self.assertRaises(mod.VxdError):
            mod.inspect(b)
        b = sample()
        struct.pack_into("<I", b, 0x80 + 0x44, 4097)
        with self.assertRaisesRegex(mod.VxdError, "object"):
            mod.inspect(b)

    def test_bad_resident_table(self):
        b = sample()
        b[0x80 + 0xc4] = 30  # Crosses next table boundary.
        with self.assertRaisesRegex(mod.VxdError, "truncated"):
            mod.inspect(b)
        b = sample()
        struct.pack_into("<I", b, 0x80 + 0x58, 1)
        with self.assertRaisesRegex(mod.VxdError, "resident"):
            mod.inspect(b)

    def test_missing_resident_names(self):
        b = sample()
        struct.pack_into("<I", b, 0x80 + 0x58, 0)
        self.assertEqual(mod.inspect(b)["resident_names"], [])

    def test_vtcp_path_precedence_does_not_depend_on_size_or_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            windows = Path(tmp)
            system = windows / "SYSTEM"
            system.mkdir()
            preferred = windows / "VtCp.386"
            installed = system / "VTCP.386"
            data = bytes(sample()).ljust(47377, bytes(1))
            installed.write_bytes(data)
            (windows / "VTCP.VXD").write_bytes(b"not an alternate")
            initial = mod.audit_win95_vtcp(windows)
            self.assertEqual(initial["kb_140903_candidate"], str(installed))
            self.assertFalse(initial["windows_copy_shadows_system"])
            preferred.write_bytes(b"invalid header")
            result = subprocess.run(
                [sys.executable, str(SOURCE), "--win95-vtcp", str(windows)],
                check=True, text=True, capture_output=True)
            report = json.loads(result.stdout)
            self.assertTrue(report["windows_copy_shadows_system"])
            self.assertEqual(report["kb_140903_candidate"], str(preferred))
            first, second = report["candidates"]
            self.assertIn("header_error", first)
            self.assertTrue(second["size_matches_published_win95"])
            self.assertEqual(second["image"]["format"], "MZ/LE")
            self.assertEqual(installed.read_bytes(), data)
            self.assertEqual(preferred.read_bytes(), b"invalid header")

    def test_vtcp_missing_and_ambiguous_candidates(self):
        with tempfile.TemporaryDirectory() as tmp:
            windows = Path(tmp)
            self.assertIsNone(mod.audit_win95_vtcp(windows)["kb_140903_candidate"])
            (windows / "VTCP.386").write_bytes(b"first")
            if not (windows / "vtcp.386").exists():
                (windows / "vtcp.386").write_bytes(b"second")
                with self.assertRaisesRegex(mod.VxdError, "ambiguous"):
                    mod.audit_win95_vtcp(windows)


if __name__ == "__main__":
    unittest.main()
