#!/usr/bin/env python3
"""Exercise the read-only SYSTEM.INI command using synthetic guest files."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "inspect-win386-ini.py"


class Win386IniTests(unittest.TestCase):
    def run_ini(self, data):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "guest files.SYSTEM.INI"
            path.write_bytes(data)
            result = subprocess.run([sys.executable, str(SCRIPT), str(path)],
                                    capture_output=True, text=True)
            self.assertEqual(path.read_bytes(), data)
            return result

    def test_repeated_devices_and_separate_network_layers(self):
        result = self.run_ini(
            b"[boot]\r\nnetwork.drv=WFWNET.DRV\r\n[ 386ENH ]\r\n"
            b"Device = *int13\r\n;device=disabled.386\r\ndevice=MYNIC.386\r\n"
            b"network=*vnetbios,vnetsup.386,vredir.386,*vwc\r\n"
            b"[other]\r\ndevice=IGNORE.386\r\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["warnings"], [])
        boot, builtin, external, network = report["entries"]
        self.assertEqual(boot["value"], "WFWNET.DRV")
        self.assertEqual((builtin["line"], builtin["value"]), (4, "*int13"))
        self.assertEqual((external["line"], external["value"]), (6, "MYNIC.386"))
        self.assertEqual([x["reference"] for x in network["drivers"]],
                         ["*vnetbios", "vnetsup.386", "vredir.386", "*vwc"])
        self.assertEqual([x["kind"] for x in network["drivers"]],
                         ["builtin", "file", "file", "builtin"])

    def test_display_vdd_is_separate_from_display_driver_and_grabbers(self):
        result = self.run_ini(
            b"[boot]\r\ndisplay.drv=cga.drv\r\n286grabber=cga.gr2\r\n"
            b"386grabber=cga.gr3\r\n[boot.description]\r\ndisplay.drv=CGA\r\n"
            b"[386Enh]\r\ndisplay=vddcga.386\r\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["warnings"], [])
        display, standard_grabber, enhanced_grabber, vdd = report["entries"]
        self.assertEqual(display["value"], "cga.drv")
        self.assertEqual(standard_grabber["value"], "cga.gr2")
        self.assertEqual(enhanced_grabber["value"], "cga.gr3")
        self.assertNotIn("driver", display)
        self.assertEqual(vdd["driver"], {"reference": "vddcga.386", "kind": "file"})

    def test_builtin_display_and_duplicate_reference(self):
        result = self.run_ini(b"[386Enh]\ndisplay=*VDDVGA\ndisplay=VDDVGA30.386\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        first, second = report["entries"]
        self.assertEqual(first["driver"], {"reference": "*VDDVGA", "kind": "builtin"})
        self.assertEqual(second["driver"], {"reference": "VDDVGA30.386", "kind": "file"})
        self.assertIn("duplicate [386enh] display", report["warnings"][0])

    def test_duplicate_and_malformed_lists_are_not_merged(self):
        result = self.run_ini(b"[386Enh]\nnetwork=vnetbios.386,vwc.386\n"
                              b"network=*vnetbios,,*vwc\nnetwork=\n")
        report = json.loads(result.stdout)
        first, second, third = report["entries"]
        self.assertEqual(first["drivers"][0]["kind"], "file")
        self.assertNotIn("drivers", second)
        self.assertEqual(third["drivers"], [])
        self.assertEqual(len(report["warnings"]), 3)

    def test_dos_autostart_is_not_a_protected_mode_driver_list(self):
        result = self.run_ini(
            b"[network]\nAutoStart=NETBEUI,BASIC,POPUP\n"
            b"[386Enh]\nNetCard=NIC.386\nNetCard3=SECOND.386\n"
            b"NetMisc=*vnetbios,Helper.386\nTransport=VNB.386\n"
            b"[network drivers]\ntransport=NETBEUI.DOS\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["warnings"], [])
        startup, *protected = report["entries"]
        self.assertEqual(startup["components"], ["NETBEUI", "BASIC", "POPUP"])
        self.assertNotIn("drivers", startup)
        self.assertEqual([entry["key"] for entry in protected],
                         ["netcard", "netcard3", "netmisc", "transport"])
        self.assertEqual(protected[-1]["drivers"],
                         [{"reference": "VNB.386", "kind": "file"}])

    def test_bad_header_does_not_inherit_old_section(self):
        result = self.run_ini(b"[386Enh]\ndevice=FIRST.386\n[broken\ndevice=wrong.386")
        report = json.loads(result.stdout)
        self.assertEqual([e["value"] for e in report["entries"]], ["FIRST.386"])
        self.assertEqual(len(report["warnings"]), 1)

    def test_bom_and_ansi(self):
        for encoding in ("utf-16", "utf-8-sig", "cp1252"):
            with self.subTest(encoding=encoding):
                data = "[386Enh]\rdevice=C:\\Café\\NIC.386".encode(encoding)
                result = self.run_ini(data)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout)["entries"][0]["value"],
                                 "C:\\Café\\NIC.386")

    def test_binary_input_is_rejected(self):
        result = self.run_ini(b"[386Enh]\0device=NIC.386")
        self.assertEqual(result.returncode, 2)
        self.assertIn("unexpected NUL", result.stderr)


if __name__ == "__main__":
    unittest.main()
