# SPDX-License-Identifier: CC0-1.0
param(
    [Parameter(Mandatory=$true)][string]$Target,
    [switch]$Uninstall
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms

$name = '64UManager'
$target = [IO.Path]::GetFullPath($Target).TrimEnd('\')
$state = Join-Path $env:ProgramData '64U-Manager'
$servicePath = Join-Path $target '64UManagerService.exe'
$marker = Join-Path $target 'windows\install-service.ps1'
$env:C64U_MANAGER_SERVICE_STATE = $state
$sc = Join-Path $env:SystemRoot 'System32\sc.exe'

function Run-Sc {
    & $sc @args | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Service configuration failed (sc.exe exit $LASTEXITCODE)." }
}

function Stop-Backend {
    $controller = Get-Service -Name $name
    if ($controller.Status -ne 'Stopped') {
        if ($controller.Status -ne 'StopPending') { $controller.Stop() }
        $controller.WaitForStatus('Stopped', [TimeSpan]::FromMinutes(5))
    }
}

function Set-DirectoryAcl([string]$path, [string]$access) {
    & (Join-Path $env:SystemRoot 'System32\icacls.exe') $path '/inheritance:r' '/grant:r' `
        '*S-1-5-18:(OI)(CI)(F)' '*S-1-5-32-544:(OI)(CI)(F)' "*S-1-5-19:(OI)(CI)($access)" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Could not set service permissions on $path." }
    if ($access -eq 'RX') {
        & (Join-Path $env:SystemRoot 'System32\icacls.exe') $path '/grant:r' '*S-1-5-32-545:(OI)(CI)(RX)' | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Could not set application read permissions on $path." }
    }
}

function Test-Runtime([string]$directory) {
    foreach ($file in @('python.exe', 'python313.dll', 'python313.zip', 'python313._pth',
                        'vcruntime140.dll', 'vcruntime140_1.dll', 'LICENSE.txt')) {
        if (!(Test-Path -LiteralPath (Join-Path $directory $file) -PathType Leaf)) { return $false }
    }
    return $true
}

function Run-Python([string]$directory, [string]$operation) {
    $python = Join-Path $directory 'runtime\python.exe'
    $tool = Join-Path $directory 'Development\service_tools.py'
    $result = & $python -B $tool $operation 2>&1
    if ($LASTEXITCODE -ne 0) { throw ($result -join [Environment]::NewLine) }
    return $result
}

$lock = New-Object Threading.Mutex($false, 'Global\64UManager-Setup')
$locked = $false
try {
    try { $locked = $lock.WaitOne(0) }
    catch [Threading.AbandonedMutexException] { $locked = $true }
    if (!$locked) { throw 'Another 64U Manager setup or uninstaller is running.' }
    $driveRoot = [IO.Path]::GetPathRoot($target)
    if ($target -eq $driveRoot.TrimEnd('\')) {
        throw 'Choose a dedicated application folder, not the drive root.'
    }
    $drive = New-Object IO.DriveInfo($driveRoot)
    if ($drive.DriveType -ne 'Fixed' -or $drive.DriveFormat -ne 'NTFS') {
        throw 'Choose an installation directory on a fixed NTFS drive.'
    }
    $existing = Get-CimInstance -ClassName Win32_Service -Filter "Name='$name'"
    if ($existing -and ($existing.PathName.Trim('"') -ne $servicePath -or !(Test-Path -LiteralPath $marker))) {
        throw 'A service with this name already exists at a different location. Uninstall it from that location before changing the install directory.'
    }

    if ($Uninstall) {
        if (!(Test-Path -LiteralPath $marker -PathType Leaf)) { throw 'This directory is not a 64U Manager installation.' }
        if ($existing) {
            Stop-Backend
            Run-Sc delete $name
        }
        exit 0
    }

    $parent = Split-Path -Parent $target
    [void][IO.Directory]::CreateDirectory($parent)
    if (Test-Path -LiteralPath $target) {
        $item = Get-Item -LiteralPath $target
        if (!$item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'Choose a normal application directory.'
        }
        if (!$existing -and @(Get-ChildItem -LiteralPath $target -Force).Count -gt 0) {
            throw 'Choose an empty directory for the new installation.'
        }
    }

    $stage = Join-Path $parent ('.64u-manager-setup-' + [Guid]::NewGuid().ToString('N'))
    $backup = $stage + '.previous'
    $staged = $false
    $stopped = $false
    $newService = $false
    $success = $false
    try {
        [void][IO.Directory]::CreateDirectory($stage)
        Set-DirectoryAcl $stage 'RX'
        Get-ChildItem -LiteralPath (Split-Path -Parent $PSScriptRoot) -Force |
            ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination $stage -Recurse }
        $oldRuntime = Join-Path $target 'runtime'
        if ($existing -and (Test-Runtime $oldRuntime)) {
            Copy-Item -LiteralPath $oldRuntime -Destination $stage -Recurse
        } else {
            $setupScript = Join-Path $stage 'windows\setup-runtime.ps1'
            & (Join-Path $PSHOME 'powershell.exe') -NoProfile -NonInteractive -STA -ExecutionPolicy Bypass -File $setupScript
            if ($LASTEXITCODE -ne 0) { exit 2 }
        }
        [void][IO.Directory]::CreateDirectory($state)
        Set-DirectoryAcl $state 'M'
        if ($existing) {
            Stop-Backend
            $stopped = $true
        }
        Run-Python $stage 'check'
        if (Test-Path -LiteralPath $target) { [IO.Directory]::Move($target, $backup) }
        [IO.Directory]::Move($stage, $target)
        $staged = $true
        if (!$existing) {
            $result = Invoke-CimMethod -ClassName Win32_Service -MethodName Create -Arguments @{
                Name = $name
                DisplayName = '64U Manager'
                PathName = ('"' + $servicePath + '"')
                ServiceType = [byte]16
                ErrorControl = [byte]1
                StartMode = 'Automatic'
                DesktopInteract = $false
                StartName = 'NT AUTHORITY\LocalService'
            }
            if ($result.ReturnValue -ne 0) { throw "Service registration failed (Windows error $($result.ReturnValue))." }
            $newService = $true
        } else {
            Set-Service -Name $name -StartupType Automatic
        }
        Run-Sc failure $name 'reset=' '86400' 'actions=' 'restart/5000/restart/15000/restart/60000'
        Run-Sc failureflag $name 1
        Start-Service -Name $name
        $url = Run-Python $target 'ready'
        [IO.File]::WriteAllText((Join-Path $PSScriptRoot 'browser-url.txt'), $url)
        $success = $true
    } finally {
        if (!$success) {
            if ($newService -or ($staged -and $existing)) { Stop-Backend }
            if ($newService) { Run-Sc delete $name }
            if ($staged) { Remove-Item -LiteralPath $target -Force -Recurse }
            if (Test-Path -LiteralPath $backup) { [IO.Directory]::Move($backup, $target) }
            if ($stopped) { Start-Service -Name $name }
        } elseif (Test-Path -LiteralPath $backup) {
            Remove-Item -LiteralPath $backup -Force -Recurse
        }
        if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Force -Recurse }
    }
} catch {
    [void][Windows.Forms.MessageBox]::Show($_.Exception.Message, '64U Manager Setup', 'OK', 'Error')
    exit 1
}
finally {
    if ($locked) { $lock.ReleaseMutex() }
    $lock.Dispose()
}
