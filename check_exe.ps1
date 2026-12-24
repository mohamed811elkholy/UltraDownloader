$exe=Join-Path $pwd 'dist\Ultra Downloader\Ultra Downloader.exe'
$env:ULTRA_DATA=Join-Path $pwd ('exe-check-'+[guid]::NewGuid().ToString('N'))
$p=Start-Process -FilePath $exe -ArgumentList '--smoke','https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4' -PassThru
if (!$p.WaitForExit(175000)){throw 'Timeout'}
$result=Get-Content -LiteralPath "$env:ULTRA_DATA\result.json" -Raw | ConvertFrom-Json
if($result.state -ne 3){throw 'Smoke failed'}
$result
& 'dist\Ultra Downloader\_internal\bin\ffprobe.exe' -v error -show_entries stream=codec_name,height $result.file
if($LASTEXITCODE){throw 'Probe failed'}
$desktop=[Environment]::GetFolderPath('DesktopDirectory')
$linkPath=Join-Path $desktop 'Ultra Downloader.lnk'
if(!(Test-Path -LiteralPath $linkPath)){
 $link=(New-Object -ComObject WScript.Shell).CreateShortcut($linkPath)
 $link.TargetPath=$exe
 $link.WorkingDirectory=Split-Path $exe
 $link.Save()
}
Get-Item -LiteralPath $linkPath
