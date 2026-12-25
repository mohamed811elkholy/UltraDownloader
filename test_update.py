import hashlib, os, subprocess, tempfile
os.environ.setdefault('ULTRA_DATA', tempfile.mkdtemp())
from pathlib import Path
import updater
from updater import (parse_version, is_newer, should_check, parse_release,
                     fetch_latest_release, download_installer,
                     needs_engine_update, update_engine, repair_engine,
                     parse_sums, settings_file_ok, installer_launch_command)

# Version comparison: newer / same / older / garbage
assert parse_version('v1.2.0') == (1, 2, 0) and parse_version('1.10') == (1, 10, 0)
assert parse_version('garbage') is None and parse_version('') is None
assert is_newer('1.2.1', '1.2.0') and is_newer('v2.0.0', '1.9.9')
assert not is_newer('1.2.0', '1.2.0') and not is_newer('1.1.9', '1.2.0')
assert should_check(0, now=100000) and not should_check(99999, now=100000)

def release_payload(tag='v1.3.0', url=None, size=11, digest=None, **kw):
    asset = {'name': 'Setup.exe', 'size': size,
             'browser_download_url': url or
             f'https://github.com/mohamed811elkholy/UltraDownloader/releases/download/{tag}/Setup.exe'}
    if digest:
        asset['digest'] = digest
    payload=dict(tag_name=tag, draft=False, prerelease=False, body='notes', assets=[asset])
    payload.update(kw)
    return payload

# Release parsing: newer accepted, same/older = up to date, untrusted rejected
r = parse_release(release_payload(), '1.2.0')
assert r['update'] and r['version'] == '1.3.0' and r['size'] == 11
assert parse_release(release_payload('v1.2.0'), '1.2.0') == {'version': '1.2.0', 'update': False}
assert parse_release(release_payload('v1.0.0'), '1.2.0')['update'] is False
assert parse_release(release_payload(url='https://evil.example/Setup.exe'), '1.2.0') is None
assert parse_release(release_payload(url='https://github.com/someone/UltraDownloader/releases/download/v1.3.0/Setup.exe'), '1.2.0') is None
assert parse_release(release_payload(draft=True), '1.2.0') is None
assert parse_release({'tag_name': 'nightly'}, '1.2.0') is None
assert parse_release(None) is None

# Fetch: network failure / HTTP error stay silent (None), never raise
class Reply:
    def __init__(self, code=200, payload=None, chunks=(), text=''):
        self.status_code, self._payload = code, payload
        self._chunks, self.text = list(chunks), text
    def json(self): return self._payload
    def iter_content(self, n): return iter(self._chunks)
    def __enter__(self): return self
    def __exit__(self, *a): return False

assert fetch_latest_release(lambda *a, **k: (_ for _ in ()).throw(OSError('down'))) is None
assert fetch_latest_release(lambda *a, **k: Reply(403)) is None
assert fetch_latest_release(lambda *a, **k: Reply(200, release_payload()))['update']

# Installer download: size + SHA-256 verified; a wrong fingerprint or
# size deletes the file and blocks launching
tmp = Path(tempfile.mkdtemp())
payload = b'fake-setup!'  # 11 bytes
good = parse_release(release_payload(digest='sha256:' + hashlib.sha256(payload).hexdigest()), '1.2.0')
path = download_installer(good, tmp, lambda *a, **k: Reply(200, chunks=[payload]))
assert path.read_bytes() == payload and path.name == 'Setup-1.3.0.exe'

bad = parse_release(release_payload(digest='sha256:' + '0' * 64), '1.2.0')
try:
    download_installer(bad, tmp, lambda *a, **k: Reply(200, chunks=[payload]))
    raise AssertionError('bad fingerprint accepted')
except ValueError as e:
    assert 'SHA-256' in str(e)
assert not list(tmp.glob('*.part'))

short = parse_release(release_payload(size=999), '1.2.0')
try:
    download_installer(short, tmp, lambda *a, **k: Reply(200, chunks=[payload]))
    raise AssertionError('wrong size accepted')
except ValueError:
    pass
assert not list(tmp.glob('*.part'))

# No digest published: size check still applies, download allowed
nodigest = parse_release(release_payload(), '1.2.0')
assert download_installer(nodigest, tmp, lambda *a, **k: Reply(200, chunks=[payload])).is_file()
# Untrusted URL never downloads
try:
    download_installer(dict(nodigest, url='https://evil.example/Setup.exe'), tmp,
                       lambda *a, **k: Reply(200, chunks=[payload]))
    raise AssertionError('untrusted URL accepted')
