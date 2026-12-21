# Windows 3.0 CGA: hardware, virtual display, and grabber

The [Windows 3.0 DDK Installation and Update Guide, §§7.1–7.2](https://www.pcjs.org/documents/books/mspl13/win/w3ddkins/)
documents separate sources for the CGA virtual display device (`VDDCGA`)
and the enhanced-mode grabber (`CGAGRB`, or `MAKECGA` for NMAKE). The VDD
virtualizes the adapter; the paired grabber renders a DOS VM's display
inside a Windows window. The DDK also covers Compaq Plasma (IDC) in the
CGA VDD, but lists a distinct plasma grabber build. A generic display
driver or a mismatched grabber cannot establish that this pair works.

[Microsoft KB 84753](https://jeffpar.github.io/kbarchive/kb/084/Q84753/)
identifies the Windows 3.0 files and their roles: `[boot] display.drv=CGA.DRV`,
`[boot] 386grabber=CGA.GR3`, and `[386Enh] display=VDDCGA.386`.
`CGA.GR2` is the standard-mode grabber. The DDK's one-plane Windows
CGA display driver is not the same layer as a DOS program using a four-color
CGA mode. Microsoft's [Zenith TurbosPort note](https://ftp.zx.net.nz/pub/archive/ftp.microsoft.com/MISC/KB/en-us/85/119.HTM)
also describes a vendor-modified VDD; don't assume that copy is stock.

## First tests for Water

1. **Adapter test, independent of Windows.** Run a guest mode-4 test
   (320 × 200, four palette indices). Verify the row mapping: the even
   scanlines start at physical `B8000h` and odd scanlines at `BA000h`,
   with 80 bytes per row in each bank. Put contrasting pixel patterns into
   the first byte of each bank and verify that the renderer produces two
   different rows, not two adjacent blocks from a linear framebuffer.
   Use palette indices first so color selection is a separate test.
   [IBM Video Subsystems technical reference](https://ardent-tool.com/docs/pdf/42G2193_PS2_Hardware_Interface_Technical_Reference_Video_Subsystems_Sep92.pdf#page=43)
   documents the compatible CGA addressing and packing.
2. **VM state and grabber test.** Switch a DOS program from full-screen to
   windowed, then back, and verify both scanline banks survive. The
   [Windows 3.0 DDK Adaptation Guide, §4.5.4](https://www.pcjs.org/documents/books/mspl13/win/w3ddkadp/)
   treats CGA graphics as one page and saves the entire 16 KiB adapter
   memory. Don't infer the save range from the number of visible pixel bytes.
3. **Original driver integration.** Use the matched stock CGA VDD and
   enhanced grabber from the same verified Windows 3.0 release. Log the
   first unmet VMM, port, or display-state dependency instead of claiming
   that a successful LE header check equals initialization.

Water's existing read-only BIOS query (`INT 10h / AH=0Fh`) is a starting
point only. This research did not add mode switching, a CGA renderer, or
original driver execution, and no binaries were downloaded or imported.

## Water's current setup behavior

Win16 USER still loads the generic DISPLAY.DRV frontend rather than
selecting the installed CGA.DRV from SYSTEM.INI. Wine's bitmap font
initialization uses its registry-backed font setup; the Q84753 INI font
entries are not a native CGA font pipeline. WINOLDAP and WINOA386 read
286grabber and 386grabber respectively and attempt to load the selected
module. They do not connect it to a functioning VDD or CGA renderer.
A missing configured module and an invalid module must remain distinguishable
from each other, and neither is evidence that the display hardware is active.
