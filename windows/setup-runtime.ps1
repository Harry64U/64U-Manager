# SPDX-License-Identifier: CC0-1.0
# First-run setup for Windows PowerShell 5.1. All files stay beside the app.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem

$title = '64U Manager - Portable Python Setup'
$url = 'https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip'
$expectedHash = '9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38'
$expectedSize = 11441267
$root = Split-Path -Parent $PSScriptRoot
$runtime = Join-Path $root 'runtime'
$stage = $null
$lock = $null
$locked = $false

function Show-Terms([string]$terms) {
    $form = New-Object Windows.Forms.Form
    try {
        $form.Text = 'Portable Python Terms'
        $form.ClientSize = New-Object Drawing.Size(680, 460)
        $form.StartPosition = 'CenterScreen'
        $intro = New-Object Windows.Forms.Label
        $intro.Dock = 'Top'
        $intro.Height = 40
        $intro.Text = 'Review the terms from the verified Python download, including the Windows binary conditions. Select I Accept to install the runtime for your own use.'
        $text = New-Object Windows.Forms.TextBox
        $text.Dock = 'Fill'
        $text.Multiline = $true
        $text.ReadOnly = $true
        $text.ScrollBars = 'Vertical'
        $text.Text = $terms
        $actions = New-Object Windows.Forms.FlowLayoutPanel
        $actions.Dock = 'Bottom'
        $actions.Height = 36
        $actions.FlowDirection = 'RightToLeft'
        $cancel = New-Object Windows.Forms.Button
        $cancel.Text = 'Cancel'
        $cancel.DialogResult = 'Cancel'
        $accept = New-Object Windows.Forms.Button
        $accept.Text = 'I Accept'
        $accept.DialogResult = 'OK'
        $form.CancelButton = $cancel
        [void]$actions.Controls.Add($cancel)
        [void]$actions.Controls.Add($accept)
        [void]$form.Controls.Add($text)
        [void]$form.Controls.Add($actions)
        [void]$form.Controls.Add($intro)
        $form.ActiveControl = $cancel
        return $form.ShowDialog() -eq 'OK'
    } finally {
        $form.Dispose()
    }
}

function Save-RuntimeZip([string]$destination) {
    $form = New-Object Windows.Forms.Form
    $response = $null
    $inputStream = $null
    $output = $null
    try {
        $form.Text = $title
        $form.ClientSize = New-Object Drawing.Size(410, 75)
        $form.StartPosition = 'CenterScreen'
        $form.ControlBox = $false
        $label = New-Object Windows.Forms.Label
        $label.Dock = 'Top'
        $label.Height = 36
        $label.Text = 'Connecting to Python.org...'
        $bar = New-Object Windows.Forms.ProgressBar
        $bar.Dock = 'Bottom'
        $bar.Maximum = $expectedSize
        [void]$form.Controls.Add($label)
        [void]$form.Controls.Add($bar)
        $form.Show()
        $form.Refresh()

        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        $request = [Net.WebRequest]::Create($url)
        $request.AllowAutoRedirect = $false
        $request.Timeout = 30000
        $request.ReadWriteTimeout = 30000
        $response = $request.GetResponse()
        if ([int]$response.StatusCode -ne 200 -or
            ($response.ContentLength -ne -1 -and $response.ContentLength -ne $expectedSize)) {
            throw 'Python.org returned an unexpected response or download size.'
        }
        $inputStream = $response.GetResponseStream()
        $output = [IO.File]::Open($destination, 'CreateNew', 'Write', 'None')
        $buffer = New-Object byte[] 65536
        $received = 0
        while (($count = $inputStream.Read($buffer, 0, $buffer.Length)) -gt 0) {
            $received += $count
            if ($received -gt $expectedSize) { throw 'The download exceeded the expected size.' }
            $output.Write($buffer, 0, $count)
            $label.Text = 'Downloading from Python.org... {0}%' -f [Math]::Floor(100 * $received / $expectedSize)
            $bar.Value = $received
            [Windows.Forms.Application]::DoEvents()
        }
        if ($received -ne $expectedSize) { throw 'The Python download was incomplete.' }
    } finally {
        if ($output) { $output.Dispose() }
        if ($inputStream) { $inputStream.Dispose() }
        if ($response) { $response.Dispose() }
        $form.Dispose()
    }
}

