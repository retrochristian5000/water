/*
 * Windows/386 enhanced-mode compatibility host
 *
 * WIN386.EXE is the DOS-based Windows 3.x enhanced-mode host personality.
 * It owns VMM/VM session identity and launches the System VM.  It is kept
 * deliberately separate from NTVDM, whose semantics belong to Windows NT.
 */

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "windef.h"
#include "winbase.h"
#include "wine/win16_profile.h"
#include "wine/win386.h"
#include "wine/debug.h"

WINE_DEFAULT_DEBUG_CHANNEL(win386);

C_ASSERT(sizeof(struct water_win386_session) == WATER_WIN386_SESSION_SIZE);
C_ASSERT(FIELD_OFFSET(struct water_win386_session, windows_mux_version) == 16);
C_ASSERT(FIELD_OFFSET(struct water_win386_session, dos_version) == 20);
C_ASSERT(FIELD_OFFSET(struct water_win386_session, dos_family) == 22);
C_ASSERT(FIELD_OFFSET(struct water_win386_session, next_vm) == 24);

static char *append_quoted_arg(char *dst, const char *src)
{
    unsigned int backslashes = 0;

    *dst++ = '"';
    while (*src)
    {
        if (*src == '\\')
        {
            *dst++ = *src++;
            backslashes++;
            continue;
        }
        if (*src == '"')
        {
            while (backslashes)
            {
                *dst++ = '\\';
                backslashes--;
            }
            *dst++ = '\\';
            *dst++ = *src++;
            backslashes = 0;
            continue;
        }
        backslashes = 0;
        *dst++ = *src++;
    }

    while (backslashes)
    {
        *dst++ = '\\';
        backslashes--;
    }
    *dst++ = '"';
    return dst;
}

static char *build_command_line(char **argv)
{
    SIZE_T size = 1;
    char *buffer, *p;
    int i;

    for (i = 0; argv[i]; i++) size += 2 * strlen(argv[i]) + 4;
    if (!(buffer = HeapAlloc(GetProcessHeap(), 0, size))) return NULL;

    p = buffer;
    for (i = 0; argv[i]; i++)
    {
        if (i) *p++ = ' ';
        p = append_quoted_arg(p, argv[i]);
    }
    *p = 0;
    return buffer;
}

static BOOL parse_dos_version(const char *str, WORD *version)
{
    char *end;
    unsigned long major, minor = 0;

    if (!str || !*str) return FALSE;

    major = strtoul(str, &end, 10);
    if (end == str || major > 255) return FALSE;

    if (*end == '.')
    {
        const char *minor_start = ++end;
        minor = strtoul(minor_start, &end, 10);
        if (end == minor_start || minor > 255) return FALSE;
    }

    if (*end) return FALSE;

    *version = WATER_WIN386_DOS_VERSION(major, minor);
    return TRUE;
}

static BOOL parse_dos_family(const char *str, BYTE *family)
{
    if (!strcmp(str, "msdos"))
    {
        *family = WATER_WIN386_DOS_FAMILY_MSDOS;
        return TRUE;
    }
    if (!strcmp(str, "pcdos"))
    {
        *family = WATER_WIN386_DOS_FAMILY_PCDOS;
        return TRUE;
    }
    return FALSE;
}

static const char *dos_family_name(BYTE family)
{
    switch (family)
    {
    case WATER_WIN386_DOS_FAMILY_MSDOS:
        return "MS-DOS";
    case WATER_WIN386_DOS_FAMILY_PCDOS:
        return "PC-DOS";
    default:
        return "unknown";
    }
}

static BOOL parse_workgroups(const char *str, DWORD *flags)
{
    if (!strcmp(str, "3.1") || !strcmp(str, "3.10"))
    {
        *flags = WATER_WIN386_FLAG_WORKGROUPS;
        return TRUE;
    }
    if (!strcmp(str, "3.11"))
    {
        *flags = WATER_WIN386_FLAG_WORKGROUPS | WATER_WIN386_FLAG_WFW311;
        return TRUE;
    }
    return FALSE;
}

static BOOL parse_version(const char *str, WORD *version)
{
    if (!strcmp(str, "3.0") || !strcmp(str, "3.00"))
    {
        *version = WATER_WIN386_VERSION_30;
        return TRUE;
    }
    if (!strcmp(str, "3.1") || !strcmp(str, "3.10"))
    {
        *version = WATER_WIN386_VERSION_31;
        return TRUE;
    }
    return FALSE;
}

