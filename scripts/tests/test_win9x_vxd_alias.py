#!/usr/bin/env python3
"""Check the Win32 VxD name dispatch without loading any module."""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class Win9xVxdAliasTests(unittest.TestCase):
    def test_explicit_386_does_not_open_another_module(self):
        source = (ROOT / "dlls/krnl386.exe16/vxd.c").read_text()
        start = source.index("HANDLE __wine_vxd_open(")
        alias = source.rfind("static BOOL vxd_alias_name(", 0, start)
        if alias != -1:
            start = alias
        end = source.index("    /* try to load the module first */", start)
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            harness = tmp / "alias.c"
            harness.write_text(r"""
#include <assert.h>
#include <wchar.h>
#include <wctype.h>
typedef int BOOL, HANDLE, HMODULE, DWORD, SECURITY_ATTRIBUTES;
typedef wchar_t WCHAR;
typedef const WCHAR *LPCWSTR;
#define TRUE 1
#define FALSE 0
#define ERROR_FILE_NOT_FOUND 2
#define lstrlenW wcslen
static DWORD last_error;
static WCHAR dispatched[13];
static void SetLastError(DWORD error) { last_error = error; }
static void wcslwr(WCHAR *s)
{
    for (; *s; s++) *s = towlower(*s);
}
static int wcsicmp(const WCHAR *left, const WCHAR *right)
{
    while (*left && towlower(*left) == towlower(*right)) left++, right++;
    return towlower(*left) != towlower(*right);
}
""" + source[start:end] + r"""
    (void)access; (void)sa; (void)module; (void)i; (void)handle;
    wcscpy(dispatched, name);
    return 1;
}
int main(void)
{
    assert(!__wine_vxd_open(L"VNETBIOS.386", 0, 0));
    assert(last_error == ERROR_FILE_NOT_FOUND && !*dispatched);
    assert(__wine_vxd_open(L"VNETBIOS.VxD", 0, 0));
    assert(!wcscmp(dispatched, L"vnetbios.vxd"));
    assert(__wine_vxd_open(L"VWIN32", 0, 0));
    assert(!wcscmp(dispatched, L"vwin32.vxd"));
    assert(!__wine_vxd_open(L"VWIN32.DLL", 0, 0));
    assert(!__wine_vxd_open(L"guest\\VWIN32.VXD", 0, 0));
    assert(!__wine_vxd_open(L"TOOLONGXX.VXD", 0, 0));
    return 0;
}
""")
            binary = tmp / "alias"
            subprocess.run(["cc", "-std=c11", str(harness), "-o", str(binary)], check=True)
            subprocess.run([binary], cwd=tmp, check=True)


if __name__ == "__main__":
    unittest.main()
