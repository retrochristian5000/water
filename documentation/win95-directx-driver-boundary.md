# Windows 95 DirectX and the .386 driver boundary

This comparison covers Microsoft's published Windows 95 retail and OSR2
CD-ROM inventories, the DirectX 5.0 download manifest, and the DirectX
6.1 update inventory. No binaries were extracted or executed.

| Corpus | Observed hardware or bridge components |
| --- | --- |
| Windows 95 retail 4.00.950 (July 1995) | No DirectDraw or DirectSound runtime files by those names in the retail CAB inventory. The separately documented retail .386 set is not a DirectX manifest. |
| Windows 95 OSR2, with DirectX 2.0 | `WIN95_13.CAB` lists `DDRAW.DLL`, `DDRAW16.DLL`, `DDHELP.EXE`, `DSOUND.DLL`, and `DSOUND.VXD`, among other DirectX files. |
| DirectX 5.0 download | `DDRAW16.DLL`, `DDHELP.EXE`, `DSOUND.VXD`, `DINPUT.VXD`, and vendor VxDs including `CWBMIDI.VXD`. No literal .386 file entries in the published manifest. `MSDDRAW.INF` is an INF whose listed size happens to be 386 bytes. |
| DirectX 6.1 update | `DDRAW.VXD`, `DDRAW16.DLL`, and `DSOUND.VXD` are explicitly listed. No literal .386 file entries in this update list. |

Sources: [retail .386 inventory](win95-386-corpus.md),
[Microsoft's OSR2 DirectX 2.0 description](https://jeffpar.github.io/kbarchive/kb/155/Q155002/),
[OSR2 cabinet listing](https://jeffpar.github.io/kbarchive/kb/158/Q158210/),
[DirectX 5.0 download list](https://jeffpar.github.io/kbarchive/kb/182/Q182731/),
and [DirectX 6.1 update list](https://jeffpar.github.io/kbarchive/kb/216/Q216355/).
These results do not rule out older or third-party drivers already present
on a particular upgraded machine.

## What to compare in Water

The original DirectDraw architecture used a display-driver hardware
abstraction layer and a software fallback. Hardware access does not
imply a .386 filename. See the contemporary
[Microsoft Game SDK DirectDraw article](https://jacobfilipp.com/MSJ/1995/1995-11.pdf#page=12).

At Water commit `9401ab0a6b295dce48acce3ab31abe7bc32eb503`:

- `dlls/ddraw/ddraw.c` creates a WineD3D instance; it can retry with
  `WINED3D_NO3D` when the first creation fails. It doesn't bootstrap the
  original `DDRAW.VXD`, and the presence of `ddraw.dll` doesn't establish
  that the old driver callback ABI exists.
- `dlls/dsound` builds the DirectSound API DLL. There is no corresponding
  original `DSOUND.VXD` module in the audited source tree.
- The previously cataloged `VTCP.386` is a Windows 95 network driver,
  not a DirectDraw or DirectSound hardware component. A DirectPlay session
  over TCP/IP can depend on the installed network stack, but the link
  should not be used to import that driver into the DirectDraw path.
- The Microsoft DirectX 5.0 download lists `CWBMIDI.VXD` at 14,513 bytes.
  This is a useful comparison for [Water's Crystal MIDI investigation](cwbmidi-vxd.md),
  not proof that its binary is identical to the Windows 98 FE copy.
  Compare verified source media and file versions before merging those cases.

For a failing Windows 95 game, first establish whether it imports DirectDraw,
DirectSound, or DirectPlay, or explicitly asks for a vendor device. Test the
API behavior on Water separately from the native Win95 driver path. For
DirectDraw, capabilities and surface creation in hardware-only versus
emulation-only mode give a more useful starting point than searching for
a same-stem .386 file. No loader or runtime behavior was changed by this audit.