static struct water_win386_session *open_session_rw(HANDLE *mapping)
{
    struct water_win386_session *state;
    char name[64];
    DWORD len;

    *mapping = NULL;

    len = GetEnvironmentVariableA(WATER_WIN386_SESSION_ENV, name, ARRAY_SIZE(name));
    if (!len || len >= ARRAY_SIZE(name)) return NULL;

    *mapping = OpenFileMappingA(FILE_MAP_ALL_ACCESS, FALSE, name);
    if (!*mapping) return NULL;

    state = MapViewOfFile(*mapping, FILE_MAP_ALL_ACCESS, 0, 0, WATER_WIN386_SESSION_SIZE);
    if (!state)
    {
        CloseHandle(*mapping);
        *mapping = NULL;
        return NULL;
    }

    if (state->magic != WATER_WIN386_MAGIC ||
        state->abi_version != WATER_WIN386_ABI_VERSION ||
        !(state->flags & WATER_WIN386_FLAG_ACTIVE) ||
        !(state->flags & WATER_WIN386_FLAG_VMM))
    {
        UnmapViewOfFile(state);
        CloseHandle(*mapping);
        *mapping = NULL;
        return NULL;
    }

    return state;
}

static BOOL query_session(struct water_win386_session *copy)
{
    struct water_win386_session *state;
    char name[64];
    HANDLE mapping;
    DWORD len;

    len = GetEnvironmentVariableA(WATER_WIN386_SESSION_ENV, name, ARRAY_SIZE(name));
    if (!len || len >= ARRAY_SIZE(name)) return FALSE;

    mapping = OpenFileMappingA(FILE_MAP_READ, FALSE, name);
    if (!mapping) return FALSE;

    state = MapViewOfFile(mapping, FILE_MAP_READ, 0, 0, WATER_WIN386_SESSION_SIZE);
    if (!state)
    {
        CloseHandle(mapping);
        return FALSE;
    }

    if (state->magic == WATER_WIN386_MAGIC &&
        state->abi_version == WATER_WIN386_ABI_VERSION &&
        (state->flags & WATER_WIN386_FLAG_ACTIVE))
    {
        *copy = *state;
        UnmapViewOfFile(state);
        CloseHandle(mapping);
        return TRUE;
    }

    UnmapViewOfFile(state);
    CloseHandle(mapping);
    return FALSE;
}

static int run_dos_vm(char **argv)
{
    struct water_win386_session *state;
    PROCESS_INFORMATION process;
    STARTUPINFOA startup;
    char old_vm[16], vm_text[16], *command;
    HANDLE mapping;
    DWORD old_vm_len, exit_code = 1;
    LONG vm;

    if (!argv[0]) return 1;
    if (!(command = build_command_line(argv))) return 1;

    state = open_session_rw(&mapping);
    if (!state)
    {
        fprintf(stderr, "win386: no active enhanced-mode session\n");
        HeapFree(GetProcessHeap(), 0, command);
        return 1;
    }

    vm = InterlockedIncrement(&state->next_vm) - 1;
    if (vm <= state->system_vm || vm > 0xffff)
    {
        fprintf(stderr, "win386: virtual-machine ID space exhausted\n");
        UnmapViewOfFile(state);
        CloseHandle(mapping);
        HeapFree(GetProcessHeap(), 0, command);
        return 1;
    }

    InterlockedIncrement(&state->active_vms);

    old_vm_len = GetEnvironmentVariableA(WATER_WIN386_VM_ENV, old_vm, ARRAY_SIZE(old_vm));
    sprintf(vm_text, "%ld", vm);
    SetEnvironmentVariableA(WATER_WIN386_VM_ENV, vm_text);

    memset(&startup, 0, sizeof(startup));
    startup.cb = sizeof(startup);
    memset(&process, 0, sizeof(process));

    TRACE("starting DOS VM %ld: %s\n", vm, debugstr_a(command));

    if (CreateProcessA(NULL, command, NULL, NULL, TRUE, 0, NULL, NULL, &startup, &process))
    {
        WaitForSingleObject(process.hProcess, INFINITE);
        GetExitCodeProcess(process.hProcess, &exit_code);
        CloseHandle(process.hThread);
        CloseHandle(process.hProcess);
    }
    else
        ERR("unable to start DOS VM %ld command %s, error %lu\n",
            vm, debugstr_a(command), GetLastError());

    if (old_vm_len && old_vm_len < ARRAY_SIZE(old_vm))
        SetEnvironmentVariableA(WATER_WIN386_VM_ENV, old_vm);
    else
        SetEnvironmentVariableA(WATER_WIN386_VM_ENV, NULL);

    InterlockedDecrement(&state->active_vms);

    UnmapViewOfFile(state);
    CloseHandle(mapping);
    HeapFree(GetProcessHeap(), 0, command);
    return exit_code;
}

