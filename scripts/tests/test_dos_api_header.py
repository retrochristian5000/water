#!/usr/bin/env python3
"""Check standalone DOS ABI definitions without Wine or a DOS runtime."""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SOURCE = r"""
#include <stddef.h>
#include "wine/dosapi.h"
#include "wine/dosapi.h"

#define CHECK(name, expression) typedef char check_##name[(expression) ? 1 : -1]

CHECK(device_header, sizeof(struct water_dos_device_wire) == 18);
CHECK(device_next, offsetof(struct water_dos_device_wire, next) == 0);
CHECK(device_attr, offsetof(struct water_dos_device_wire, attributes) == 4);
CHECK(device_strategy, offsetof(struct water_dos_device_wire, strategy) == 6);
CHECK(device_interrupt, offsetof(struct water_dos_device_wire, interrupt_entry) == 8);
CHECK(device_name, offsetof(struct water_dos_device_wire, name_or_units) == 10);
CHECK(request_size, sizeof(struct water_dos_request_wire) == 13);
CHECK(request_length, offsetof(struct water_dos_request_wire, length) == 0);
CHECK(request_unit, offsetof(struct water_dos_request_wire, unit) == 1);
CHECK(request_command, offsetof(struct water_dos_request_wire, command) == 2);
CHECK(request_status, offsetof(struct water_dos_request_wire, status) == 3);
CHECK(request_reserved, offsetof(struct water_dos_request_wire, reserved) == 5);
CHECK(exported_sizes, WATER_DOS_DEVICE_HEADER_SIZE == sizeof(struct water_dos_device_wire)
      && WATER_DOS_REQUEST_HEADER_SIZE == sizeof(struct water_dos_request_wire));
CHECK(exported_offsets, WATER_DOS_DEVICE_NEXT_OFFSET == offsetof(struct water_dos_device_wire, next)
      && WATER_DOS_DEVICE_ATTR_OFFSET == offsetof(struct water_dos_device_wire, attributes)
      && WATER_DOS_DEVICE_STRATEGY_OFFSET == offsetof(struct water_dos_device_wire, strategy)
      && WATER_DOS_DEVICE_INTERRUPT_OFFSET == offsetof(struct water_dos_device_wire, interrupt_entry)
      && WATER_DOS_DEVICE_NAME_OFFSET == offsetof(struct water_dos_device_wire, name_or_units)
      && WATER_DOS_REQUEST_LENGTH_OFFSET == offsetof(struct water_dos_request_wire, length)
      && WATER_DOS_REQUEST_UNIT_OFFSET == offsetof(struct water_dos_request_wire, unit)
      && WATER_DOS_REQUEST_COMMAND_OFFSET == offsetof(struct water_dos_request_wire, command)
      && WATER_DOS_REQUEST_STATUS_OFFSET == offsetof(struct water_dos_request_wire, status));
CHECK(status_bits, (WATER_DOS_REQUEST_DONE | WATER_DOS_REQUEST_BUSY |
      WATER_DOS_REQUEST_ERROR | 5) == 0x8305u);
CHECK(vector, WATER_DOS_GET_VECTOR_AX(WATER_DOS_INT_EMS) == 0x3567);
CHECK(dos_versions, WATER_DOS_GET_VERSION == 0x3000 && WATER_DOS_GET_TRUE_VERSION == 0x3306);
CHECK(xms, WATER_DOS_XMS_INSTALL_CHECK == 0x4300 && WATER_DOS_XMS_ENTRY == 0x4310
      && WATER_DOS_XMS_FREE_MEMORY32_AH == 0x88);
CHECK(dpmi, WATER_DOS_DPMI_INSTALL_CHECK == 0x1687 && WATER_DOS_DPMI_VERSION_090 == 90);
CHECK(ems, WATER_DOS_EMS_VERSION == 0x4600 && WATER_DOS_EMS_PAGE_BYTES == 16384);
CHECK(e820, WATER_DOS_E820_SMAP == 0x534d4150UL && WATER_DOS_E820_LEGACY_SIZE == 20
      && WATER_DOS_E820_EXTENDED_SIZE == 24 && WATER_DOS_E820_ATTR_OFFSET == 20);
CHECK(pci, WATER_DOS_PCI_INSTALL_CHECK == 0xb101);

/* VCPI 1.0 published selectors, register encoding and wire offsets. */
CHECK(vcpi_selectors,
      WATER_DOS_INT_EMS == 0x67 && WATER_DOS_VCPI_FUNCTION_AH == 0xde &&
      WATER_DOS_VCPI_INSTALL_CHECK == 0xde00 && WATER_DOS_VCPI_PM_INTERFACE == 0xde01 &&
      WATER_DOS_VCPI_MAX_PHYS_PAGE == 0xde02 && WATER_DOS_VCPI_FREE_PAGES == 0xde03 &&
      WATER_DOS_VCPI_ALLOC_PAGE == 0xde04 && WATER_DOS_VCPI_FREE_PAGE == 0xde05 &&
      WATER_DOS_VCPI_V86_PAGE_PHYS == 0xde06 && WATER_DOS_VCPI_READ_CR0 == 0xde07 &&
      WATER_DOS_VCPI_READ_DEBUG_REGS == 0xde08 && WATER_DOS_VCPI_LOAD_DEBUG_REGS == 0xde09 &&
      WATER_DOS_VCPI_GET_PIC_VECTORS == 0xde0a && WATER_DOS_VCPI_SET_PIC_VECTORS == 0xde0b &&
      WATER_DOS_VCPI_SWITCH_TO_PM == 0xde0c && WATER_DOS_VCPI_SWITCH_TO_V86 == 0xde0c);
CHECK(vcpi_version, WATER_DOS_VCPI_MAJOR(0x0100u) == 1 &&
      WATER_DOS_VCPI_MINOR(0x0100u) == 0 &&
      WATER_DOS_VCPI_MAJOR(0x020au) == 2 && WATER_DOS_VCPI_MINOR(0x020au) == 10);
CHECK(vcpi_status, WATER_DOS_VCPI_STATUS(0x00ffu) == WATER_DOS_VCPI_SUCCESS &&
      WATER_DOS_VCPI_STATUS(0x8400u) == WATER_DOS_VCPI_BAD_FUNCTION &&
      WATER_DOS_VCPI_STATUS(0xde00u) != WATER_DOS_VCPI_SUCCESS);
CHECK(vcpi_errors, WATER_DOS_VCPI_NO_FREE_PAGE == 0x88 &&
      WATER_DOS_VCPI_INVALID_FREE == 0x8a && WATER_DOS_VCPI_INVALID_PAGE == 0x8b &&
      WATER_DOS_VCPI_BAD_SUBFUNCTION == 0x8f);
CHECK(vcpi_page, WATER_DOS_VCPI_PAGE_BYTES == 4096 &&
      WATER_DOS_EMS_PAGE_BYTES == 16384 &&
      (0xabcdef12UL & WATER_DOS_VCPI_PAGE_MASK) == 0xabcde000UL &&
      WATER_DOS_VCPI_PT_ENTRIES == 1024 && WATER_DOS_VCPI_GDT_ENTRIES == 3 &&
      WATER_DOS_VCPI_DEBUG_REG_COUNT == 8 && WATER_DOS_VCPI_DEBUG_REG_BYTES == 32);
CHECK(vcpi_pm_size, sizeof(struct water_dos_vcpi_pm_switch_wire) == 22 &&
      WATER_DOS_VCPI_PM_SWITCH_SIZE == 22);
CHECK(vcpi_pm_offsets, offsetof(struct water_dos_vcpi_pm_switch_wire, cr3) == 0 &&
      offsetof(struct water_dos_vcpi_pm_switch_wire, gdtr_address) == 4 &&
      offsetof(struct water_dos_vcpi_pm_switch_wire, idtr_address) == 8 &&
      offsetof(struct water_dos_vcpi_pm_switch_wire, ldtr) == 12 &&
      offsetof(struct water_dos_vcpi_pm_switch_wire, tr) == 14 &&
      offsetof(struct water_dos_vcpi_pm_switch_wire, eip) == 16 &&
      offsetof(struct water_dos_vcpi_pm_switch_wire, cs) == 20);
CHECK(vcpi_table, sizeof(struct water_dos_vcpi_table_reg_wire) == 6 &&
      WATER_DOS_VCPI_TABLE_REG_SIZE == 6 &&
      offsetof(struct water_dos_vcpi_table_reg_wire, base) == 2);
CHECK(vcpi_v86_size, sizeof(struct water_dos_vcpi_v86_frame_wire) == 44 &&
      WATER_DOS_VCPI_V86_FRAME_SIZE == 44);
CHECK(vcpi_v86_offsets, offsetof(struct water_dos_vcpi_v86_frame_wire, far_return) == 0 &&
      offsetof(struct water_dos_vcpi_v86_frame_wire, eip) == 8 &&
      offsetof(struct water_dos_vcpi_v86_frame_wire, cs) == 12 &&
      offsetof(struct water_dos_vcpi_v86_frame_wire, reserved_flags) == 16 &&
      offsetof(struct water_dos_vcpi_v86_frame_wire, esp) == 20 &&
      offsetof(struct water_dos_vcpi_v86_frame_wire, ss) == 24 &&
      offsetof(struct water_dos_vcpi_v86_frame_wire, es) == 28 &&
      offsetof(struct water_dos_vcpi_v86_frame_wire, ds) == 32 &&
      offsetof(struct water_dos_vcpi_v86_frame_wire, fs) == 36 &&
      offsetof(struct water_dos_vcpi_v86_frame_wire, gs) == 40);

"""


