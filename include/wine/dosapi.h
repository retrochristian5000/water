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
