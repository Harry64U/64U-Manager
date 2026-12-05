// SPDX-License-Identifier: CC0-1.0
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <wchar.h>

#define CAPACITY 32768
static WCHAR directory[CAPACITY], executable[CAPACITY], command[CAPACITY], path[CAPACITY];

static int fail(const WCHAR *message)
{
    MessageBoxW(NULL, message, L"64U Manager", MB_OK | MB_ICONERROR);
    return 1;
}

static BOOL runtime_ready(void)
{
    const WCHAR *files[] = {
        L"pythonw.exe", L"python313.dll", L"python313.zip", L"python313._pth",
        L"vcruntime140.dll", L"vcruntime140_1.dll", L"LICENSE.txt"
    };
    for (unsigned int index = 0; index < sizeof files / sizeof files[0]; ++index) {
        lstrcpyW(path, directory);
        lstrcatW(path, L"runtime\\");
        lstrcatW(path, files[index]);
        DWORD attributes = GetFileAttributesW(path);
        if (attributes == INVALID_FILE_ATTRIBUTES || (attributes & FILE_ATTRIBUTE_DIRECTORY))
            return FALSE;
    }
    return TRUE;
}

#ifndef STOP_LAUNCHER
static DWORD setup_runtime(void)
{
    WCHAR powershell[MAX_PATH + 64];
    UINT length = GetSystemDirectoryW(powershell, MAX_PATH);
    if (!length || length >= MAX_PATH)
        return 1;
    lstrcatW(powershell, L"\\WindowsPowerShell\\v1.0\\powershell.exe");

    // Execution policy here is process-scoped. Administrator Group Policy still applies.
    lstrcpyW(command, L"\"");
    lstrcatW(command, powershell);
    lstrcatW(command, L"\" -NoProfile -NoLogo -NonInteractive -STA -ExecutionPolicy Bypass -File \"");
    lstrcatW(command, directory);
    lstrcatW(command, L"windows\\setup-runtime.ps1\"");

    STARTUPINFOW startup = {0};
    PROCESS_INFORMATION process;
    startup.cb = sizeof startup;
    if (!CreateProcessW(powershell, command, NULL, NULL, FALSE, CREATE_NO_WINDOW,
                        NULL, directory, &startup, &process))
        return 1;
    CloseHandle(process.hThread);
    DWORD result = 1;
    if (WaitForSingleObject(process.hProcess, INFINITE) == WAIT_OBJECT_0)
        GetExitCodeProcess(process.hProcess, &result);
    CloseHandle(process.hProcess);
    return result;
}
#endif

int WINAPI WinMain(HINSTANCE instance, HINSTANCE previous, LPSTR arguments, int show)
{
    DWORD length = GetModuleFileNameW(NULL, directory, CAPACITY);
    if (!length || 2 * length + MAX_PATH + 256 >= CAPACITY)
        return fail(L"Could not locate the application. Extract the entire ZIP to a writable folder.");
    WCHAR *tail = wcsrchr(directory, L'\\');
    if (!tail)
        return fail(L"Could not locate the application folder.");
    tail[1] = L'\0';

    if (!runtime_ready()) {
#ifdef STOP_LAUNCHER
        MessageBoxW(NULL, L"No complete portable runtime was found for this copy.",
                    L"64U Manager", MB_OK | MB_ICONINFORMATION);
        return 0;
#else
        DWORD status = setup_runtime();
        if (status == 2)
            return 0; // Cancelled or already reported by Setup.
        if (status != 0 || !runtime_ready())
            return fail(L"Portable Python setup could not start or complete. Check that Windows PowerShell is available and allowed, and that you extracted the entire ZIP.");
#endif
    }

    lstrcpyW(executable, directory);
    lstrcatW(executable, L"runtime\\pythonw.exe");
    lstrcpyW(command, L"\"");
    lstrcatW(command, executable);
    lstrcatW(command, L"\" -B \"");
    lstrcatW(command, directory);
    lstrcatW(command, L"Development\\windows_portable.py\"");
#ifdef STOP_LAUNCHER
    lstrcatW(command, L" --stop");
#endif
    STARTUPINFOW startup = {0};
    PROCESS_INFORMATION process;
    startup.cb = sizeof startup;
    if (!CreateProcessW(executable, command, NULL, NULL, FALSE, 0, NULL,
                        directory, &startup, &process))
        return fail(L"Could not start the portable Python runtime. Check that the runtime folder is intact.");
    CloseHandle(process.hThread);
    CloseHandle(process.hProcess);
    return 0;
}