static int show_status(void)
{
    struct water_win386_session state;
    char vm_text[16];
    DWORD len;

    if (!query_session(&state))
    {
        printf("WIN386 enhanced-mode session: inactive\n");
        return 1;
    }

    printf("WIN386 enhanced-mode session: active\n");
    if (state.flags & WATER_WIN386_FLAG_WORKGROUPS)
        printf("Product: Windows for Workgroups %s\n",
               (state.flags & WATER_WIN386_FLAG_WFW311) ? "3.11" : "3.1");
    else
        printf("Product: Windows %u.%02u\n",
               LOBYTE(state.windows_mux_version), HIBYTE(state.windows_mux_version));
    if (state.flags & WATER_WIN386_FLAG_NO_NETWORK)
        printf("Network boot: disabled by request\n");
    printf("Owner PID: %lu\n", state.owner_pid);
    printf("Windows mux version: %u.%02u\n",
           LOBYTE(state.windows_mux_version), HIBYTE(state.windows_mux_version));
    printf("DOS family: %s\n", dos_family_name(state.dos_family));
    printf("DOS version: %u.%02u\n",
           HIBYTE(state.dos_version), LOBYTE(state.dos_version));
    printf("System VM: %u\n", state.system_vm);
    printf("Active VMs: %ld\n", state.active_vms);
    printf("Next VM: %ld\n", state.next_vm);

    len = GetEnvironmentVariableA(WATER_WIN386_VM_ENV, vm_text, ARRAY_SIZE(vm_text));
    if (len && len < ARRAY_SIZE(vm_text)) printf("Current VM: %s\n", vm_text);
    return 0;
}

static int run_system_vm(WORD version, WORD dos_version, BYTE dos_family,
                         DWORD product_flags, char **argv)
{
    struct water_win386_session *state;
    PROCESS_INFORMATION process;
    STARTUPINFOA startup;
    char mapping_name[64], vm_text[16], old_kernel[16], *command;
    HANDLE mapping;
    DWORD old_kernel_len, exit_code = 1;

    if (!argv[0]) return 1;
    if (!(command = build_command_line(argv))) return 1;

    sprintf(mapping_name, "Water.Win386.%08lx", GetCurrentProcessId());

    mapping = CreateFileMappingA(INVALID_HANDLE_VALUE, NULL, PAGE_READWRITE, 0,
                                 WATER_WIN386_SESSION_SIZE, mapping_name);
    if (!mapping)
    {
        HeapFree(GetProcessHeap(), 0, command);
        return 1;
    }

    state = MapViewOfFile(mapping, FILE_MAP_ALL_ACCESS, 0, 0, WATER_WIN386_SESSION_SIZE);
    if (!state)
    {
        CloseHandle(mapping);
        HeapFree(GetProcessHeap(), 0, command);
        return 1;
    }

    memset(state, 0, WATER_WIN386_SESSION_SIZE);
    state->magic = WATER_WIN386_MAGIC;
    state->abi_version = WATER_WIN386_ABI_VERSION;
    state->flags = WATER_WIN386_FLAG_ACTIVE | WATER_WIN386_FLAG_VMM | product_flags;
    state->owner_pid = GetCurrentProcessId();
    state->windows_mux_version = version;
    state->system_vm = WATER_WIN386_VM_SYSTEM;
    state->dos_version = dos_version;
    state->dos_family = dos_family;
    state->next_vm = WATER_WIN386_VM_SYSTEM + 1;
    state->active_vms = 1;

    sprintf(vm_text, "%u", WATER_WIN386_VM_SYSTEM);
    old_kernel_len = GetEnvironmentVariableA(WATER_WIN16_KERNEL_ENV, old_kernel,
                                              ARRAY_SIZE(old_kernel));
    SetEnvironmentVariableA(WATER_WIN16_KERNEL_ENV, WATER_WIN16_KERNEL_KRNL386);
    SetEnvironmentVariableA(WATER_WIN386_SESSION_ENV, mapping_name);
    SetEnvironmentVariableA(WATER_WIN386_VM_ENV, vm_text);

    memset(&startup, 0, sizeof(startup));
    startup.cb = sizeof(startup);
    memset(&process, 0, sizeof(process));

    TRACE("starting System VM %u, Windows %u.%02u, %s %u.%02u: %s\n",
          state->system_vm, LOBYTE(version), HIBYTE(version),
          dos_family_name(dos_family), HIBYTE(dos_version), LOBYTE(dos_version),
          debugstr_a(command));

    if (CreateProcessA(NULL, command, NULL, NULL, TRUE, 0, NULL, NULL, &startup, &process))
    {
        WaitForSingleObject(process.hProcess, INFINITE);
        GetExitCodeProcess(process.hProcess, &exit_code);
        CloseHandle(process.hThread);
        CloseHandle(process.hProcess);
    }
    else
        ERR("unable to start System VM command %s, error %lu\n",
            debugstr_a(command), GetLastError());

    state->flags &= ~WATER_WIN386_FLAG_ACTIVE;
    state->active_vms = 0;

    SetEnvironmentVariableA(WATER_WIN386_VM_ENV, NULL);
    SetEnvironmentVariableA(WATER_WIN386_SESSION_ENV, NULL);
    if (old_kernel_len && old_kernel_len < ARRAY_SIZE(old_kernel))
        SetEnvironmentVariableA(WATER_WIN16_KERNEL_ENV, old_kernel);
    else
        SetEnvironmentVariableA(WATER_WIN16_KERNEL_ENV, NULL);

    UnmapViewOfFile(state);
    CloseHandle(mapping);
    HeapFree(GetProcessHeap(), 0, command);
    return exit_code;
}

