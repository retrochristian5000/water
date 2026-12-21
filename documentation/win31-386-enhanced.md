# Windows 3.1 386 Enhanced Control Panel — CPWIN386.CPL

Status: HISTORICAL FILE OWNERSHIP AND CONFIGURATION VERIFIED FROM
CONTEMPORARY MICROSOFT KB/RESOURCE KIT; WATER CODE INSPECTED;
NO ORIGINAL CPWIN386.CPL BINARY OR INSTALL MEDIA EXTRACTED;
NO WIN16 APPLET, SWAP MANAGER, OR 32-BIT DISK/FILE I/O IMPLEMENTED.
Reviewed: 2026-10-23.

This is the Windows 3.x companion to
`windows-application-compatibility.md` and `winini-parsing.md`.
Do not conflate the Win3.1 OS control-panel extension with an independent
third-party application, NT System Properties, modern `uxtheme`, or
Windows 95/98's later storage stacks. No-reset: retain existing Win386,
INT13, IOS, IFSMGR, 16-bit ABI, and profile-parser boundaries.

## DOS-Windows 3.1 startup stages and release boundaries (November 1, 2026)

This section preserves the distinction between **startup/guest boot** and
**the Windows shell starting a user application**. The existing CPWIN386
investigation concerns a running 386-enhanced session; it does not mean
that a real Windows 3.1 boot sequence is implemented.

### OS and switch matrix

| Target OS | DOS `WIN.COM` operating modes | Kernel / system-loader path | Additional constraints |
| --- | --- | --- | --- |
| Windows 3.0 | real (`/R`), standard (`/S` or `/2`), enhanced (`/3`) | real/standard/enhanced paths vary; do not infer one common loader | `/R` exists **only in the older real-mode product line** |
| Windows 3.1/3.11 | standard (`/S` or `/2`), 386 enhanced (`/3`), auto | standard: WSWAP / DOSX / `KRNL286.EXE`; enhanced: `WIN386.EXE` / VMM / `KRNL386.EXE` | no real mode; `WIN.COM` checks memory, CPU, running instance, required binaries |
| Windows for Workgroups 3.1 | standard and enhanced | DOSX/KRNL286 or WIN386/KRNL386 with `WFWNET.DRV` | network startup differs before shell, including redirector/NetDDE |
| Windows for Workgroups 3.11 | **enhanced only** | WIN386/KRNL386 and WfW network VxDs | `WIN /S` is not a valid fallback; `WIN /N` can suppress network startup |
| Windows 95 | 9x boot from `IO.SYS`, later `WIN.COM`, `VMM32.VXD` | 9x VMM and protected-mode Win9x stack | older `WIN.COM` interception order retained for compatibility, not a Win3.1 VMM or Program Manager boot |

Windows 3.1 WIN.COM selects enhanced mode with an 80386 and sufficient
XMS (Microsoft KB Q82731 cites at least 1024 KB available); otherwise
it attempts standard mode, but refuses altogether when available XMS
is insufficient (about 256 KB minimum). The historical `/B`
boot-log option and `/D:FSVX` enhanced-mode troubleshooting overrides
must not be interpreted as arbitrary NT command-line arguments. Neither
the requested mode nor an INI option proves that an emulator has
activated that mode.

**Standard mode ownership:** Microsoft KB Q82731 records `WSWAP.EXE`
as the standard-mode task-switching TSR. The WfW 3.1 standard-mode
sequence (Q92587) explicitly names `WIN.COM` -> DOS EXEC -> `DOSX` ->
`KRNL286.EXE` -> system drivers, GDI.EXE, USER.EXE -> shell. Do not
rename KRNL386 as a true KRNL286 implementation: Water currently maps
the KRNL286 compatibility filename to its KRNL386 backend.

**Enhanced mode ownership:** WfW 3.1 KB Q90496 describes `WIN.COM`
-> DOS EXEC -> `WIN386.EXE` -> VMM and SYSTEM.INI VxDs -> WfW
network VxDs (VNETSUP/VNETBIOS/VREDIR) -> `KRNL386.EXE` ->
SYSTEM.INI drivers, GDI.EXE and USER.EXE -> `WFWNET.DRV` network
services -> shell. This is **the WfW 3.1 variant**, not proof that
plain Windows 3.1 loads those WfW networking components.

