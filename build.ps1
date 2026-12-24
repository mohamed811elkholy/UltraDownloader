$ErrorActionPreference = 'Stop'
$python = ".venv\Scripts\python.exe"

function Assert-LastExitCode {
    param([string]$Step)
    if ($LASTEXITCODE -ne 0) {
        throw "$Step failed with exit code $LASTEXITCODE"
    }
}

if (-not (Test-Path -LiteralPath $python)) {
    throw "Python virtual environment not found: $python"
}

# Remove previous release artifacts first so a failed build cannot be
# mistaken for a fresh one.
Remove-Item -LiteralPath 'Portable.zip', 'Setup.exe' -Force -ErrorAction SilentlyContinue

& $python icon.py
Assert-LastExitCode 'icon.py'

# requirements.txt is the pinned source of truth. Never rewrite it during a
# build; only verify that the installed environment is internally consistent.
& $python -m pip check
Assert-LastExitCode 'pip check'

& $python -m PyInstaller -y -w --collect-submodules gallery_dl --name 'Ultra Downloader' --icon ultra.ico --add-data 'ultra.ico;.' --add-data 'fonts;fonts' --add-data 'bin;bin' --exclude-module yt_dlp main.py *> build.log
if ($LASTEXITCODE -ne 0) {
    if (Test-Path -LiteralPath 'build.log') { Get-Content build.log -Tail 15 }
    throw "PyInstaller failed with exit code $LASTEXITCODE"
}
if (-not (Test-Path -LiteralPath 'dist\Ultra Downloader\Ultra Downloader.exe')) {
    throw 'PyInstaller did not produce dist\Ultra Downloader\Ultra Downloader.exe'
}

& $python -c "import shutil;shutil.make_archive('Portable','zip','dist/Ultra Downloader')"
Assert-LastExitCode 'Portable.zip archive'
if (-not (Test-Path -LiteralPath 'Portable.zip')) {
    throw 'Portable.zip was not created'
}

& C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /target:winexe /platform:x64 /win32icon:ultra.ico /resource:Portable.zip,portable.zip /r:Microsoft.CSharp.dll /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll Setup.cs
Assert-LastExitCode 'Setup.exe compiler'
if (-not (Test-Path -LiteralPath 'Setup.exe')) {
    throw 'Setup.exe was not created'
}

Get-Item Portable.zip, Setup.exe