static uint32_t image_u32(const unsigned char *bytes)
{
    return (uint32_t)bytes[0] | (uint32_t)bytes[1] << 8 |
           (uint32_t)bytes[2] << 16 | (uint32_t)bytes[3] << 24;
}

/* Only the file-admission stage. A valid header does not imply the image
 * can be relocated or initialized by Water's VMM.
 */
static const char *inspect_driver_header(FILE *file)
{
    unsigned char mz[64], le[0xac];
    uint32_t offset, objects, count, flags, type;
    uint64_t remaining;
    long size;

    if (fseek(file, 0, SEEK_END) || (size = ftell(file)) < 0 ||
        fseek(file, 0, SEEK_SET))
        return "cannot determine image size";
    if (fread(mz, 1, sizeof(mz), file) != sizeof(mz) ||
        mz[0] != 'M' || mz[1] != 'Z')
        return "expected a complete MZ header";

    offset = image_u32(mz + 0x3c);
    if (offset < sizeof(mz) || offset > (uint64_t)size)
        return "LE header offset outside image";
    remaining = (uint64_t)size - offset;
    if (remaining < sizeof(le))
        return "truncated LE header";
    if (fseek(file, (long)offset, SEEK_SET) ||
        fread(le, 1, sizeof(le), file) != sizeof(le))
        return "cannot read LE header";

    if (le[0] != 'L' || le[1] != 'E')
        return "not an LE image";
    if (le[2] || le[3] || image_u32(le + 4))
        return "unsupported LE byte order or format level";
    if (le[0x0a] != 4 || le[0x0b])
        return "not a Windows VxD image";
    flags = image_u32(le + 0x10);
    type = flags & 0x00038000;
    /* Windows 3.x, static VxD, or dynamic VxD LE module flags. */
    if (type != 0x00028000 && type != 0x00038000 &&
        !(type == 0x00008000 && (flags & 0x20)))
        return "not a VxD module type";

    objects = image_u32(le + 0x40);
    count = image_u32(le + 0x44);
    if (!count || objects < sizeof(le) || objects > remaining ||
        count > (remaining - objects) / 24)
        return "invalid LE object table";

    return NULL;
}

