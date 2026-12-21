#!/usr/bin/env python3
"""Verify the actual KRNL386 export policy with synthetic guest profiles."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
KERNEL = ROOT / "dlls/krnl386.exe16"


class Nt3WowVxdExports(unittest.TestCase):
    def test_vxd_exports_follow_the_guest_family(self):
        module = (KERNEL / "ne_module.c").read_text()
        spec = (KERNEL / "krnl386.exe16.spec").read_text()
        ordinals = re.findall(r"(?m)^[ \t]*(\d+) pascal -register __wine_vxd_", spec)
        self.assertIn("939", ordinals)

        names = (
            "krnl386_state_is_nt", "krnl386_state_is_nt_version",
            "krnl386_state_is_nt5_plus", "krnl386_state_is_pre9x_standard",
            "krnl386_state_is_pre9x_enhanced", "krnl386_state_is_win9x",
            "is_vxd_entry_ordinal", "krnl386_compatible_hides_kernel_ordinal",
            "krnl386_native_hides_kernel_ordinal",
        )
        functions = []
        for name in names:
            start = module.index(f"static BOOL {name}(")
            functions.append(module[start:module.index("\n}", start) + 2])

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            harness = tmp / "vxd-policy.c"
            harness.write_text("""
#include <assert.h>
#include <stddef.h>
typedef int BOOL;
typedef unsigned short WORD;
typedef int NE_MODULE;
#define TRUE 1
#define FALSE 0
enum { WATER_WIN16_LINE_PRE9X_FAMILY, WATER_WIN16_LINE_NT_FAMILY,
       WATER_WIN16_LINE_WIN9X_FAMILY, WATER_WIN16_MODE_STANDARD_FAMILY };
struct water_win16_profile { int line, mode; WORD major, minor; };
struct krnl386_guest_state { struct water_win16_profile profile; BOOL win386_active; };
static struct krnl386_guest_state state;
static const struct krnl386_guest_state *get_krnl386_guest_state(void) { return &state; }
static BOOL is_kernel_module(const NE_MODULE *module) { return module != NULL; }
static BOOL water_win16_profile_is_version(const struct water_win16_profile *p,
                                           WORD major, WORD minor)
{
    return p->major == major && p->minor == minor;
}
""" + "\n".join(functions) + "\nstatic const WORD ordinals[] = {" +
                ", ".join(ordinals) + """};
int main(void)
{
    static const WORD nt_minors[] = {10, 50, 51};
    NE_MODULE kernel;
    for (unsigned i = 0; i < sizeof(ordinals) / sizeof(*ordinals); i++)
    {
        WORD ordinal = ordinals[i];
        assert(is_vxd_entry_ordinal(ordinal));
        state.profile.line = WATER_WIN16_LINE_NT_FAMILY;
        state.profile.major = 3;
        for (unsigned j = 0; j < sizeof(nt_minors) / sizeof(*nt_minors); j++)
        {
            state.profile.minor = nt_minors[j];
            assert(krnl386_compatible_hides_kernel_ordinal(&kernel, ordinal));
            assert(krnl386_native_hides_kernel_ordinal(&kernel, ordinal));
            assert(!krnl386_compatible_hides_kernel_ordinal(NULL, ordinal));
            assert(!krnl386_compatible_hides_kernel_ordinal(&kernel, 103));
        }
        state.profile.line = WATER_WIN16_LINE_PRE9X_FAMILY;
        state.profile.mode = WATER_WIN16_MODE_STANDARD_FAMILY;
        state.win386_active = FALSE;
        assert(krnl386_native_hides_kernel_ordinal(&kernel, ordinal));
        state.win386_active = TRUE;
        assert(!krnl386_compatible_hides_kernel_ordinal(&kernel, ordinal));
        assert(!krnl386_native_hides_kernel_ordinal(&kernel, ordinal));
        state.win386_active = FALSE;
        state.profile.line = WATER_WIN16_LINE_WIN9X_FAMILY;
        assert(!krnl386_native_hides_kernel_ordinal(&kernel, ordinal));
    }
    return 0;
}
""")
            binary = tmp / "vxd-policy"
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                            str(harness), "-o", str(binary)], check=True)
            subprocess.run([binary], cwd=tmp, check=True)


if __name__ == "__main__":
    unittest.main()