**Network isolation in Water:** `win386.exe --system-vm --workgroups 3.11
--no-network command` carries the WfW 3.11 no-network request into
KRNL386. It skips `[boot] network.drv` without editing SYSTEM.INI; it does not
disable host networking or implement the original DOS WIN.COM. The normal
path still honors a configured network.drv, but does not initialize the
`[386Enh] network=` VxD chain. Microsoft's Q107131 distinguishes the
external `vnetbios.386` in its WfW 3.1 example from `*vnetbios` in its 3.11
example. Water's Win32 `vnetbios.vxd` is not a substitute for either VMM
provider.

**Inspect a guest configuration** without installing or running its drivers:

```sh
python3 scripts/inspect-win386-ini.py /path/to/SYSTEM.INI
```

The report retains repeated `[386Enh] device=` entries in file order and
shows `network=` lists separately from `[boot] network.drv`. It preserves
the distinction between starred built-ins and file references and flags
repeated scalar keys without selecting a winner. This is a diagnostic
inventory, not the original VMM parser or a driver load order. Windows ANSI
defaults to CP1252 for unmarked files; use `--encoding` for a different
guest code page.

**DOS NET.EXE is not the Windows VxD loader.** Workgroups' DOS
`NET START` can bind already loaded real-mode protocols and adapters,
and `[Network] AutoStart=` can request extra components, including a
real-mode redirector. `NET START NETBEUI` loads the real-mode protocol
instead of the protected-mode `VNB.386`, not instead of all Workgroups
VxDs. A real-mode redirector left active can prevent Workgroups 3.11
from providing server functionality. See Microsoft
[Q89482](https://ftp.zx.net.nz/pub/archive/ftp.microsoft.com/MISC/KB/en-us/89/482.HTM),
[Q96954](https://jeffpar.github.io/kbarchive/kb/096/Q96954/), and
[Q107583](https://jeffpar.github.io/kbarchive/kb/107/Q107583/).

The inspector reports `AutoStart` separately from `[386Enh] NetCard`,
`NetCard3`, `NetMisc`, and `Transport`. These are declarations, not proof
of a loaded DOS driver, an NDIS binding, or an active VxD. Consult the
[Workgroups 3.11 Resource Kit](https://ftpmirror.your.org/pub/misc/bitsavers/pdf/microsoft/resource_kits/0030-54303_Windows_for_Workgroups_3.11_Resource_Kit_1993.pdf#page=60)
for the separate NDIS 2.0 and NDIS 3.0 configuration paths.
Water's `programs/net` is the Win32 service controller; it does not
own the DOS bindings and must not substitute for the guest NET.EXE.
Before choosing a protected-mode driver, a future WIN386 implementation
needs to know which DOS drivers and protocols actually initialized.

**Check an external driver image with WIN386:** Use
`win386.exe --check-driver path-to-driver.386` to validate the MZ/LE
header and object-table extent without opening a Windows session.
This checks the file contents, not its extension. A successful check is
not a load: no pages are mapped, fixups applied, or VMM entry points
called. It neither registers a built-in alias nor handles a starred
SYSTEM.INI reference.

**NT 3.x WOW is a separate host.** NT's x86 WOW can host applications
that expect enhanced mode, but does not supply DOS Windows' VxD ABI
([Microsoft KB 165214](https://ftp.zx.net.nz/pub/archive/ftp.microsoft.com/MISC/KB/en-us/165/214.HTM)).
Water hides the DOS WIN386 VxD exports in its NT 3.1, 3.50, and 3.51
guest projections. In particular, NT 3.50 must not fall through to the
common backing KERNEL's VxD entries merely because there is no full
NT 3.50 export table. This does not add an NTVDM VDD implementation
or change DOS WIN386's handling of external driver files.

**Win9x startup and Win32 opens are different paths.** Windows 95
retained a static VxD startup path, including legacy SYSTEM.INI drivers,
and added dynamic VxD opens. A caller that specifies an extension supplies
a filename, not an extensionless module name
([Windows 95 startup](https://jeffpar.github.io/kbarchive/kb/174/Q174018/),
[Microsoft KB 141146](https://ftp.zx.net.nz/pub/mirror/ftp.microsoft.com/MISC/KB/en-us/141/146.HTM)).
Water's Win32 compatibility aliases accept extensionless names and
explicit .vxd names but do not rewrite an explicit .386 request to a
different module. This is not a Win9x static loader and does not claim
that Windows 95 rejected legacy .386 files at startup.

**Display drivers also have separate layers.** Inspect the Win16 GDI
driver in [boot] display.drv, the DOS-window grabber in [boot] 386grabber,
and the enhanced-mode virtual display device in [386Enh] display.
The inspector reports these independently; a starred display name is
not an external file, and a .DRV or grabber cannot stand in for the VDD.
The [Windows 3.1 Resource Kit](https://vtda.org/docs/computing/Microsoft/OS/030-31645_Microsoft_Windows_3.1_Resource_Kit_1992.pdf#page=165)
lists VDD8514.386 (IBM 8514/A), VDDTIGA.386 (TIGA), and VDDVGA30.386 (VGA
compatibility). [Microsoft KB 81609](https://jeffpar.github.io/kbarchive/kb/081/Q81609/)
identifies VDDVGA30.386 as the external legacy option, distinct from
the built-in *vddvga. [KB 84753](https://jeffpar.github.io/kbarchive/kb/084/Q84753/)
documents the Windows 3.0 CGA trio: CGA.DRV, CGA.GR3, and VDDCGA.386.
That trio can be installed on 3.1, but Microsoft did not ship the CGA
driver with 3.1. None of these paths uses DirectX.

**Shell handoff:** `SYSTEM.INI [boot] shell=` (usually
`PROGMAN.EXE`) determines the initial shell. Shell startup, not
the INI file parser or the DOS bootstrap, owns `WIN.INI [windows]
load=` and `run=` and (if Program Manager is the shell)
`PROGMAN.INI [Settings] Startup=`. An alternate shell can omit them
(Q85476), which is especially relevant to historical third-party
installers adding `WIN.INI run=` entries (for example, some
AOL-associated ISDN components). Do **not** launch those entries
directly from KRNL386, WIN386, the NT compatibility WIN.COM, or
Windows 95 IO.SYS.

**Win3.1 Startup-group dispatch is not simply group insertion order.**
Microsoft Q91204 documents a first pass over Windows applications
in icon row/column order; those with command-line switches run
after other Windows applications. DOS programs are processed
separately, with the first DOS item deferred to the end. The current
Water `MAIN_AutoStart` instead follows linked-list order. Accurate
restoration needs genuine program-type detection, icon geometry,
command-line handling and checks against historical binaries; do not
guess types solely from `.EXE` (an MZ can hold a DOS or NE program).

**Shift suppression differs by generation:** In Win3.1 holding Shift
during launch disables the Program Manager Startup group, independent
of `WIN.INI load/run`. In Windows 95 the documented Shift suppression
also bypasses WIN.INI load/run. A global check in a shared profile
parser would erase this important personality difference.

### Current WATER ownership / missing connections

| Existing file | Present capability | Not yet established |
| --- | --- | --- |
| `programs/win.com/main.c` | **NT-style PE compatibility launcher** accepts some old-looking switches before launching a command | DOS Win3.1 WIN.COM binary, CPU/XMS gates, WSWAP/DOSX selection and actual guest-mode startup |
| `programs/win386/win386.c` | Enhanced System-VM session/VM identity and 3.0, 3.1, WfW 3.1/3.11 labels | Real 386 VMM boot and SYSTEM.INI VxD/network initialization order |
| `dlls/krnl386.exe16/ne_module.c` | Win16 NE loading and KRNL286 filename compatibility | A separate true KRNL286 standard-mode kernel ABI and driver boot |
| `programs/progman/main.c` | Loads groups and processes WIN.INI load/run and the Startup group | Exact Win3.1 Startup-group ordering, proven shell-selection handoff and a Win3.0/no-Startup personality gate |
| `dlls/kernel32/profile.c` | Common profile parser | Shell execution (intentionally out of scope) |
| `programs/io.sys` | Windows 9x boot-policy work | Bootable Win95 IO.SYS, separate from all Win3.x DOS boot procedures |

**Implementation gate:** A Win3.1 startup controller must first
identify the selected guest release, then validate DOS CPU/XMS/BIOS
requirements, choose the correct standard/enhanced loader,
initialize the matched kernel and drivers, honor SYSTEM.INI shell,
and only then permit the shell to process its application startup
entries. Failure in an earlier stage must not be papered over by
launching `progman.exe` under the host's Win32 process model.
Windows 95 uses its own boot boundary even where it preserves
historical WIN.COM compatibility hooks.

### Historical evidence (period Microsoft KB / documentation)

- Q58317 (Windows 3.0 real/standard/enhanced modes):
  https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/58317
- Q82731 (Windows 3.1 WIN.COM checks, WSWAP, switches):
  https://jeffpar.github.io/kbarchive/kb/082/Q82731/
- Q92587 (WfW 3.1 standard-mode DOSX/KRNL286 path):
  https://jeffpar.github.io/kbarchive/kb/092/Q92587/
- Q90496 (WfW 3.1 enhanced-mode network startup):
  https://jeffpar.github.io/kbarchive/kb/090/Q90496/
- Q126746 and Q107131 (WfW 3.11 enhanced-only, WIN /N):
  https://jeffpar.github.io/kbarchive/kb/126/Q126746/
  https://jeffpar.github.io/kbarchive/kb/107/Q107131/
- Q83386 (SYSTEM.INI [boot] shell=):
  https://jeffpar.github.io/kbarchive/kb/083/Q83386/
- Q85476, Q81606 and Q91204 (shell-owned WIN.INI startup,
  independent Startup group, application ordering, Shift):
  https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/85476
  https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/81606
  https://www.betaarchive.com/wiki/index.php/Microsoft_KB_Archive/91204
- Windows 95 Q174018 and DOS compatibility design note:
  https://techshelps.github.io/MSDN/KB/Source/win95x/q174018.htm
  https://techshelps.github.io/MSDN/DNWIN95/HTML/S70B1.HTM

## Module identity and distribution evidence

| Historical name | Role | Distribution / ABI | Evidence |
| --- | --- | --- | --- |
| `CONTROL.EXE` | Windows 3.1 Win16 Control Panel host | OS application / NE, not Water's modern `control.exe` executable | 1992 Windows 3.1 Resource Kit; SDK Chapter 15 |
| `CPWIN386.CPL` | **386 Enhanced** Control Panel extension (virtual memory, disk access, DOS VM settings) | Win3.1 OS-supplied CPL / Win16 module, not `MAIN.CPL` | Microsoft Q86023 and Windows 3.1 Resource Kit |
| `MAIN.CPL` | Other standard Win3.1 applets | Separate Win16 OS CPL | Microsoft Q86023 |
| `CPWIN386.CP_` | Compressed setup artifact for `CPWIN386.CPL` | Win3.1 disk 1 (3.5-inch or 5.25-inch); WfW 3.11 disk 2 (both) | Microsoft Q86023 |
| `SYSTEM.INI` | OS/driver/386 enhanced-mode configuration | Installed guest configuration, possibly customized | Windows 3.1 Resource Kit Q83435/Q83436 |
| `386SPART.PAR` | Permanent swap-file artifact | Machine-specific virtual-memory data, not an installable applet | WfW 3.11 troubleshooting; binary not examined |

Q86023 lists a **104,816-byte expanded** Win3.1 `CPWIN386.CPL` and
a **48,841-byte compressed** `CPWIN386.CP_`. Those are archived
distribution-inventory figures, NOT a hash or verification of any
Water-installed binary. Do not assume WfW 3.11's file is identical.
The 1992 SDK confirms a Win16 Control Panel applet resides in a
DLL, discovered and invoked by `CONTROL.EXE`; original exports and
ordinals should be verified against a lawful original NE image.
Do not silently replace this with Win32 `CPlApplet`.

## Historical UI and three independent settings

Path for Windows 3.1 and WfW 3.11: **Control Panel → 386 Enhanced →
Virtual Memory → Change**. Exact conditional controls depend on
release, enhanced-mode status, compatible drivers and guest hardware.

1. **Paging / swap-file configuration**: demand paging, temporary
   (`WIN386.SWP`) versus permanent (`386SPART.PAR`) swap,
   selected drive and size in KB, free space, and maximum/recommended
   size. Resource Kit Q83436 documents distinct `[386Enh]` keys:
   `Paging`, `PagingDrive`, `PagingFile`,
   `PermSwapDOSDrive`, `PermSwapSizeK`,
   `MaxPagingFileSize`. The temporary and permanent paths are NOT
   interchangeable. Verify exact application behavior from original
   setup and original UI before implementing writes.
2. **32-bit DISK access**: Windows 3.1's FastDisk/WDCTRL-compatible
   block-level disk access. `[386Enh]` key
   `32BitDiskAccess=On/Off` expresses the requested configuration,
   not proof of an active driver. Q83435 says the checkbox is not
   displayed if the key is absent when the hard disk is unsupported;
   the original UI and 32-bit disk path also depend on compatible
   controllers/virtual drivers. The change needs a Windows restart.
   Do not enable a real disk controller by simply setting this key.
3. **32-bit FILE access**: a **different** WfW 3.11-specific
   VFAT.386/VCACHE.386 cached filesystem access mechanism, with a
   user-configurable cache size and per-drive active status.
   Do not show the WfW 3.11 control in plain Windows 3.1 or WfW 3.1.
   Microsoft Q109510 identifies IFSHLP.SYS/VSHARE.386 and certain
   real-mode redirectors as actual compatibility prerequisites;
   Q108079 records a 24,576 KB GUI maximum for the WfW 3.11 cache.
   Its `[VCache]` `MinFileCache`/`MaxFileCache` configuration is
   independent of the `[386Enh]` disk-access toggle. The presence
   of `32BitDiskAccess=On` does not establish that 32-bit file
   access is available or enabled.

**OS/version boundary:** Windows 3.0 had 386-enhanced-mode controls,
but this ledger has not verified its `CPWIN386.CPL` packaging or
identical dialog layout. Windows 3.1/WfW 3.1 disk-access behavior,
WfW 3.11 VFAT file-access behavior, and Win95/Win98 I/O Supervisor
must remain distinct. Never import NT paging-file UI or NT kernel
storage semantics into Win3.1 because the names sound alike.

## Read-only status versus requested settings

A correct UI must distinguish at least these independent facts:

- Key present? (checkbox eligibility on the documented Win3.1 path)
- Setting requested? (value read from the *guest* `SYSTEM.INI`)
- Hardware/driver eligible? (FastDisk, WDCTRL, VFAT, VCACHE,
  IFSHLP, controller, per-drive restrictions)
- Operational in this session? (confirmed VMM/drive status)
- Requested change pending restart? (persisted settings cannot be
  reported as active immediately)

Display **unsupported/unknown** rather than guessing active disk
or paging mode. No write should occur if the backing emulated
controller, VMM state, guest filesystem, swap allocation, or rollback
mechanism is missing. A file-backed `SYSTEM.INI` is not a hardware
capability oracle.

## Current Water code audit

| Subsystem / source | Present behavior | Missing prerequisite |
| --- | --- | --- |
| `programs/control/control.c` | Win32 executable delegating to `Control_RunDLLW` | Original Win3.1 Win16 CONTROL.EXE host and Win16 applet lifecycle |
| `dlls/shell32/control.c` | Modern Win32 `CPlApplet` discovery | Does not establish a Win16 NE CPL registration path |
| `dlls/cpwin386.cpl16` | No such directory in audited `dlls/` tree | Native Win16 CPL exports, resource/dialog ABI, personality gate |
| `programs/win386/win386.c` | Enhanced-mode session identity, WfW 3.1/3.11 product flags | Actual pager state, disk capability enumeration, pending restart state |
| `dlls/krnl386.exe16/win386.c` | Queries validated WIN386 session metadata | Query for supported/active paging and disk access |
| `dlls/vmm.vxd/vmm.c` | Partial virtual memory services via VxDCall | Full Win3.x page swapping, permanent swap allocation, FastDisk |
| `dlls/krnl386.exe16/file.c` and `dlls/kernel32/profile.c` | Existing Win16 profile wrappers / shared INI parser | No audited CPL owner/writer for `[386Enh]` keys |
| `programs/ntio.sys/int13.c` and `dlls/int13.vxd` | Separate DOS and **Win95** INT13 compatibility work | Not interchangeable with Win3.1 WDCTRL/FastDisk |
| `dlls/ifsmgr.vxd`, `dlls/ios.vxd` | Separate 9x VxD layers | Not evidence of functioning WfW 3.11 VFAT/VCACHE |

No `cpwin386.cpl16`/original Win3.1 CPL build target found during
the October 23 repository directory audit. This is **not** a claim
that Water has no generic paging or disk APIs anywhere else.

## Minimal implementation path with failure guards

1. **Evidence first**: extract `CPWIN386.CP_` from original media
   (Win3.1 and WfW 3.11 separately); record expanded NE headers,
   imports, exports/ordinals, CPL entrypoints, dialog resources,
   file hashes and setup provenance. Test loading the authentic
   CPL through a 16-bit Control Panel host before replacing it.
2. **Win16 applet/host ABI**: implement host `CPlApplet` interaction
   and discovery according to the Windows 3.1 SDK. If a source
   implementation is necessary, put a 16-bit NE personality behind
   an explicit build/runtime gate rather than masquerading as
   `dlls/shell32`/modern Win32 `control.exe`.
3. **Read-only first**: show the real guest `[386Enh]` settings and
   statuses only where independently available. Do not allow a checkbox
   merely because the config contains `32BitDiskAccess=On`.
   Test disabled, omitted, malformed, and oversized values.
4. **Pager backend**: only after VMM paging, active swap mapping,
   safe free-space sizing, file locking, and temporary/permanent
   lifecycle work. Never allocate a 386SPART.PAR by an unchecked
   applet action, and never touch physical/raw host disks.
5. **Disk backend**: require a compatible emulated Win3.1 FastDisk
   path and per-drive status. Unsupported hardware must fail
   closed. Keep original DOS BIOS 13h and Win95 IOS/INT13.VXD apart.
6. **WfW 3.11-only file backend**: verify original VFAT/VCACHE
   behavior, IFSHLP, redirector conflicts, and cache-size limits
   before enabling/advertising any file-access option.
7. **Transactional configuration**: guest-only backups, atomic
   changes where possible, correct `SYSTEM.INI`/section/key case
   handling, a restart requirement, and rollback if activation
   fails. Never quietly change an already running VM's I/O mode.

### Proposed compatibility matrix

| Test | Win3.1 standard | Win3.1 enhanced | WfW 3.11 enhanced |
| --- | --- | --- | --- |
| 386 Enhanced entry availability | Absent/inactive; original behavior to confirm | Present on a supported setup | Present on a supported setup |
| Virtual-memory state | Not an active 386 pager | Temporary/permanent/off variants | Temporary/permanent/off variants |
| `32BitDiskAccess` key absent | No fabricated active 32-bit disk | UI checkbox absent per Q83435 | Compare genuine WfW behavior |
| `32BitDiskAccess=On`, incompatible controller | Never report active | Report unsupported/fallback | Report unsupported/fallback |
| 32-bit FILE access | Absent | Absent | Conditional; dependent on VFAT/VCACHE |
| Change settings without restart | No false immediate activation | Pending, not active | Pending, not active |
| Unsupported host/raw disk | Must never mutate | Must never mutate | Must never mutate |

These are proposed expected conditions drawn from period references.
Any case without a real reference installation is marked **NOT RUN**
until verified; no actual emulator compatibility is claimed.

## Sources

- Microsoft KB **Q86023**, *Control Panel .CPL Files and Icon
  Installation*: files, shipped compressed/expanded sizes, disc numbers:
  https://jeffpar.github.io/kbarchive/kb/086/Q86023/
- Microsoft Windows 3.1 Resource Kit (1992), Chapter 3 Windows files:
  https://www.bitsavers.org/pdf/microsoft/resource_kits/0030-31645_Windows_3.1_Resource_Kit_199202.pdf
- Microsoft Windows 3.1 SDK (1992), Chapter 15 Control Panel apps:
  https://bitsavers.trailing-edge.com/pdf/microsoft/windows_3.1/Microsoft_Windows_3.1_SDK_1992/PC28915-0492_Programmers_Reference_Volume_1_199204.pdf
- Microsoft KB **Q83435** and **Q83436**, Win3.1 `SYSTEM.INI` `[386Enh]`:
  https://jeffpar.github.io/kbarchive/kb/083/Q83435/
  https://jeffpar.github.io/kbarchive/kb/083/Q83436/
- Microsoft KB **Q109500**, WfW 3.11 `SYSTEM.INI`:
  https://jeffpar.github.io/kbarchive/kb/109/Q109500/
- Microsoft WfW 3.11 User's Guide and Resource Kit (1993):
  https://bitsavers.org/pdf/microsoft/windows_3.1/Windows_for_Workgroups_3.11_Users_Guide_1993.pdf
  https://ftpmirror.your.org/pub/misc/bitsavers/pdf/microsoft/resource_kits/0030-54303_Windows_for_Workgroups_3.11_Resource_Kit_1993.pdf
- Microsoft KB **Q109510** (IFSHLP, redirectors and file access):
  https://jeffpar.github.io/kbarchive/kb/109/Q109510/
- Microsoft KB **Q108079** (WfW 3.11 cache limit and `[VCache]`):
  https://jeffpar.github.io/kbarchive/kb/108/Q108079/
