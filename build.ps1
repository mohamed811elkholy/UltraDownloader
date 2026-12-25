$ErrorActionPreference = 'Stop'
$python = ".venv\Scripts\python.exe"

# Run a native tool and fail only on a non-zero exit code.
# Windows PowerShell 5.1 treats anything a native command writes to stderr
# as an error record, and with $ErrorActionPreference = 'Stop' that aborts
# the script even when the tool succeeded (PyInstaller logs INFO to stderr).
# So native steps run with 'Continue' and are judged by $LASTEXITCODE alone;
# stderr output still reaches the console/log, it just cannot kill the build.
function Invoke-CheckedNative {
    param(
        [string]$Step,
        [scriptblock]$Command,
        [scriptblock]$OnFailure
    )
    $previousPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        & $Command
        $exitCode = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $previousPreference
    }
    if ($exitCode -ne 0) {
        if ($OnFailure) { & $OnFailure }
        throw "$Step failed with exit code $exitCode"
    }
}

if (-not (Test-Path -LiteralPath $python)) {
    throw "Python virtual environment not found: $python"
}

# Remove previous release artifacts first so a failed build cannot be
# mistaken for a fresh one.
Remove-Item -LiteralPath 'Portable.zip', 'Setup.exe' -Force -ErrorAction SilentlyContinue

# The bundled tools are not in git, so verify them before building: a
# missing ffmpeg/deno or a yt-dlp build without curl_cffi impersonation
# would otherwise ship silently and fail only on the user's machine.
foreach ($tool in 'yt-dlp.exe', 'ffmpeg.exe', 'ffprobe.exe', 'deno.exe') {
    if (-not (Test-Path -LiteralPath (Join-Path 'bin' $tool))) {
        throw "Missing bin\$tool - restore the bin folder before building"
    }
}
$ytVersion = & 'bin\yt-dlp.exe' --ignore-config --version
if ($LASTEXITCODE -ne 0) { throw 'bin\yt-dlp.exe --version failed' }
$targets = & 'bin\yt-dlp.exe' --ignore-config --list-impersonate-targets | Out-String
if ($LASTEXITCODE -ne 0 -or $targets -notmatch 'Chrome' -or $targets -match 'Chrome[^\r\n]*unavailable') {
    throw 'bin\yt-dlp.exe has no available Chrome impersonation target (curl_cffi missing). Replace it with the official standalone yt-dlp.exe release.'
}
Write-Host "Bundled yt-dlp $ytVersion with Chrome impersonation available"

Invoke-CheckedNative 'icon.py' { & $python icon.py }

# requirements.txt is the pinned source of truth. Never rewrite it during a
# build; only verify that the installed environment is internally consistent.
Invoke-CheckedNative 'pip check' { & $python -m pip check }

Invoke-CheckedNative 'PyInstaller' {
    & $python -m PyInstaller --clean -y -w --collect-submodules gallery_dl --name 'Ultra Downloader' --icon ultra.ico --add-data 'ultra.ico;.' --add-data 'fonts;fonts' --add-data 'assets;assets' --add-data 'bin;bin' --exclude-module yt_dlp main.py *> build.log
} -OnFailure {
    if (Test-Path -LiteralPath 'build.log') { Get-Content build.log -Tail 15 }
}
if (-not (Test-Path -LiteralPath 'dist\Ultra Downloader\Ultra Downloader.exe')) {
    throw 'PyInstaller did not produce dist\Ultra Downloader\Ultra Downloader.exe'
}

Invoke-CheckedNative 'Portable.zip archive' {
    & $python -c "import shutil;shutil.make_archive('Portable','zip','dist/Ultra Downloader')"
}
if (-not (Test-Path -LiteralPath 'Portable.zip')) {
    throw 'Portable.zip was not created'
}

Invoke-CheckedNative 'Setup.exe compiler' {
    & C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /target:winexe /platform:x64 /win32icon:ultra.ico /resource:Portable.zip,portable.zip /r:Microsoft.CSharp.dll /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll Setup.cs
}
if (-not (Test-Path -LiteralPath 'Setup.exe')) {
    throw 'Setup.exe was not created'
}

Get-Item Portable.zip, Setup.exe
