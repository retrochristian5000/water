/*
 * DOS guest interface numbers and byte layouts.
 *
 * SPDX-License-Identifier: LGPL-2.1-or-later
 *
 * Standalone C header: no Windows, Wine, compiler-runtime or host pointer
 * dependency. These are interface descriptions, not availability claims.
 * Register arguments are numeric values; multi-byte guest memory fields
 * are little-endian, regardless of the build host's endianness.
 */
#ifndef __WATER_DOSAPI_H
#define __WATER_DOSAPI_H

/* DOS kernel services (INT 21h). */
#define WATER_DOS_INT_KERNEL             0x21
#define WATER_DOS_GET_VERSION            0x3000 /* AL=major, AH=minor, BH=OEM */
#define WATER_DOS_GET_TRUE_VERSION       0x3306 /* BL=major, BH=minor, DOS 5+ */
#define WATER_DOS_GET_VECTOR_AH          0x35   /* AL=vector, ES:BX=handler */
#define WATER_DOS_GET_VECTOR_AX(vector)  (0x3500u | ((vector) & 0xffu))

/* Multiplex services (INT 2Fh). Query before assuming a provider exists.
 * XMS returns a far entry address, not another interrupt number. */
#define WATER_DOS_INT_MULTIPLEX          0x2f
#define WATER_DOS_XMS_MUX_AH             0x43
#define WATER_DOS_XMS_INSTALLED_AL       0x80
#define WATER_DOS_XMS_INSTALL_CHECK      0x4300
#define WATER_DOS_XMS_ENTRY              0x4310
#define WATER_DOS_XMS_VERSION_AH         0x00
#define WATER_DOS_XMS_QUERY_A20_AH       0x07
#define WATER_DOS_XMS_FREE_MEMORY_AH     0x08
#define WATER_DOS_XMS_FREE_MEMORY32_AH   0x88 /* XMS 3.0, 386+ */
#define WATER_DOS_DPMI_MUX_AH            0x16
#define WATER_DOS_DPMI_MODE_CHECK        0x1686
#define WATER_DOS_DPMI_INSTALL_CHECK     0x1687 /* AX=0 if installed */
#define WATER_DOS_DPMI_CLIENT32          0x0001 /* BX bit 0 */
#define WATER_DOS_DPMI_VERSION_090       0x005a /* DH major, DL binary minor */

/* LIM EMS: verify the interrupt vector and EMMXXXX0 device name first.
 * AH is the result status; zero denotes success. */
#define WATER_DOS_INT_EMS                0x67
#define WATER_DOS_EMS_NAME_OFFSET        0x0a
#define WATER_DOS_EMS_NAME               "EMMXXXX0"
#define WATER_DOS_EMS_STATUS             0x4000
#define WATER_DOS_EMS_PAGE_FRAME         0x4100
#define WATER_DOS_EMS_PAGE_COUNTS        0x4200
#define WATER_DOS_EMS_VERSION            0x4600
#define WATER_DOS_EMS_PAGE_BYTES         0x4000u

/* VCPI 1.0, June 1989 (386+). INT 67h/AH=DEh is the V86 interface;
 * protected-mode clients instead use a separate 32-bit FAR entry point.
 * Only the presence query is appropriate for a passive diagnostic after
 * identifying the EMS handler. No allocation or mode switch is implied.
 * A zero AH means success; BH and BL report binary version bytes on DE00h.
 * An absent page frame does not imply an absent VCPI server. */
#define WATER_DOS_VCPI_FUNCTION_AH       0xde
#define WATER_DOS_VCPI_INSTALL_CHECK     0xde00
#define WATER_DOS_VCPI_PM_INTERFACE      0xde01
#define WATER_DOS_VCPI_MAX_PHYS_PAGE     0xde02
#define WATER_DOS_VCPI_FREE_PAGES        0xde03
#define WATER_DOS_VCPI_ALLOC_PAGE        0xde04
#define WATER_DOS_VCPI_FREE_PAGE         0xde05
#define WATER_DOS_VCPI_V86_PAGE_PHYS     0xde06
#define WATER_DOS_VCPI_READ_CR0          0xde07
#define WATER_DOS_VCPI_READ_DEBUG_REGS   0xde08
#define WATER_DOS_VCPI_LOAD_DEBUG_REGS   0xde09
#define WATER_DOS_VCPI_GET_PIC_VECTORS   0xde0a
#define WATER_DOS_VCPI_SET_PIC_VECTORS   0xde0b
/* Same AX, distinct direction depending on calling interface. */
#define WATER_DOS_VCPI_SWITCH_TO_PM      0xde0c
#define WATER_DOS_VCPI_SWITCH_TO_V86     0xde0c