except ValueError:
    pass
assert installer_launch_command(r'C:\Users\x\Setup-1.3.0.exe')[2].endswith('Setup-1.3.0.exe"')

# Extractor-failure detection drives update+retry; login/private do not
assert needs_engine_update('ERROR: Unable to extract webpage')
assert needs_engine_update('please update yt-dlp')
assert needs_engine_update('unrecognized arguments: --foo')
assert not needs_engine_update('Private video. Sign in if you have access')
assert not needs_engine_update('No space left on device')
assert not needs_engine_update('HTTP Error 403: Forbidden')

# Engine update: backup kept, verified, rolled back on failure
class Proc:
    def __init__(self, code=0, out=''):
        self.returncode, self.stdout, self.stderr = code, out, ''

def fake_runner_factory(update_code=0, version='2026.01.01', impersonate=True):
    def runner(args, timeout):
        if '-U' in args:
            return Proc(update_code, 'updated' if update_code == 0 else 'boom')
        if '--version' in args:
            return Proc(0, version + '\n')
        if '--list-impersonate-targets' in args:
            return Proc(0, 'Chrome-140  curl_cffi\n' if impersonate else 'Chrome  unavailable\n')
        return Proc(0)
    return runner

bindir = Path(tempfile.mkdtemp()); backups = bindir / 'backups'
exe = bindir / 'yt-dlp.exe'; exe.write_bytes(b'old-engine')
ok, info = update_engine(exe, backups, fake_runner_factory())
assert ok and info == '2026.01.01' and (backups / 'yt-dlp-previous.exe').read_bytes() == b'old-engine'

exe.write_bytes(b'old-engine')
ok, info = update_engine(exe, backups, fake_runner_factory(update_code=1))
assert not ok and exe.read_bytes() == b'old-engine'  # rolled back

exe.write_bytes(b'old-engine')
ok, _ = update_engine(exe, backups, fake_runner_factory(impersonate=False))
assert not ok and exe.read_bytes() == b'old-engine'  # impersonation loss rolled back
assert update_engine(bindir / 'nope.exe', backups, fake_runner_factory()) == (False, 'missing')

# Repair: official download verified against SHA2-256SUMS before swap
engine_bytes = b'new-official-engine'
sums_text = hashlib.sha256(engine_bytes).hexdigest() + '  yt-dlp.exe\n'
api = {'assets': [
    {'name': 'yt-dlp.exe', 'size': len(engine_bytes),
     'browser_download_url': 'https://github.com/yt-dlp/yt-dlp/releases/download/2026.01.01/yt-dlp.exe'},
    {'name': 'SHA2-256SUMS', 'size': len(sums_text),
     'browser_download_url': 'https://github.com/yt-dlp/yt-dlp/releases/download/2026.01.01/SHA2-256SUMS'}]}
def repair_get(url, **kw):
    if url == updater.YTDLP_RELEASES_API:
        return Reply(200, api)
    if url.endswith('SHA2-256SUMS'):
        return Reply(200, text=sums_text)
    return Reply(200, chunks=[engine_bytes])

exe.write_bytes(b'broken')
ok, info = repair_engine(exe, backups, repair_get, fake_runner_factory())
assert ok and exe.read_bytes() == engine_bytes and (backups / 'yt-dlp-previous.exe').read_bytes() == b'broken'

# Repair with a tampered download: checksum mismatch, old file untouched
exe.write_bytes(b'broken')
def tampered_get(url, **kw):
    if url.endswith('yt-dlp.exe'):
        return Reply(200, chunks=[b'x' * len(engine_bytes)])
    return repair_get(url, **kw)
ok, info = repair_engine(exe, backups, tampered_get, fake_runner_factory())
assert not ok and info == 'checksum mismatch' and exe.read_bytes() == b'broken'
assert parse_sums(sums_text) == hashlib.sha256(engine_bytes).hexdigest()
assert parse_sums('garbage') == ''

# Corrupt settings detection
ini = tmp / 'options.ini'
ini.write_text('[General]\ndark=1\n', encoding='utf8')
assert settings_file_ok(ini)
ini.write_bytes(b'\x00\xff\xfe binary garbage')
assert not settings_file_ok(ini)
assert settings_file_ok(tmp / 'missing.ini')

print('Self-update checks passed')
