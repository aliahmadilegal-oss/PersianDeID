/* A fixed-command, Unicode, per-user launcher. No shell, PATH or argument forwarding. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <wchar.h>
#include <strsafe.h>

static int fail(BOOL check) {
    if (!check)
        MessageBoxW(NULL, L"PersianDeID Studio could not start. Reinstall the complete package.",
                    L"PersianDeID Studio", MB_OK | MB_ICONERROR);
    return 1;
}

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR args, int show) {
    WCHAR base[4096], python[4096], command[8192];
    BOOL check = wcscmp(args, L"--self-test") == 0;
    DWORD length = GetModuleFileNameW(NULL, base, ARRAYSIZE(base));
    if (!length || length >= ARRAYSIZE(base)) return fail(check);
    WCHAR *slash = wcsrchr(base, L'\\');
    if (!slash) return fail(check);
    *slash = L'\0';
    if (FAILED(StringCchPrintfW(python, ARRAYSIZE(python), L"%s\\runtime\\pythonw.exe", base)) ||
        FAILED(StringCchPrintfW(command, ARRAYSIZE(command), L"\"%s\" -I -B -X utf8 -m %s", python,
                check ? L"persiandeid.studio.smoke" : L"persiandeid --window"))) return fail(check);
    HANDLE lock = NULL;
    if (!check) {
        lock = CreateMutexW(NULL, FALSE, L"Local\\PersianDeID.Studio.Maintenance");
        if (!lock || GetLastError() == ERROR_ALREADY_EXISTS) {
            MessageBoxW(NULL, L"PersianDeID Studio or its installer is already open.",
                        L"PersianDeID Studio", MB_OK | MB_ICONINFORMATION);
            if (lock) CloseHandle(lock);
            return 2;
        }
    }
    STARTUPINFOW startup = {0};
    PROCESS_INFORMATION process = {0};
    startup.cb = sizeof(startup);
    if (!CreateProcessW(python, command, NULL, NULL, FALSE, CREATE_NO_WINDOW,
                        NULL, base, &startup, &process)) return fail(check);
    CloseHandle(process.hThread);
    DWORD code = 1;
    if (WaitForSingleObject(process.hProcess, INFINITE) == WAIT_OBJECT_0)
        GetExitCodeProcess(process.hProcess, &code);
    CloseHandle(process.hProcess);
    if (lock) CloseHandle(lock);
    return (int)code;
}