class DosApiTests(unittest.TestCase):
    def compile_header(self, compiler, flags):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(compiler + flags + ["-I", str(ROOT / "include"),
                           "-o", str(Path(tmp) / "probe.o"), "-c", "-"],
                           input=SOURCE, text=True, check=True)

    def test_standalone_c89(self):
        self.compile_header(shlex.split(os.environ.get("CC", "cc")),
                            ["-x", "c", "-std=c89", "-pedantic-errors", "-Wall", "-Werror"])

    def test_standalone_cpp98(self):
        self.compile_header(shlex.split(os.environ.get("CXX", "c++")),
                            ["-x", "c++", "-std=c++98", "-pedantic-errors", "-Wall", "-Werror"])

    def test_mscdex_unmapped_request(self):
        # Exercise the actual null-mapping branch in isolation, with the
        # interrupt register macros replaced by a simple guest context.
        source = (ROOT / "dlls/krnl386.exe16/int2f.c").read_text()
        start = source.index("if (!driver_request) {",
                             source.index("case 0x10: /* direct driver access */"))
        end = source.index("}", start) + 1
        branch = source[start:end]
        harness = r"""
#include <assert.h>
#include <stddef.h>
#include "wine/dosapi.h"
typedef unsigned short WORD;
struct ctx { unsigned ax, flags, SegEs, bx; };
#define BX_reg(c) ((c)->bx)
#define WARN(...) ((void)0)
#define ERR(...) ((void)0)
#define SET_CFLAG(c) ((c)->flags |= 1u)
#define SET_AX(c,n) ((c)->ax = (n))
static void check(struct ctx *context, unsigned char *driver_request)
{
    __BRANCH__
    driver_request[WATER_DOS_REQUEST_UNIT_OFFSET] = 2;
}
int main(void)
{
    struct ctx regs = {0x1510, 0x200, 0, 0};
    unsigned char packet[WATER_DOS_REQUEST_HEADER_SIZE] = {0};
    check(&regs, NULL);
    assert(regs.ax == 0x000d && regs.flags == 0x201);
    regs.ax = 0x1510;
    regs.flags = 0x200;
    check(&regs, packet);
    assert(regs.ax == 0x1510 && regs.flags == 0x200 && packet[1] == 2);
    return 0;
}
""".replace("__BRANCH__", branch)
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "probe"
            subprocess.run(shlex.split(os.environ.get("CC", "cc")) +
                           ["-x", "c", "-std=c99", "-Wall", "-Werror",
                            "-I", str(ROOT / "include"), "-o", str(exe), "-"],
                           input=harness, text=True, check=True)
            subprocess.run([str(exe)], check=True)

    def test_install_manifest(self):
        self.assertIn("wine/dosapi.h", (ROOT / "include/Makefile.in").read_text())


if __name__ == "__main__":
    unittest.main()
