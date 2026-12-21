# Windows 95 installation media: .386 inventory

Scope: literal `.386` filenames in Microsoft's published Windows 95 retail
CD-ROM and OSR2 CD-ROM cabinet listings. This is not an installed-system
inventory, OEM add-on audit, binary verification, or list of every VxD.
Sizes are the listed uncompressed sizes. No Microsoft binaries are included.

## Original retail CD (4.00.950)

| File | Listed cabinet | Bytes | Water source coverage |
| --- | --- | ---: | --- |
| `VPMTD.386` | `WIN95_03.CAB` | 5,668 | No matching driver module found; role not verified from the binary. |
| `VDHCP.386` | `WIN95_12.CAB` | 27,961 | `vdhcp.vxd` is a limited Win32 IOCTL shim, not the original driver. |
| `VIP.386` | `WIN95_12.CAB` | 62,614 | No matching driver module found. |
| `VNBT.386` | `WIN95_12.CAB` | 95,969 | `vnbt.vxd` answers selected Win32 queries, not the original driver. |
| `VTCP.386` | `WIN95_12.CAB` | 47,377 | No matching driver module found. |
| `VTDI.386` | `WIN95_12.CAB` | 5,687 | No matching driver module found. |

Retail archive sweep: [part 1](https://jeffpar.github.io/kbarchive/kb/135/Q135540/),
[part 2](https://jeffpar.github.io/kbarchive/kb/135/Q135537/),
[part 3](https://jeffpar.github.io/kbarchive/kb/135/Q135538/),
[part 4](https://jeffpar.github.io/kbarchive/kb/135/Q135539/),
[part 5](https://jeffpar.github.io/kbarchive/kb/135/Q135541/). Water coverage
was checked at `17ae5b5d0ea3d360bed314f102fc84f073ce0866`; a missing matching
module does not mean Wine lacks host-backed socket functionality.

Microsoft [KB 140903](https://www.betaarchive.com/wiki/index.php?title=Microsoft_KB_Archive%2F140903)
identifies the five `WIN95_12.CAB` members as the Windows 95 TCP/IP set. It
documents a mixed-install failure where the older Workgroups TCP/IP files
in the Windows directory can be chosen ahead of the Windows 95 versions
in its System subdirectory. Matching names do not establish build or ABI
identity. Do not replace one generation with the other, use Wine's same-stem
`.vxd` names as substitutes, or treat the documented search precedence as
a rule for every driver.

## OSR2 is a separate inventory

The published OSR2 list contains the same six filenames plus
`MNMVDD.386` (5,291 bytes, [WIN95_14.CAB](https://jeffpar.github.io/kbarchive/kb/158/Q158209/)).
It was not in the reviewed retail listings. OSR2 lists
[`VPMTD.386` under WIN95_04.CAB](https://jeffpar.github.io/kbarchive/kb/158/Q158194/)
and the [five TCP/IP files under WIN95_18.CAB](https://jeffpar.github.io/kbarchive/kb/158/Q158193/).
In the latter group, OSR2's published sizes for VDHCP (27,973) and VNBT
(95,481) differ from retail. Equal sizes on other rows do not prove identical
binaries. Other reviewed OSR2 parts:
[1](https://jeffpar.github.io/kbarchive/kb/158/Q158190/),
[3](https://jeffpar.github.io/kbarchive/kb/158/Q158210/),
[6](https://jeffpar.github.io/kbarchive/kb/158/Q158191/).

## Compatibility next step

Use release-matched TCP/IP files from lawful media to trace the original
network driver's selection and initialization, starting with the
Windows-directory versus System-directory collision from KB 140903.
Keep that case separate from DOS WIN386 and from a Win32 application opening
a Wine `.vxd` module. This audit made no loader, networking, or build change.
