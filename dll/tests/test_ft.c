/* Offline test of the mod DLL: builds a fake sparse story000.rpf holding an original range (a bank, a
   subtitle block...) at its offset, reads it the way the game does (sync, positional, async) and compares
   with the expected range. Put the patches to test in <dll dir>\<dll name>\.
   Usage: test_ft <dll> <fake .rpf to create> <original range> <expected range> <offset> [gsw|fallback]
   gsw: the dll dir also holds a -gsw patch that restores the original bytes; fallback: it does not. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <winioctl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static BYTE *slurp(const char *p, DWORD *n) {
    HANDLE h = CreateFileA(p, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
    if (h == INVALID_HANDLE_VALUE) { printf("cannot open %s\n", p); exit(1); }
    *n = GetFileSize(h, NULL); BYTE *b = malloc(*n); DWORD g; ReadFile(h, b, *n, &g, NULL); CloseHandle(h); return b;
}
static BYTE pat(ULONGLONG a) { return (BYTE)((a * 2654435761u) >> 13); }
static int fails;
static void check(const char *what, const BYTE *got, ULONGLONG abs, DWORD n, ULONGLONG off, const BYTE *exp, DWORD explen) {
    for (DWORD i = 0; i < n; i++) {
        ULONGLONG a = abs + i; BYTE e;
        if (a >= off && a < off + explen) e = exp[a - off]; else e = pat(a);
        if (got[i] != e) { printf("  FAIL %s: byte %lu (abs 0x%llx) = %02x, expected %02x\n", what, i, a, got[i], e); fails++; return; }
    }
    printf("  ok   %s (%lu bytes)\n", what, n);
}

int main(int argc, char **argv) {
    if (argc < 6) return 2;
    ULONGLONG off = _strtoui64(argv[5], NULL, 0);
    DWORD on, nn; BYTE *orig = slurp(argv[3], &on), *exp = slurp(argv[4], &nn);
    /* sparse fake archive, known pattern around the bank */
    HANDLE f = CreateFileA(argv[2], GENERIC_READ | GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, 0, NULL);
    DWORD r; DeviceIoControl(f, FSCTL_SET_SPARSE, NULL, 0, NULL, 0, &r, NULL);
    ULONGLONG lo = off - (1 << 20), hi = off + on + (1 << 20);
    BYTE *chunk = malloc(1 << 20);
    for (ULONGLONG a = lo; a < hi; a += (1 << 20)) {
        for (DWORD i = 0; i < (1u << 20); i++) {
            ULONGLONG x = a + i; chunk[i] = (x >= off && x < off + on) ? orig[x - off] : pat(x);
        }
        LARGE_INTEGER p; p.QuadPart = (LONGLONG)a; SetFilePointerEx(f, p, NULL, FILE_BEGIN);
        DWORD w; WriteFile(f, chunk, 1 << 20, &w, NULL);
    }
    CloseHandle(f);

    if (!LoadLibraryA(argv[1])) { printf("LoadLibrary failed (%lu)\n", GetLastError()); return 1; }
    BYTE *buf = malloc(1 << 20);

    /* 1. sync handle, positional read (like Rust seek_read): 24576-byte header */
    HANDLE h = CreateFileA(argv[2], GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
    OVERLAPPED ov = {0}; DWORD got;
    ov.Offset = (DWORD)off; ov.OffsetHigh = (DWORD)(off >> 32);
    ReadFile(h, buf, 24576, &got, &ov); check("sync positional, header", buf, off, got, off, exp, nn);
    /* 2. read at the current position, block 0 */
    LARGE_INTEGER p; p.QuadPart = (LONGLONG)off + 0x500; SetFilePointerEx(h, p, NULL, FILE_BEGIN);
    ReadFile(h, buf, 524288, &got, NULL); check("sync current position, block 0", buf, off + 0x500, got, off, exp, nn);
    /* 3. every block, like the game */
    int okall = 1;
    for (int b = 0; b < 32; b++) {
        ULONGLONG a = off + 0x500 + (ULONGLONG)b * 0x80000;
        ov.Offset = (DWORD)a; ov.OffsetHigh = (DWORD)(a >> 32);
        ReadFile(h, buf, 524288, &got, &ov);
        int f0 = fails; check(b == 31 ? "block 31 (runs past the bank)" : "block", buf, a, got, off, exp, nn);
        if (fails != f0) okall = 0;
    }
    printf("  %s all 32 blocks\n", okall ? "ok  " : "FAIL");
    /* 4. straddling the start of the bank */
    ULONGLONG a = off - 4096; ov.Offset = (DWORD)a; ov.OffsetHigh = (DWORD)(a >> 32);
    ReadFile(h, buf, 8192, &got, &ov); check("straddling the start", buf, a, got, off, exp, nn);
    /* 5. outside the range */
    a = off - 65536; ov.Offset = (DWORD)a; ov.OffsetHigh = (DWORD)(a >> 32);
    ReadFile(h, buf, 4096, &got, &ov); check("outside the range (unchanged)", buf, a, got, off, exp, nn);
    CloseHandle(h);

    /* 6. async handle with an event */
    h = CreateFileA(argv[2], GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, FILE_FLAG_OVERLAPPED | FILE_FLAG_NO_BUFFERING, NULL);
    BYTE *al = VirtualAlloc(NULL, 1 << 20, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    OVERLAPPED ao = {0}; ao.hEvent = CreateEventA(NULL, FALSE, FALSE, NULL);   /* auto-reset: the tricky case */
    a = (off + 0x80000 * 3) & ~0xFFFull;   /* sector-aligned, required without buffering */
    ao.Offset = (DWORD)a; ao.OffsetHigh = (DWORD)(a >> 32);
    BOOL rr = ReadFile(h, al, 524288, NULL, &ao); DWORD e = GetLastError();
    GetOverlappedResult(h, &ao, &got, TRUE);
    printf("  (async: ReadFile=%d, %s)\n", rr, (!rr && e == ERROR_IO_PENDING) ? "pending" : "completed at once");
    check("async + auto-reset event", al, a, got, off, exp, nn);
    /* 7. async handle without an event (wait on the handle) */
    OVERLAPPED bo = {0}; a = off & ~0xFFFull; bo.Offset = (DWORD)a; bo.OffsetHigh = (DWORD)(a >> 32);
    rr = ReadFile(h, al, 524288, NULL, &bo); e = GetLastError();
    GetOverlappedResult(h, &bo, &got, TRUE);
    printf("  (async: ReadFile=%d, %s)\n", rr, (!rr && e == ERROR_IO_PENDING) ? "pending" : "completed at once");
    check("async without an event", al, a, got, off, exp, nn);
    CloseHandle(h);

    /* 8. menu switch: <dll dir>\..\bin\scripts\.data\<name with _>.json decides, polled about once a second */
    {
        char cfg[MAX_PATH]; strcpy(cfg, argv[1]);
        char *sl = strrchr(cfg, '\\'); char *nm = sl ? sl + 1 : cfg;
        char stem[MAX_PATH]; strcpy(stem, nm); char *dot = strrchr(stem, '.'); if (dot) *dot = 0;
        for (char *c = stem; *c; c++) if (*c == '-') *c = '_';
        if (sl) *sl = 0;
        char dir[MAX_PATH];
        snprintf(dir, sizeof dir, "%s\\..\\bin", cfg); CreateDirectoryA(dir, NULL);
        snprintf(dir, sizeof dir, "%s\\..\\bin\\scripts", cfg); CreateDirectoryA(dir, NULL);
        snprintf(dir, sizeof dir, "%s\\..\\bin\\scripts\\.data", cfg); CreateDirectoryA(dir, NULL);
        char file[MAX_PATH]; snprintf(file, sizeof file, "%s\\%s.json", dir, stem);
        static const char *body[] = { "{\"enabled\":false}", "{\"enabled\":true}", "{\"entries\":{\"enabled\": false}}", "garbage" };
        static const int want_patched[] = { 0, 1, 0, 1 };
        static const char *label[] = { "menu off: reads pass through", "menu on again: patched", "menu off, wrapped form: pass through", "garbled file: patched" };
        for (int i = 0; i < 4; i++) {
            HANDLE c = CreateFileA(file, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, 0, NULL);
            DWORD w; WriteFile(c, body[i], (DWORD)strlen(body[i]), &w, NULL); CloseHandle(c);
            Sleep(2500);
            h = CreateFileA(argv[2], GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
            ov.Offset = (DWORD)off; ov.OffsetHigh = (DWORD)(off >> 32);
            ReadFile(h, buf, 24576, &got, &ov);
            CloseHandle(h);
            check(label[i], buf, off, got, off, want_patched[i] ? exp : orig, want_patched[i] ? nn : on);
        }
        DeleteFileA(file);
    }

    /* 9. dialect: "dialect" in the same file picks the -gsw patch (original bytes here); without one, the default stays */
    if (argc > 6) {
        int gsw = strcmp(argv[6], "gsw") == 0;
        char cfg[MAX_PATH]; strcpy(cfg, argv[1]);
        char *sl = strrchr(cfg, '\\'); char *nm = sl ? sl + 1 : cfg;
        char stem[MAX_PATH]; strcpy(stem, nm); char *dot = strrchr(stem, '.'); if (dot) *dot = 0;
        for (char *c = stem; *c; c++) if (*c == '-') *c = '_';
        if (sl) *sl = 0;
        char dir[MAX_PATH];
        snprintf(dir, sizeof dir, "%s\\..\\bin", cfg); CreateDirectoryA(dir, NULL);
        snprintf(dir, sizeof dir, "%s\\..\\bin\\scripts", cfg); CreateDirectoryA(dir, NULL);
        snprintf(dir, sizeof dir, "%s\\..\\bin\\scripts\\.data", cfg); CreateDirectoryA(dir, NULL);
        char file[MAX_PATH]; snprintf(file, sizeof file, "%s\\%s.json", dir, stem);
        static const char *body[] = { "{\"enabled\":true,\"dialect\":\"mundart\"}", "{\"enabled\":true,\"dialect\":\"hochdeutsch\"}",
                                      "{\"entries\":{\"dialect\": \"Mundart\"}}", "{\"dialect\":\"klingon\"}", "{\"dialect\":\"mundart\"}" };
        static const int want_gsw[] = { 1, 0, 1, 0, 1 };
        static const char *label[] = { "dialect mundart", "dialect hochdeutsch again (live)", "dialect mundart, wrapped form",
                                       "unknown dialect: hochdeutsch", "dialect mundart once more" };
        for (int i = 0; i < 5; i++) {
            HANDLE c = CreateFileA(file, GENERIC_WRITE, 0, NULL, CREATE_ALWAYS, 0, NULL);
            DWORD w; WriteFile(c, body[i], (DWORD)strlen(body[i]), &w, NULL); CloseHandle(c);
            Sleep(2500);
            h = CreateFileA(argv[2], GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
            ov.Offset = (DWORD)off; ov.OffsetHigh = (DWORD)(off >> 32);
            ReadFile(h, buf, 24576, &got, &ov);
            CloseHandle(h);
            int orig_expected = gsw && want_gsw[i];      /* no -gsw patch: the default patch plays in every case */
            char l[128]; snprintf(l, sizeof l, "%s: %s", label[i], orig_expected ? "-gsw patch" : "default patch");
            check(l, buf, off, got, off, orig_expected ? orig : exp, orig_expected ? on : nn);
        }
        DeleteFileA(file);
    }

    printf(fails ? "\nRESULT: %d failure(s)\n" : "\nRESULT: all good\n", fails);
    return fails != 0;
}