static int check_driver_image(const char *path)
{
    FILE *file = fopen(path, "rb");
    const char *error;

    if (!file)
    {
        fprintf(stderr, "win386: cannot open driver image: %s\n", path);
        return 1;
    }
    error = inspect_driver_header(file);
    fclose(file);
    if (error)
    {
        fprintf(stderr, "win386: %s: %s\n", path, error);
        return 1;
    }
    printf("Windows VxD header accepted; driver not loaded: %s\n", path);
    return 0;
}

static void usage(void)
{
    printf("Water Windows/386 enhanced-mode host\n\n"
           "win386.exe --system-vm [--version 3.0|3.1] [--workgroups 3.1|3.11]\n"
           "           [--dos-family msdos|pcdos] [--dos-version x.y] [--no-network]\n"
           "           command [args...]\n"
           "win386.exe --dos-vm command [args...]\n"
           "win386.exe --status\n"
           "win386.exe --check-driver path\n");
}

int main(int argc, char **argv)
{
    WORD version = WATER_WIN386_VERSION_30;
    WORD dos_version = 0;
    BYTE dos_family = WATER_WIN386_DOS_FAMILY_MSDOS;
    DWORD product_flags = 0;
    BOOL version_explicit = FALSE, dos_version_explicit = FALSE;
    BOOL no_network = FALSE;
    int arg = 1;

    if (argc == 2 && !strcmp(argv[1], "--status")) return show_status();
    if (argc == 3 && !strcmp(argv[1], "--check-driver"))
        return check_driver_image(argv[2]);

    if (argc >= 3 && !strcmp(argv[1], "--dos-vm"))
        return run_dos_vm(argv + 2);

    if (argc < 3 || strcmp(argv[arg++], "--system-vm"))
    {
        usage();
        return 1;
    }

    while (arg < argc)
    {
        if (!strcmp(argv[arg], "--version"))
        {
            if (arg + 1 >= argc || !parse_version(argv[arg + 1], &version))
            {
                fprintf(stderr, "win386: unsupported enhanced-mode version\n");
                return 1;
            }
            version_explicit = TRUE;
            arg += 2;
            continue;
        }

        if (!strcmp(argv[arg], "--workgroups"))
        {
            DWORD flags;

            if (arg + 1 >= argc || !parse_workgroups(argv[arg + 1], &flags))
            {
                fprintf(stderr, "win386: unsupported Windows for Workgroups version\n");
                return 1;
            }
            if (version_explicit && version != WATER_WIN386_VERSION_31)
            {
                fprintf(stderr, "win386: Windows for Workgroups requires the Windows 3.1 kernel line\n");
                return 1;
            }
            version = WATER_WIN386_VERSION_31;
            product_flags = flags;
            arg += 2;
            continue;
        }

        if (!strcmp(argv[arg], "--no-network"))
        {
            no_network = TRUE;
            arg++;
            continue;
        }

        if (!strcmp(argv[arg], "--dos-family"))
        {
            if (arg + 1 >= argc || !parse_dos_family(argv[arg + 1], &dos_family))
            {
                fprintf(stderr, "win386: unsupported DOS family\n");
                return 1;
            }
            arg += 2;
            continue;
        }

        if (!strcmp(argv[arg], "--dos-version"))
        {
            if (arg + 1 >= argc || !parse_dos_version(argv[arg + 1], &dos_version))
            {
                fprintf(stderr, "win386: invalid DOS version\n");
                return 1;
            }
            dos_version_explicit = TRUE;
            arg += 2;
            continue;
        }
        break;
    }

    if ((product_flags & WATER_WIN386_FLAG_WORKGROUPS) &&
        version != WATER_WIN386_VERSION_31)
    {
        fprintf(stderr, "win386: Windows for Workgroups requires the Windows 3.1 kernel line\n");
        return 1;
    }

    if (no_network)
    {
        if (!(product_flags & WATER_WIN386_FLAG_WFW311))
        {
            fprintf(stderr, "win386: --no-network requires --workgroups 3.11\n");
            return 1;
        }
        product_flags |= WATER_WIN386_FLAG_NO_NETWORK;
    }

    if (!dos_version_explicit)
        dos_version = (version == WATER_WIN386_VERSION_30) ?
                      WATER_WIN386_DOS_50 : WATER_WIN386_DOS_622;

    if (arg >= argc)
    {
        usage();
        return 1;
    }

    return run_system_vm(version, dos_version, dos_family, product_flags, argv + arg);
}
