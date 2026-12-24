from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
root=Path('dist/Ultra Downloader')
with ZipFile('UltraDownloader-x64.zip','w',compression=ZIP_DEFLATED,compresslevel=2) as z:
    for file in root.rglob('*'):
        if file.is_file():
            name=file.relative_to(root)
            src=Path('bin',file.name) if name.parent==Path('_internal/bin') else file
            print(src,flush=True)
            z.write(src,name)
with ZipFile('UltraDownloader-x64.zip') as z:
    assert z.testzip() is None
    print('Verified',len(z.namelist()))
