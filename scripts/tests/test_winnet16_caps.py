#!/usr/bin/env python3
"""Check Win16 network status and capability functions without a Wine guest."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


def function(source, name):
    start = source.index("WORD WINAPI " + name + "(")
    return source[start:source.index("\n}", start) + 2]


class WinNet16CapsTests(unittest.TestCase):
    def test_no_capabilities_or_success_for_exported_stubs(self):
        source = (ROOT / "dlls/user.exe16/network.c").read_text()
        header = (ROOT / "include/wine/winnet16.h").read_text()
        constants = [line for line in header.splitlines()
                     if line.startswith(("#define WN16_", "#define WNNC16_"))]
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            test = tmp / "caps.c"
            test.write_text("\n".join([
                "#include <assert.h>",
                "typedef unsigned short WORD, HWND16;",
                "#define WINAPI",
                "#define FIXME(...) ((void)hWndParent, (void)iType)",
                *constants,
                *(function(source, name) for name in ("WNetGetCaps16",
                   "WNetConnectDialog", "WNetConnectionDialog16")),
                """
int main(void)
{
    assert(WNetGetCaps16(WNNC16_CONNECTION) == WNNC16_CON_GetConnections);
    assert(WNetGetCaps16(WNNC16_PRINTING) == 0);
    assert(WNetGetCaps16(WNNC16_DIALOG) == 0);
    assert(WNetGetCaps16(WNNC16_ERROR) == 0);
    assert(WNetGetCaps16(WNNC16_PRINTMGREXT) == 0);
    assert(WNetGetCaps16(WNNC16_USER) == 1);
    assert(WNetGetCaps16(WNNC16_ADMIN) & WNNC16_ADM_GetDirectoryType);
    assert(WNetConnectDialog(0, 0) == WN16_NOT_SUPPORTED);
    assert(WNetConnectionDialog16(0, 0) == WN16_NOT_SUPPORTED);
    return 0;
}
""",
            ]))
            executable = tmp / "caps"
            subprocess.run(["cc", "-Wall", "-Wextra", "-Werror", str(test),
                            "-o", str(executable)], check=True)
            subprocess.run([executable], check=True, cwd=tmp)


if __name__ == "__main__":
    unittest.main()
