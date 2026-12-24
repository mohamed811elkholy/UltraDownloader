Add-Type -AssemblyName System.IO.Compression
$asm=[Reflection.Assembly]::LoadFile("$pwd\Setup.exe")
$stream=$asm.GetManifestResourceStream("portable.zip")
$zip=[System.IO.Compression.ZipArchive]::new($stream)
$sha=[Security.Cryptography.SHA256]::Create()
foreach($item in $zip.Entries){
 if(!$item.Name){continue}
 $inside=$item.Open()
 $hash=[BitConverter]::ToString($sha.ComputeHash($inside)).Replace('-','')
 $inside.Dispose()
 $src=Join-Path "$pwd\dist\Ultra Downloader" $item.FullName
 if((Get-FileHash -LiteralPath $src).Hash -ne $hash){throw $src}
}
"Verified entries: $($zip.Entries.Count)"
$zip.Dispose()
$stream.Dispose()
Get-FileHash Setup.exe,Portable.zip | Format-List | Out-File checksums.txt
