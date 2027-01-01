# Water EMM386.EXE

This directory owns the DOS 386 expanded/upper-memory manager personality.

Recovered ownership so far:

- XMS function 10h: Request Upper Memory Block.
- XMS function 11h: Release Upper Memory Block.

Microsoft's documented MS-DOS memory architecture places these UMB-provider
requests in EMM386 when it is loaded. HIMEM.SYS owns the other XMS/HMA/A20
services; MS-DOS/NTDOS owns the later INT 21h memory-allocation policy after
DOS links the UMBs.

Still missing here:

- a real EMM386.EXE loadable DOS driver artifact;
- INT 67h EMS 4.0 services;
- EMS handles and 16-KiB logical pages;
- the 64-KiB EMS page frame and page mappings;
- RAM/NOEMS and I=/X=/FRAME= configuration;
- VCPI runtime detection/services (the public ABI is now declared, but no server is installed);
- NOVCPI behavior;
- XMS function 12h UMB reallocation.

KRNL386 currently compiles the UMB provider through a temporary compatibility
bridge. Do not move the implementation back into KRNL386 or HIMEM/XMS code.

## VCPI ABI (separate from DPMI and XMS)

The shared, standalone [DOS API header](../../include/wine/dosapi.h) defines
the thirteen VCPI 1.0 function selectors, result/version fields, 4-KiB page
unit, recommended error codes, 16:32 entry address and byte-accurate
protected-mode/V86 parameter layouts. VCPI uses INT 67h in V86 mode and a
different FAR-call entry in protected mode. DPMI's INT 2Fh discovery and
INT 31h services are not substitutes.

For a read-only WHPPROBE diagnostic, identify a valid EMS handler and a
386-or-newer CPU first, then query AX=DE00h. AH is the status; BX contains
the version on success. A successful query is not proof the server is
currently active in V86 mode or has usable memory. Do not allocate an EMS
page merely to make discovery pass, and do not require an EMS page frame
for VCPI detection. If no safe handler can be established, report unknown
rather than inventing an installation result.

MS-DOS 5.0-era EMM386 requires EMS emulation or an explicit VCPI memory
pool with NOEMS. MS-DOS 6.x EMM386 (4.45 through 4.49, including 6.22)
normally offers VCPI even with NOEMS and without an explicit memory pool;
NOVCPI is the separate disable option. This is a historical configuration
contract, not a switch implemented in Water yet.

Water's current UMB provider does not install an INT 67h endpoint in
KRNL386 or NTVDM. No VCPI service, page allocator, CPU mode transition,
debug-register or IRQ mapping operation has been implemented by declaring
these ABI definitions.

References:
- [Phar Lap/Quarterdeck VCPI 1.0 specification, June 12, 1989](https://www.edm2.com/index.php/VCPI_Standard)
- [Microsoft KB Q96625: EMM386 and VCPI](https://jeffpar.github.io/kbarchive/kb/096/Q96625/)
- [Microsoft KB Q77855: Lotus 1-2-3 and EMM386](https://jeffpar.github.io/kbarchive/kb/077/Q77855/)
- [INT 67h DE0Ch parameter layout cross-check](https://delorie.com/djgpp/doc/rbinter/id/24/75.html)

Test the header via `python3 scripts/tests/test_dos_api_header.py`.
