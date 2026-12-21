#!/usr/bin/env python3
"""Exercise both WinOldAp grabber-selection paths with host stubs."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class GrabberTests(unittest.TestCase):
    def test_winoldap_preserves_grabber_errors_and_rejects_truncation(self):
        source = (ROOT / "programs/winoldap.mod16/winoldap.c").read_text()
        enhanced = (ROOT / "programs/winoa386.mod16/winoa386.c").read_text()
        definition = re.search(r"#ifndef WINE_WINOLDAP_GRABBER_KEY.*?#endif",
                               source, re.S)[0]
        second_definition = re.search(r"(?m)^#define WINE_WINOLDAP_GRABBER_KEY .+$",
                                      enhanced)[0]
        begin = re.search(r"static (?:BOOL|DWORD) load_video_grabber\(", source).start()
        function = source[begin:source.index("\n}", begin) + 2]
        harness = r"""
#include <assert.h>
#include <string.h>
typedef unsigned int DWORD;
typedef unsigned short HINSTANCE16;
typedef int BOOL;
#define TRUE 1
#define FALSE 0
#define MAX_PATH 260
#define ERROR_SUCCESS 0
#define ERROR_FILE_NOT_FOUND 2
#define ERROR_NOT_ENOUGH_MEMORY 8
#define ERROR_BAD_FORMAT 11
#define ERROR_FILENAME_EXCED_RANGE 206
#define ARRAY_SIZE(a) (sizeof(a)/sizeof((a)[0]))
#define WINE_WARN(...) ((void)0)
#define WINE_TRACE(...) ((void)0)
static const char *value;
static unsigned calls, load_result;
static const char *expected;
static DWORD GetPrivateProfileStringA(const char *section, const char *key,
                                      const char *fallback, char *out, DWORD size,
                                      const char *ini)
{
    assert(!strcmp(section, "boot") && !strcmp(ini, "SYSTEM.INI"));
    assert(!strcmp(key, EXPECTED_KEY) && !*fallback);
    DWORD len = strlen(value);
    if (len >= size) len = size - 1;
    memcpy(out, value, len);
    out[len] = 0;
    return len;
}
static HINSTANCE16 LoadLibrary16(const char *name)
{
    calls++;
    assert(expected && !strcmp(name, expected));
    return load_result;
}
"""
        main = r"""
int main(void)
{
    HINSTANCE16 module = 99;
    char oversized[300];
    memset(oversized, 'A', sizeof(oversized) - 1);
    oversized[sizeof(oversized) - 1] = 0;
    value = oversized;
    assert(load_video_grabber(&module) == ERROR_FILENAME_EXCED_RANGE);
    assert(!calls && !module);
    value = "";
    assert(load_video_grabber(&module) == ERROR_SUCCESS);
    assert(!calls && !module);
    value = expected = EXPECTED_FILE;
    load_result = ERROR_BAD_FORMAT;
    assert(load_video_grabber(&module) == ERROR_BAD_FORMAT && !module);
    load_result = ERROR_FILE_NOT_FOUND;
    assert(load_video_grabber(&module) == ERROR_FILE_NOT_FOUND && !module);
    load_result = 0;
    assert(load_video_grabber(&module) == ERROR_NOT_ENOUGH_MEMORY && !module);
    load_result = 32;
    assert(load_video_grabber(&module) == ERROR_SUCCESS && module == 32);
    assert(calls == 4);
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            for key, file, prefix in (
                ("286grabber", "cga.gr2", ""), ("386grabber", "cga.gr3", second_definition),
            ):
                with self.subTest(key=key):
                    code = tmp / "grabber.c"
                    code.write_text(prefix + "\n" + definition + "\n" +
                                    f'#define EXPECTED_KEY "{key}"\n'
                                    f'#define EXPECTED_FILE "{file}"\n' +
                                    harness + function + main)
                    binary = tmp / "grabber"
                    subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                                    str(code), "-o", str(binary)], check=True)
                    subprocess.run([binary], cwd=tmp, check=True)
        self.assertRegex(source, r"if \(\(error = load_video_grabber\( &grabber \)\)\)"
                                 r"\s*\{[\s\S]*?\n\s*ExitThread\( error \);")


if __name__ == "__main__":
    unittest.main()
