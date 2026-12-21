#!/usr/bin/env python3
"""Exercise the launcher and kernel network policy without starting a guest."""
from pathlib import Path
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
                "static void usage(", "int main(")))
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


if __name__ == "__main__":
    unittest.main()
