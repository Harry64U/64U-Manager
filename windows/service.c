// SPDX-License-Identifier: CC0-1.0
// Windows SCM adapter for the shared Python server. Closing its input pipe
// requests orderly shutdown and leaves in-flight requests time to finish.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <wchar.h>

#define NAME L"64UManager"
#define CAPACITY 32768

static SERVICE_STATUS_HANDLE status_handle;
static HANDLE stop_event;
static DWORD checkpoint;
static WCHAR directory[CAPACITY], program[CAPACITY], command[CAPACITY], state[CAPACITY];

static void report(DWORD status, DWORD error)
{
    BOOL pending = status == SERVICE_START_PENDING || status == SERVICE_STOP_PENDING;
    SERVICE_STATUS value = {
        SERVICE_WIN32_OWN_PROCESS, status,
        status == SERVICE_RUNNING ? SERVICE_ACCEPT_STOP | SERVICE_ACCEPT_SHUTDOWN : 0,
        error ? ERROR_SERVICE_SPECIFIC_ERROR : NO_ERROR, error,
        pending ? ++checkpoint : 0, pending ? 5000 : 0
    };
    SetServiceStatus(status_handle, &value);
}

static DWORD WINAPI control(DWORD code, DWORD event, LPVOID data, LPVOID context)
{
    if (code == SERVICE_CONTROL_STOP || code == SERVICE_CONTROL_SHUTDOWN) {
        SetEvent(stop_event);
        return NO_ERROR;
    }
    return code == SERVICE_CONTROL_INTERROGATE ? NO_ERROR : ERROR_CALL_NOT_IMPLEMENTED;
}

static BOOL paths(void)
{
    DWORD length = GetModuleFileNameW(NULL, directory, CAPACITY);
    DWORD state_length = GetEnvironmentVariableW(L"ProgramData", state, CAPACITY);
    if (!length || 2 * length + 128 >= CAPACITY || !state_length || state_length + 32 >= CAPACITY)
        return FALSE;
    WCHAR *tail = wcsrchr(directory, L'\\');
    if (!tail)
        return FALSE;
    tail[1] = L'\0';
    lstrcpyW(program, directory);
    lstrcatW(program, L"runtime\\python.exe");
    lstrcpyW(command, L"\"");
    lstrcatW(command, program);
    lstrcatW(command, L"\" -B \"");
    lstrcatW(command, directory);
    lstrcatW(command, L"Development\\server.py\" --service-stdin");
    lstrcatW(state, L"\\64U-Manager");
    return SetEnvironmentVariableW(L"C64U_MANAGER_SERVICE_STATE", state);
}

static void WINAPI service_main(DWORD argc, LPWSTR *argv)
{
    SECURITY_ATTRIBUTES inheritable = {sizeof inheritable, NULL, TRUE};
    STARTUPINFOW startup = {0};
    PROCESS_INFORMATION child = {0};
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION job_limits = {0};
    HANDLE child_input = NULL, input = NULL, output = NULL, child_output = NULL;
    HANDLE null = INVALID_HANDLE_VALUE, job = NULL;
    DWORD error = ERROR_SERVICE_NOT_ACTIVE;

    stop_event = CreateEventW(NULL, TRUE, FALSE, NULL);
    if (!stop_event)
        return;
    status_handle = RegisterServiceCtrlHandlerExW(NAME, control, NULL);
    if (!status_handle) {
        CloseHandle(stop_event);
        return;
    }
    report(SERVICE_START_PENDING, 0);
    if (!paths())
        goto done;
    job = CreateJobObjectW(NULL, NULL);
    job_limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    if (!job || !SetInformationJobObject(job, JobObjectExtendedLimitInformation, &job_limits, sizeof job_limits) ||
        !CreatePipe(&child_input, &input, &inheritable, 0) ||
        !CreatePipe(&output, &child_output, &inheritable, 0) ||
        !SetHandleInformation(input, HANDLE_FLAG_INHERIT, 0) ||
        !SetHandleInformation(output, HANDLE_FLAG_INHERIT, 0))
        goto done;
    null = CreateFileW(L"NUL", GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE,
                       &inheritable, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (null == INVALID_HANDLE_VALUE)
        goto done;

    startup.cb = sizeof startup;
    startup.dwFlags = STARTF_USESTDHANDLES;
    startup.hStdInput = child_input;
    startup.hStdOutput = child_output;
    startup.hStdError = null;
    if (!CreateProcessW(program, command, NULL, NULL, TRUE, CREATE_NO_WINDOW | CREATE_SUSPENDED,
                        NULL, directory, &startup, &child)) {
        error = GetLastError();
        goto done;
    }
    if (!AssignProcessToJobObject(job, child.hProcess) || ResumeThread(child.hThread) == (DWORD)-1) {
        error = GetLastError();
        // The child is still suspended and has not touched any data.
        TerminateProcess(child.hProcess, error);
        WaitForSingleObject(child.hProcess, INFINITE);
        goto done;
    }
    CloseHandle(child_input);
    child_input = NULL;
    CloseHandle(child_output);
    child_output = NULL;

    BOOL ready = FALSE, stopping = FALSE;
    ULONGLONG start = GetTickCount64(), next_report = start + 1000;
    HANDLE events[] = {child.hProcess, stop_event};
    while (TRUE) {
        DWORD result = WaitForMultipleObjects(stopping ? 1 : 2, events, FALSE, 250);
        if (result == WAIT_OBJECT_0)
            break;
        ULONGLONG now = GetTickCount64();
        DWORD bytes = 0, consumed;
        char buffer[256];
        if (PeekNamedPipe(output, NULL, 0, NULL, &bytes, NULL) && bytes) {
            ReadFile(output, buffer, bytes < sizeof buffer ? bytes : sizeof buffer, &consumed, NULL);
            if (!ready && !stopping) {
                ready = TRUE;
                report(SERVICE_RUNNING, 0);
            }
        }
        if (!stopping && (result == WAIT_OBJECT_0 + 1 || (!ready && now - start > 30000))) {
            stopping = TRUE;
            CloseHandle(input);
            input = NULL;
            report(SERVICE_STOP_PENDING, 0);
        }
        if ((!ready || stopping) && now >= next_report) {
            report(stopping ? SERVICE_STOP_PENDING : SERVICE_START_PENDING, 0);
            next_report = now + 1000;
        }
    }
    if (!GetExitCodeProcess(child.hProcess, &error) || (!ready && !error))
        error = ERROR_SERVICE_NOT_ACTIVE;
    else if (!stopping && !error)
        error = ERROR_PROCESS_ABORTED;

done:
    if (input) CloseHandle(input);
    if (output) CloseHandle(output);
    if (child_input) CloseHandle(child_input);
    if (child_output) CloseHandle(child_output);
    if (null != INVALID_HANDLE_VALUE) CloseHandle(null);
    if (child.hThread) CloseHandle(child.hThread);
    if (child.hProcess) CloseHandle(child.hProcess);
    if (job) CloseHandle(job);
    report(SERVICE_STOPPED, error);
    CloseHandle(stop_event);
}

int WINAPI WinMain(HINSTANCE instance, HINSTANCE previous, LPSTR arguments, int show)
{
    SERVICE_TABLE_ENTRYW services[] = {{NAME, service_main}, {NULL, NULL}};
    return StartServiceCtrlDispatcherW(services) ? 0 : 1;
}
