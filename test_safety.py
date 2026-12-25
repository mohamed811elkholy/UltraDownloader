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
assert site_args('https://vt.tiktok.com/abc/')[:2] == ['--impersonate', 'chrome']
assert site_args('https://www.facebook.com/share/v/abc') == ['--impersonate', 'chrome']
assert site_args('https://www.youtube.com/watch?v=abc') == []
assert not failure('ERROR: [TikTok] HTTP Error 403: Forbidden')[1]
assert not failure('ERROR: [facebook] No video found')[1]
assert failure('Connection timed out')[1]
print('Site and failure checks passed')

from engine import command, download_variants, error_lines, existing_outputs, identity
# Identity / duplicate detection across share-link spellings
assert identity('https://www.tiktok.com/@a/video/123?is_from_webapp=1') == identity('https://www.tiktok.com/@b/video/123')
assert identity('https://www.instagram.com/reel/AbC-1/?igsh=x') == 'instagram:AbC-1'
assert identity('https://x.com/a/status/999?s=20') == 'x:999'
assert identity('https://www.facebook.com/watch/?v=555') == 'facebook:555'
# Connection variants: TikTok tries impersonate, UA workaround, plain;
# with cookies the fixed UA is skipped (session is UA-bound).
tt = 'https://www.tiktok.com/@a/video/123'
assert download_variants(tt) == [0, 1, 2]
assert download_variants(tt, 'chrome') == [0, 2]
assert download_variants('https://example.org/v.mp4') == [0]
assert '--impersonate' in site_args(tt, 0)
assert any(a.startswith('User-Agent:') for a in site_args(tt, 1))
assert site_args(tt, 2) == ['--retries', '2', '--extractor-retries', '1']
assert '--cookies-from-browser' in site_args(tt, 0, 'edge')
assert not any(a.startswith('User-Agent:') for a in site_args(tt, 1, 'edge'))
# Command shape for formats / clip / playlist / rate
opts = dict(dir='/tmp/dl', group=1, rate=500, fmt='MP4', height=720, subs=True, thumb=True, all=False, items='', clip='00:00:10-00:01:30', cookies='')
cmd = command('https://www.youtube.com/watch?v=abcdefghijk', opts)
assert '--download-sections' in cmd and '-r' in cmd and '500K' in cmd
assert '--write-subs' in cmd and '--write-thumbnail' in cmd and '--no-playlist' in cmd
opts.update(fmt='MP3', height=0, clip='', all=True, items='1,3-6')
cmd = command('https://www.youtube.com/playlist?list=x', opts)
assert '--audio-format' in cmd and '--yes-playlist' in cmd and '-I' in cmd
# Failure classification: real causes, no retry for login/blocked/unknown
assert not failure('ERROR: [TikTok] Unable to download webpage: HTTP Error 403: Forbidden')[1]
assert '403' in failure('ERROR: HTTP Error 403: Forbidden')[0]
assert not failure('ERROR: [TikTok] Fresh cookies are needed')[1]
assert not failure('ERROR: Could not copy Chrome cookie database')[1]
assert not failure('ERROR: ffmpeg not found')[1]
assert not failure('yt-dlp: error: unrecognized arguments: --impersonate')[1]
assert failure('ERROR: Unable to download webpage: HTTP Error 503')[1]
assert not failure('ERROR: something entirely new')[1]
# Raw error lines survive for Details
assert error_lines(['[download] 10%', 'ERROR: [TikTok] HTTP Error 403', 'trailing']) == 'ERROR: [TikTok] HTTP Error 403'
# Existing finished output is found on resume even with no FILE line,
# and .part files are ignored.
with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    from engine import output_key
    job_opts = dict(dir=temp, group=0, rate=0, fmt='MP4', height=0, subs=False, thumb=False, all=False, items='', clip='', cookies='')
    done = root / f'Title [123] [MP4 {output_key(tt, job_opts)}].mp4'
    done.write_bytes(b'video')
    (root / f'Other [MP4 {output_key(tt, job_opts)}].mp4.part').write_bytes(b'partial')
    assert existing_outputs(root, tt, job_opts) == [str(done.resolve())]
    # A valid MKV container is accepted when MP4 remux was requested.
    mkv = root / 'clip.mkv'; mkv.write_bytes(b'video')
    assert checked_output(mkv, root, 'MP4') == str(mkv.resolve())
print('Download audit checks passed')

# --- Deep-test round: identity host safety, corrupt records, exact
# output matching, failure ordering, WEBM fallback, height cap ---
from engine import variant_label
assert identity('https://eviltiktok.com/@a/video/123') != 'tiktok:123'
assert identity('https://www.instagram.com/reels/AbC-1/') == 'instagram:AbC-1'
assert identity('https://mobile.twitter.com/a/status/999') == 'x:999'
assert identity('https://www.tiktok.com/@a/video/123?is_from_webapp=1&sender_device=pc') == 'tiktok:123'
assert identity('https://example.org/v?utm_source=x&id=7') == identity('https://example.org/v?id=7')
assert normalize_job('{"url":"file:///etc/passwd"}') is None
job = normalize_job('{"url":"https://example.org","at":"inf","opts":{"items":"0","clip":"99:99:99-00:00:01"}}', now=42)
assert job['at'] == 42 and job['opts']['items'] == '' and job['opts']['clip'] == ''
assert 'تحقق' in failure("ERROR: Sign in to confirm you're not a bot")[0]
assert not failure('ERROR: SSL: CERTIFICATE_VERIFY_FAILED')[1]
assert not failure('ERROR: HTTP Error 416: Requested Range Not Satisfiable')[1]
assert 'طويل' in failure('OSError: [WinError 206] The filename or extension is too long')[0]
assert not failure('ERROR: ffmpeg exited with code 1')[1]
opts = dict(dir='/tmp/dl', group=0, rate=0, fmt='WEBM', height=480, subs=False, thumb=False, all=False, items='', clip='', cookies='')
cmd = command('https://example.org/v.mp4', opts)
assert '--recode-video' in cmd and any('bv*+ba' in x for x in cmd)
assert not any('height<=?' in x for x in cmd)
assert variant_label(opts) == 'WEBM-480p'
with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    job_opts = dict(dir=temp, group=0, rate=0, fmt='MP4', height=720, subs=False, thumb=False, all=False, items='', clip='', cookies='')
    key = output_key(tt, job_opts)
    wrong = root / f'Title [123] [MKV {key}].mkv'; wrong.write_bytes(b'video')
    intermediate = root / f'Title [123] [MP4-720p {key}].f137.mp4'; intermediate.write_bytes(b'video')
    assert existing_outputs(root, tt, job_opts) == []
    right = root / f'Title [123] [MP4-720p {key}].mp4'; right.write_bytes(b'video')
    assert existing_outputs(root, tt, job_opts) == [str(right.resolve())]
print('Deep-test checks passed')