try {
    # Coordinate setup per installation, including simultaneous double-clicks.
    $identity = $root.ToUpperInvariant()
    $hasher = [Security.Cryptography.SHA256]::Create()
    try {
        $key = [BitConverter]::ToString($hasher.ComputeHash([Text.Encoding]::UTF8.GetBytes($identity)))
    } finally {
        $hasher.Dispose()
    }
    $lock = New-Object Threading.Mutex($false, "Local\64UManager-Setup-$key")
    try { $locked = $lock.WaitOne(0) }
    catch [Threading.AbandonedMutexException] { $locked = $true }
    if (!$locked) { throw 'Another runtime setup is already running.' }

    if (Test-Path -LiteralPath $runtime) {
        throw 'A runtime folder already exists. If setup was interrupted or files are missing, move that folder out of the application folder and launch again.'
    }
    $consent = [Windows.Forms.MessageBox]::Show(
        'Download portable Python 3.13.17 (x64) from Python.org and seven verified packages from PyPI for SFTP and password encryption? Setup needs internet access even for upgrades. No files from your previous runtime will be reused.',
        $title, 'OKCancel', 'Question')
    if ($consent -ne 'OK') { exit 1602 }

    $stage = Join-Path $root ('.runtime-setup-' + [Guid]::NewGuid().ToString('N'))
    [void][IO.Directory]::CreateDirectory($stage)
    $zip = Join-Path $stage 'python.zip'
    Save-RuntimeZip $zip
    if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $expectedHash) {
        throw 'The Python download failed SHA-256 verification. No runtime was installed.'
    }

    $archive = [IO.Compression.ZipFile]::OpenRead($zip)
    try {
        $entry = $archive.GetEntry('LICENSE.txt')
        if (!$entry) { throw 'The verified archive did not contain the upstream license.' }
        $reader = New-Object IO.StreamReader($entry.Open())
        try { $terms = $reader.ReadToEnd() }
        finally { $reader.Dispose() }
    } finally {
        $archive.Dispose()
    }
    if (!(Show-Terms $terms)) { exit 1602 }

    $extracted = Join-Path $stage 'runtime'
    [IO.Compression.ZipFile]::ExtractToDirectory($zip, $extracted)
    $paths = "python313.zip`r`n.`r`nvendor`r`n..\Development`r`n"
    [IO.File]::WriteAllText((Join-Path $extracted 'python313._pth'), $paths, [Text.Encoding]::ASCII)
    [IO.Directory]::Move($extracted, $runtime)
    $python = Join-Path $runtime 'python.exe'
    $verify = Join-Path $PSScriptRoot 'verify-runtime.py'
    & $python -I -B $verify --install
    if ($LASTEXITCODE -ne 0) { throw 'The secure packages could not be downloaded or verified. Check internet access and certificate trust. Your previous installation is unchanged.' }
    & $python -I -B $verify --verify
    if ($LASTEXITCODE -ne 0) { throw 'The new runtime failed its SSH or password vault checks. Your previous installation is unchanged.' }
    exit 0
} catch {
    [void][Windows.Forms.MessageBox]::Show($_.Exception.Message, 'Installation Failed', 'OK', 'Error')
    exit 1
} finally {
    if ($stage) { Remove-Item -LiteralPath $stage -Recurse -Force -ErrorAction SilentlyContinue }
    if ($locked) { $lock.ReleaseMutex() }
    if ($lock) { $lock.Dispose() }
}
