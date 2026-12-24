import os
import tempfile
from pathlib import Path

os.environ.setdefault('ULTRA_DATA', tempfile.mkdtemp())
from engine import checked_output, normalize_job, safe_int

assert safe_int('bad', 2, 1, 10) == 2
assert safe_int('99', 2, 1, 10) == 10
assert safe_int(None, 0, 0) == 0
assert normalize_job('{broken') is None
assert normalize_job('[]') is None
job = normalize_job('{"url":"https://example.org","state":1,"at":"bad","opts":{"group":"bad","fmt":"EXE"}}', now=123)
assert job['state'] == 0 and job['at'] == 123
assert job['opts']['group'] == 1 and job['opts']['fmt'] == 'MKV'

with tempfile.TemporaryDirectory() as temp:
    root = Path(temp) / 'downloads'
    root.mkdir()
    photo = root / 'photo.jpg'
    photo.write_bytes(b'image')
    assert checked_output(photo, root, 'Photos') == str(photo.resolve())
    assert checked_output('photo.jpg', root, 'Photos') == str(photo.resolve())

    outside = Path(temp) / 'outside.jpg'
    outside.write_bytes(b'image')
    for candidate, fmt in [(outside, 'Photos'), ('../outside.jpg', 'Photos'), (photo, 'MP4')]:
        try:
            checked_output(candidate, root, fmt)
        except ValueError:
            pass
        else:
            raise AssertionError(f'unsafe output accepted: {candidate} {fmt}')

    empty = root / 'empty.png'
    empty.touch()
    try:
        checked_output(empty, root, 'Photos')
    except ValueError:
        pass
    else:
        raise AssertionError('empty photo accepted')

print('Safety checks passed')

from engine import failure, site_args
assert site_args('https://vt.tiktok.com/abc/') == ['--impersonate', 'chrome']
assert site_args('https://www.facebook.com/share/v/abc') == ['--impersonate', 'chrome']
assert site_args('https://www.youtube.com/watch?v=abc') == []
assert not failure('ERROR: [TikTok] HTTP Error 403: Forbidden')[1]
assert not failure('ERROR: [facebook] No video found')[1]
assert failure('Connection timed out')[1]
print('Site and failure checks passed')