#define WATER_DOS_VCPI_STATUS(ax)        (((ax) >> 8) & 0xffu)
#define WATER_DOS_VCPI_MAJOR(bx)         (((bx) >> 8) & 0xffu)
#define WATER_DOS_VCPI_MINOR(bx)         ((bx) & 0xffu)
#define WATER_DOS_VCPI_VERSION_100       0x0100u
#define WATER_DOS_VCPI_SUCCESS           0x00
/* Recommended specification error values; not all providers use them. */
#define WATER_DOS_VCPI_BAD_FUNCTION      0x84
#define WATER_DOS_VCPI_NO_FREE_PAGE      0x88
#define WATER_DOS_VCPI_INVALID_FREE      0x8a
#define WATER_DOS_VCPI_INVALID_PAGE      0x8b
#define WATER_DOS_VCPI_BAD_SUBFUNCTION   0x8f
#define WATER_DOS_VCPI_PAGE_BYTES        4096u
#define WATER_DOS_VCPI_PAGE_MASK         0xfffff000UL
#define WATER_DOS_VCPI_PT_ENTRIES        1024u
#define WATER_DOS_VCPI_GDT_ENTRIES       3u
#define WATER_DOS_VCPI_DEBUG_REG_COUNT   8u
#define WATER_DOS_VCPI_DEBUG_REG_BYTES   32u

/* DE0Ch data block for V86 -> protected mode. The two table addresses
 * refer to six-byte pseudo-descriptors, not C pointers. The entry address
 * is a 16:32 far address (offset first). Keep these wire layouts independent
 * of host alignment, integer width and native endianness. */
#define WATER_DOS_VCPI_PM_SWITCH_SIZE    22u
#define WATER_DOS_VCPI_TABLE_REG_SIZE    6u
struct water_dos_vcpi_pm_switch_wire
{
    unsigned char cr3[4], gdtr_address[4], idtr_address[4];
    unsigned char ldtr[2], tr[2], eip[4], cs[2];
};

struct water_dos_vcpi_table_reg_wire
{
    unsigned char limit[2], base[4];
};

/* DE0Ch return-to-V86 stack includes the old 32-bit FAR-call return
 * address. Segment slots are dwords, not packed 16-bit segment values;
 * the reserved flags slot is filled by a real server. */
#define WATER_DOS_VCPI_V86_FRAME_SIZE    44u
struct water_dos_vcpi_v86_frame_wire
{
    unsigned char far_return[8], eip[4], cs[4], reserved_flags[4];
    unsigned char esp[4], ss[4], es[4], ds[4], fs[4], gs[4];
};

/* BIOS services are separate from the DOS kernel and memory managers. */
#define WATER_DOS_INT_BIOS_SYSTEM        0x15
#define WATER_DOS_BIOS_A20_STATE         0x2402
#define WATER_DOS_BIOS_A20_SUPPORT       0x2403
#define WATER_DOS_BIOS_E820              0xe820
#define WATER_DOS_E820_SMAP              0x534d4150UL
#define WATER_DOS_E820_BASE_OFFSET       0
#define WATER_DOS_E820_LENGTH_OFFSET     8
#define WATER_DOS_E820_TYPE_OFFSET       16
#define WATER_DOS_E820_ATTR_OFFSET       20
#define WATER_DOS_E820_LEGACY_SIZE       20
#define WATER_DOS_E820_EXTENDED_SIZE     24
#define WATER_DOS_E820_USABLE            1
#define WATER_DOS_E820_ENABLED           1
#define WATER_DOS_INT_BIOS_PCI           0x1a
#define WATER_DOS_PCI_INSTALL_CHECK      0xb101

/* DOS 2+ device driver's on-disk/in-memory header. Segment:offset pointers
 * are four bytes (offset first), not a C pointer or a host address.
 * The name field is for character devices; block devices use its first byte
 * for the unit count. Strategy and interrupt are near entry offsets. */
#define WATER_DOS_DEVICE_HEADER_SIZE     18
#define WATER_DOS_DEVICE_NEXT_OFFSET     0
#define WATER_DOS_DEVICE_ATTR_OFFSET     4
#define WATER_DOS_DEVICE_STRATEGY_OFFSET 6
#define WATER_DOS_DEVICE_INTERRUPT_OFFSET 8
#define WATER_DOS_DEVICE_NAME_OFFSET     10
#define WATER_DOS_DEVICE_NAME_SIZE       8
#define WATER_DOS_DEVICE_CHARACTER       0x8000u
#define WATER_DOS_DEVICE_CHAIN_END       0xffffffffUL

/* Common request prefix, not the size of command-specific payloads.
 * DOS passes ES:BX to the strategy routine. The interrupt entry consumes
 * the same packet. Check the accessible buffer and declared length
 * before reading any command-specific fields. */
#define WATER_DOS_REQUEST_HEADER_SIZE    13
#define WATER_DOS_REQUEST_LENGTH_OFFSET  0
#define WATER_DOS_REQUEST_UNIT_OFFSET    1
#define WATER_DOS_REQUEST_COMMAND_OFFSET 2
#define WATER_DOS_REQUEST_STATUS_OFFSET  3
#define WATER_DOS_REQUEST_STATUS_HI      4
#define WATER_DOS_REQUEST_DONE           0x0100u
#define WATER_DOS_REQUEST_BUSY           0x0200u
#define WATER_DOS_REQUEST_ERROR          0x8000u
#define WATER_DOS_REQUEST_ERROR_CODE     0x00ffu

/* Wire layout using byte arrays avoids packing and unaligned loads.
 * Decode little-endian words explicitly on non-x86 hosts. */
struct water_dos_device_wire
{
    unsigned char next[4], attributes[2], strategy[2], interrupt_entry[2];
    unsigned char name_or_units[WATER_DOS_DEVICE_NAME_SIZE];
};

struct water_dos_request_wire
{
    unsigned char length, unit, command, status[2], reserved[8];
};

#endif /* __WATER_DOSAPI_H */
