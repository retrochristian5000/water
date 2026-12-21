#!/usr/bin/env python3
"""Exercise the shared Win16 BIOS video query without a guest."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
KERNEL = ROOT / "dlls/krnl386.exe16"


class VideoBiosStateTests(unittest.TestCase):
    def test_query_reports_guest_bda_without_touching_other_registers(self):
        bios = (ROOT / "programs/ntio.sys/bios.c").read_text()
        start = bios.index("void WINAPI DOSVM_Int10Handler(")
        code = bios[start:bios.index("\n}", start) + 2]
        macros = (KERNEL / "dosexe.h").read_text().splitlines()
        macros = [line for line in macros if line.startswith(
            ("#define AH_reg(", "#define SET_AH(", "#define SET_AL(", "#define SET_BH("))]
        self.assertEqual(len(macros), 4)
        self.assertIn("/* 10 */ DOSVM_Int10Handler, DOSVM_Int11Handler",
                      (KERNEL / "interrupts.c").read_text())
        self.assertRegex((KERNEL / "dosmem.c").read_text(),
                         r"VideoPageStartAddr\s*=\s*0;")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            probe = tmp / "int10.c"
            probe.write_text("""
#include <assert.h>
#include <stdint.h>
#define WINAPI
#define WARN(...) ((void)0)
typedef uint8_t BYTE;
typedef struct { uint32_t Eax, Ebx, EFlags; } I386_CONTEXT;
typedef struct { BYTE VideoMode; uint16_t VideoColumns; BYTE VideoCurPage; } BIOSDATA;
static BIOSDATA state;
static BIOSDATA *DOSVM_BiosData(void) { return &state; }
""" + "\n".join(macros) + "\n" + code + """
int main(void)
{
    I386_CONTEXT ctx = {0x12340f55u, 0x5678abceu, 0x0201};
    state = (BIOSDATA){3, 80, 0};
    DOSVM_Int10Handler(&ctx);
    assert(ctx.Eax == 0x12345003u && ctx.Ebx == 0x567800ceu && ctx.EFlags == 0x0201);

    /* Mode values represent BDA snapshots, not implemented mode changes. */
    ctx.Eax = 0x12340f55u;
    state = (BIOSDATA){4, 40, 2};
    DOSVM_Int10Handler(&ctx);
    assert(ctx.Eax == 0x12342804u && ctx.Ebx == 0x567802ceu);
    ctx.Eax = 0x12340006u;
    DOSVM_Int10Handler(&ctx);
    assert(state.VideoMode == 4 && ctx.Eax == 0x12340006u && ctx.EFlags == 0x0201);
    return 0;
}
""")
            binary = tmp / "int10"
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                            str(probe), "-o", str(binary)], check=True)
            subprocess.run([binary], cwd=tmp, check=True)


if __name__ == "__main__":
    unittest.main()
