$python=".venv\Scripts\python.exe"
& $python icon.py
& $python -m pip freeze | Set-Content -Encoding ascii requirements.txt
& $python -m PyInstaller -y -w --collect-submodules gallery_dl --name 'Ultra Downloader' --icon ultra.ico --add-data 'ultra.ico;.' --add-data 'fonts;fonts' --add-data 'bin;bin' --exclude-module yt_dlp main.py *> build.log
if ($LASTEXITCODE) { Get-Content build.log -Tail 15; exit 1 }
& $python -c "import shutil;shutil.make_archive('Portable','zip','dist/Ultra Downloader')"
& C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe /nologo /target:winexe /platform:x64 /win32icon:ultra.ico /resource:Portable.zip,portable.zip /r:Microsoft.CSharp.dll /r:System.IO.Compression.dll /r:System.IO.Compression.FileSystem.dll Setup.cs
Get-Item Portable.zip,Setup.exe
