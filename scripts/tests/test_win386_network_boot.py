#!/usr/bin/env python3
"""Exercise the launcher and kernel network policy without starting a guest."""
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


def function(source, signature):
    start = source.index(signature)
    return source[start:source.index("\n}", start) + 2]


class Win386NetworkBootTests(unittest.TestCase):
    def test_launcher_to_kernel_policy(self):
        launcher = (ROOT / "programs/win386/win386.c").read_text()
        kernel = (ROOT / "dlls/krnl386.exe16/kernel.c").read_text()
        gate = function(kernel, "static BOOL kernel_should_load_workgroups_network(")
        self.assertIn('if (kernel_should_load_workgroups_network())\n'
                      '        load_optional_boot_driver( "network.drv" );', kernel)
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "windef.h").write_text("""
#include <stdint.h>
typedef uint32_t DWORD;
typedef int32_t LONG;
typedef uint16_t WORD;
typedef uint8_t BYTE;
typedef int BOOL;
#define TRUE 1
#define FALSE 0
#define MAKEWORD(lo, hi) ((WORD)((lo) | ((hi) << 8)))
""")
            source = tmp / "probe.c"
            source.write_text("""
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "wine/win386.h"
_Static_assert(sizeof(struct water_win386_session) == 32, "layout changed");
struct win386_session_info { DWORD flags; };
static DWORD session_flags;
static BOOL WIN386_QuerySession(struct win386_session_info *info)
{
    if (!session_flags) return FALSE;
    info->flags = session_flags;
    return TRUE;
}
""" + gate + """
static int show_status(void) { return 99; }
static int run_dos_vm(char **argv) { return 98; }
static int run_system_vm(WORD ver, WORD dos, BYTE family, DWORD flags, char **argv)
{
    assert(!kernel_should_load_workgroups_network());
    session_flags = flags | WATER_WIN386_FLAG_ACTIVE | WATER_WIN386_FLAG_VMM;
    printf("%u %d %s\\n", flags, kernel_should_load_workgroups_network(), argv[0]);
    return 0;
}
""" + "\n".join(function(launcher, signature) for signature in (
                "static BOOL parse_dos_version(", "static BOOL parse_dos_family(",
                "static BOOL parse_version(", "static BOOL parse_workgroups(",
                "static uint32_t image_u32(", "static const char *inspect_driver_header(",
                "static int check_driver_image(", "static void usage(", "int main(")))
            binary = tmp / "probe"
            subprocess.run(["cc", "-std=c11", "-I", str(tmp), "-I",
                            str(ROOT / "include"), str(source), "-o", str(binary)],
                           check=True)
            cases = [
                (["--version", "3.1"], "0 0 command"),
                (["--workgroups", "3.1"], "4 1 command"),
                (["--workgroups", "3.11"], "12 1 command"),
                (["--workgroups", "3.11", "--no-network"], "28 0 command"),
                (["--no-network", "--workgroups", "3.11"], "28 0 command"),
            ]
            for args, output in cases:
                with self.subTest(args=args):
                    result = subprocess.run([binary, "--system-vm", *args, "command"],
                                            capture_output=True, text=True, check=True)
                    self.assertEqual(result.stdout.strip(), output)
            for args in ([], ["--workgroups", "3.1"]):
                result = subprocess.run([binary, "--system-vm", *args,
                                         "--no-network", "command"],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 1)
                self.assertIn("--no-network requires --workgroups 3.11", result.stderr)

            # Test the same launcher entry point with self-contained file
            # fixtures; no guest code, device initialization, or DLL loading.
            driver = tmp / "guest driver.386"
            image = bytearray(0x180)
            image[:2] = b"MZ"
            struct.pack_into("<I", image, 0x3c, 0x80)
            image[0x80:0x82] = b"LE"
            struct.pack_into("<HH", image, 0x88, 2, 4)
            struct.pack_into("<II", image, 0xc0, 0xc4, 1)

            def check(sample):
                driver.write_bytes(sample)
                result = subprocess.run([binary, "--check-driver", driver],
                                        capture_output=True, text=True)
                self.assertEqual(driver.read_bytes(), sample)
                return result

            for flags in (0x8020, 0x28000, 0x38000):
                struct.pack_into("<I", image, 0x90, flags)
                result = check(image)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("driver not loaded", result.stdout)

            for offset, fmt, value, message in (
                (0x80, "2s", b"NE", "not an LE image"),
                (0x80, "2s", b"PE", "not an LE image"),
                (0x80, "2s", b"LX", "not an LE image"),
                (0x8a, "<H", 1, "not a Windows VxD image"),
                (0x90, "<I", 0, "not a VxD module type"),
                (0x3c, "<I", 1, "LE header offset outside image"),
                (0xc4, "<I", 20, "invalid LE object table"),
            ):
                with self.subTest(message=message, value=value):
                    sample = image[:]
                    struct.pack_into(fmt, sample, offset, value)
                    result = check(sample)
                    self.assertEqual(result.returncode, 1)
                    self.assertIn(message, result.stderr)

            result = check(image[:0x110])
            self.assertEqual(result.returncode, 1)
            self.assertIn("truncated LE header", result.stderr)
            driver.unlink()
            result = subprocess.run([binary, "--check-driver", driver],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn("cannot open driver image", result.stderr)


if __name__ == "__main__":
    unittest.main()
