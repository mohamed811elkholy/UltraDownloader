$ErrorActionPreference='Stop'
$python=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
& $python -m pip install --index-url https://pypi.org/simple --upgrade --upgrade-strategy eager PySide6-Essentials pyinstaller 'yt-dlp[default]' gallery-dl google-auth-oauthlib requests pillow
if($LASTEXITCODE){throw 'Python update failed'}
& $python -m pip check
if($LASTEXITCODE){throw 'Dependency conflict'}
& "$PSScriptRoot\bin\yt-dlp.exe" --ignore-config -U
