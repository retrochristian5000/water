#!/usr/bin/env python3
"""Exercise the NTVDM string-port decoder with synthetic guest memory."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class StringIOTests(unittest.TestCase):
    def test_flat_segment_obeys_string_io_address_size(self):
        source = (ROOT / "programs/ntvdm/instr.c").read_text()
        ptr_start = source.index("static inline void *make_ptr(")
        ptr_end = source.index("\n}", ptr_start) + 2
        case_start = source.index("        case 0x6c: /* insb")
        case_end = source.index("        case 0x8a:", case_start)
        prelude = r"""
#include <assert.h>
#include <stdint.h>

typedef uint8_t BYTE;
typedef uint16_t WORD;
typedef uint32_t DWORD;
typedef struct { DWORD Ecx, Edx, Esi, Edi, EFlags, Eip; WORD SegDs, SegEs; } I386_CONTEXT;
#define LOWORD(v) ((WORD)(v))
#define SET_LOWORD(v, x) ((v) = ((v) & 0xffff0000) | LOWORD(x))
#define ADD_LOWORD(v, x) SET_LOWORD(v, (v) + (x))
#define MAKESEGPTR(seg, off) (seg)
#define ExceptionContinueExecution 0
#define ldt_is_system(seg) ((seg) == 0x23)
#define MapSL(seg) ((void *)(uintptr_t)0)
static BYTE guest[0x10020];
static unsigned last_byte, calls;
static void *guest_ptr(uintptr_t addr)
{
    assert(addr < sizeof(guest));
    return &guest[addr];
}
#define make_ptr(context, seg, off, long_addr) \
    guest_ptr((uintptr_t)guest_address(context, seg, off, long_addr))

static DWORD INSTR_inport(WORD port, int size, I386_CONTEXT *context)
{
    assert(port == 0x3d9 && size == 1);
    (void)context;
    return 0x50 + ++calls;
}
static void INSTR_outport(WORD port, int size, DWORD value, I386_CONTEXT *context)
{
    assert(port == 0x3d9 && size == 1);
    (void)context;
    last_byte = value;
    ++calls;
}

"""
        main = r"""
int main(void)
{
    for (int addr32 = 0; addr32 <= 1; ++addr32)
    {
        I386_CONTEXT c = {.Ecx = 0x10002, .Edx = 0x3d9, .Esi = 0x10003,
                          .Edi = 0x10003, .SegDs = 0x23, .SegEs = 0x23};
        guest[3] = 0x12;
        guest[0x10003] = 0x34;
        calls = 0;
        assert(!run(&c, 0x6e, addr32, 0));
        assert(calls == 1 && last_byte == (addr32 ? 0x34 : 0x12));
        assert(c.Esi == 0x10004 && c.Ecx == 0x10002);
        assert(c.Eip == 2);

        calls = 0;
        assert(!run(&c, 0x6c, addr32, 0));
        assert(calls == 1 && guest[addr32 ? 0x10003 : 3] == 0x51);
        assert(guest[addr32 ? 3 : 0x10003] == (addr32 ? 0x12 : 0x34));
        assert(c.Edi == 0x10004);
    }

    I386_CONTEXT c = {.Ecx = 0x20002, .Edx = 0x3d9, .Edi = 0x10005,
                      .EFlags = 0x400, .SegDs = 0x23, .SegEs = 0x23};
    calls = 0;
    assert(!run(&c, 0x6c, 0, 1));
    assert(calls == 2 && guest[5] == 0x51 && guest[4] == 0x52);
    assert(c.Ecx == 0x20000 && c.Edi == 0x10003 && c.Eip == 3);
    assert(!run(&c, 0x6c, 0, 1));
    assert(calls == 2 && c.Edi == 0x10003 && c.Eip == 6);
    return 0;
}
"""
        code = (prelude + source[ptr_start:ptr_end].replace("make_ptr(", "guest_address(")
                .replace("(void *)off", "(void *)(uintptr_t)off") + r"""
static DWORD run(I386_CONTEXT *context, BYTE opcode, int long_addr, int repX)
{
    BYTE *instr = &opcode;
    int long_op = 0, segprefix = -1, prefixlen = 1 + repX;
    switch (opcode)
    {
""" + source[case_start:case_end] + """
    }
    return 1;
}
""" + main)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "string_io.c"
            binary = path.with_suffix("")
            path.write_text(code)
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                            "-Wno-unused-parameter",
                            str(path), "-o", str(binary)], check=True)
            subprocess.run([str(binary)], cwd=tmp, check=True)


if __name__ == "__main__":
    unittest.main()
