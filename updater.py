"""Self-update logic for Ultra Downloader.

Two independent, deliberately conservative mechanisms:

1. yt-dlp engine: auto-checked in the background, auto-updated when
   stale/missing or after an extractor-style download failure, with a
   backup of the previous binary and verification before the new one
   is trusted. A broken/missing engine can be repaired by downloading
   the official yt-dlp.exe from the yt-dlp GitHub releases and
   verifying it against the release's SHA2-256SUMS.

2. The app itself: checks the official GitHub releases of
   mohamed811elkholy/UltraDownloader only. Nothing is downloaded or
   installed without the user's explicit approval in the dialog, the
   installer is accepted only from that repository's release assets,
   and its size/SHA-256 are verified against the release metadata
   before it may run. There is no silent install.

All network/process access goes through injectable callables so the
logic is testable offline with mocks.
"""
import hashlib
import re
import shutil
import subprocess
import time
from pathlib import Path
from urllib.parse import urlsplit

APP_VERSION = '1.2.1'
APP_REPO = 'mohamed811elkholy/UltraDownloader'
APP_RELEASES_API = f'https://api.github.com/repos/{APP_REPO}/releases/latest'
YTDLP_RELEASES_API = 'https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest'
CHECK_INTERVAL = 24 * 3600          # at most one background check a day
DISMISS_SNOOZE = 3 * 24 * 3600      # "later" hides that version 3 days
MAX_INSTALLER_BYTES = 2 * 1024 ** 3


def parse_version(text):
    """'v1.2.3' / '1.2' -> (1,2,3) tuple, or None if unparseable."""
    m = re.fullmatch(r'v?(\d+(?:\.\d+){0,3})', str(text or '').strip())
    if not m:
        return None
    parts = [int(x) for x in m.group(1).split('.')]
    return tuple(parts + [0] * (3 - len(parts)))


def is_newer(latest, current=APP_VERSION):
    a, b = parse_version(latest), parse_version(current)
    return bool(a and b and a > b)


def should_check(last, now=None, interval=CHECK_INTERVAL):
    try:
        last = float(last or 0)
    except (TypeError, ValueError):
        last = 0
    return (time.time() if now is None else now) - last >= interval


def _official_asset_url(url, repo, filename):
    """True only for a release-asset URL of exactly this repository."""
    try:
        p = urlsplit(str(url or ''))
    except ValueError:
        return False
    prefix = f'/{repo}/releases/download/'
    return (p.scheme == 'https' and p.hostname == 'github.com'
            and p.path.startswith(prefix) and p.path.endswith('/' + filename)
            and '..' not in p.path)


def _digest_of(asset):
    digest = str(asset.get('digest') or '')
    m = re.fullmatch(r'sha256:([0-9a-fA-F]{64})', digest)
    return m.group(1).lower() if m else ''


def parse_release(data, current=APP_VERSION):
    """Validate a GitHub latest-release payload.

    Returns dict(version, url, size, sha256, notes) for a newer release
    with an official Setup.exe asset, {'version': ...} when up to date,
    or None when the payload is unusable/untrusted."""
    if not isinstance(data, dict) or data.get('draft') or data.get('prerelease'):
        return None
    version = str(data.get('tag_name') or '').strip()
    if not parse_version(version):
        return None
    version = version.lstrip('v')
    if not is_newer(version, current):
        return {'version': version, 'update': False}
    for asset in data.get('assets') or []:
        if not isinstance(asset, dict) or asset.get('name') != 'Setup.exe':
            continue
        url = asset.get('browser_download_url')
        size = asset.get('size')
        if not _official_asset_url(url, APP_REPO, 'Setup.exe'):
            return None
        if not isinstance(size, int) or not 0 < size <= MAX_INSTALLER_BYTES:
            return None
        return {'version': version, 'update': True, 'url': url, 'size': size,
                'sha256': _digest_of(asset),
                'notes': str(data.get('body') or '')[:2000]}
    return None


def fetch_latest_release(get, current=APP_VERSION):
    """Background check; any network/parse failure returns None so the
    app simply stays quiet instead of erroring at the user."""
    try:
        reply = get(APP_RELEASES_API, timeout=15,
                    headers={'Accept': 'application/vnd.github+json'})
        if reply.status_code != 200:
            return None
        return parse_release(reply.json(), current)
    except Exception:
        return None


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def download_installer(release, dest_dir, get):
    """Download the approved installer and verify size and (when the
    release publishes one) SHA-256. A mismatch deletes the file and
    raises; nothing unverified is ever returned for launching."""
    if not release or not release.get('update'):
        raise ValueError('No update to download')
    if not _official_asset_url(release.get('url'), APP_REPO, 'Setup.exe'):
        raise ValueError('Installer URL is not from the official repository')
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    part = dest_dir / ('Setup-' + release['version'] + '.exe.part')
    final = dest_dir / ('Setup-' + release['version'] + '.exe')
    received = 0
    try:
        with get(release['url'], stream=True, timeout=60) as reply:
            if reply.status_code != 200:
                raise ValueError(f"Installer download failed (HTTP {reply.status_code})")
            with open(part, 'wb') as f:
                for chunk in reply.iter_content(1024 * 1024):
                    if not chunk:
                        continue
                    received += len(chunk)
                    if received > MAX_INSTALLER_BYTES:
                        raise ValueError('Installer is larger than expected; aborted')
                    f.write(chunk)
        if received != release['size']:
            raise ValueError('Installer size does not match the release; not running it')
        expected = release.get('sha256') or ''
        if expected and sha256_file(part) != expected:
            raise ValueError('Installer fingerprint (SHA-256) does not match the release; not running it')
        part.replace(final)
        return final
    except BaseException:
        try:
            part.unlink()
        except OSError:
            pass
        raise


def installer_launch_command(path):
    """Start the installer a couple of seconds after the app exits, so
    its files are no longer locked. The path is ours (DATA/updates),
    never user input, and quotes are rejected outright."""
    path = str(path)
    if '"' in path or '\n' in path:
        raise ValueError('Unsafe installer path')
    return ['cmd', '/c', f'ping -n 3 127.0.0.1 >nul & start "" "{path}"']


# ---------------------------------------------------------------- yt-dlp

EXTRACTOR_FAILURE = re.compile(
    r'unable to extract|failed to extract|extractor error|'
    r'please update yt-dlp|yt-dlp.*outdated|unrecognized arguments|'
    r'no such option|impersonate target|no impersonate|curl_cffi|'
    r'cannot parse data|unable to download api page|'
    r'no video formats|unsupported url', re.I)


def needs_engine_update(error):
    """True when a failure smells like the site changed under an old
    extractor — the one case where updating yt-dlp and retrying once
    is worthwhile. Login/private/geo/disk failures are excluded."""
    text = str(error or '')
    if re.search(r'private|sign in|login required|members.only|geo|'
                 r'not available in your country|no space|permission denied', text, re.I):
        return False
    return bool(EXTRACTOR_FAILURE.search(text))


def _run(args, timeout, runner=None):
    runner = runner or (lambda a, t: subprocess.run(
        a, capture_output=True, encoding='utf8', errors='replace',
        timeout=t, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)))
    result = runner([str(x) for x in args], timeout)
    return result.returncode, (result.stdout or '') + (result.stderr or '')


def engine_version(exe, runner=None):
    try:
        code, out = _run([exe, '--ignore-config', '--version'], 60, runner)
    except Exception:
        return ''
    version = out.strip().splitlines()[0].strip() if out.strip() else ''
    return version if code == 0 and re.fullmatch(r'\d{4}\.\d{1,2}\.\d{1,2}.*', version) else ''


def engine_ok(exe, runner=None):
    """Version runs AND Chrome impersonation is available (TikTok etc.
    depend on it); an update that loses either is rolled back."""
    if not engine_version(exe, runner):
        return False
    try:
        code, out = _run([exe, '--ignore-config', '--list-impersonate-targets'], 60, runner)
    except Exception:
        return False
    if code != 0 or 'Chrome' not in out:
        return False
    return 'unavailable' not in out.split('Chrome', 1)[1].splitlines()[0]


def _backup_engine(exe, backup_dir):
    exe = Path(exe)
    if not exe.is_file():
        return None
    backup_dir = Path(backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / 'yt-dlp-previous.exe'
    shutil.copy2(exe, backup)
    return backup


def _restore_engine(exe, backup):
    if backup and Path(backup).is_file():
        shutil.copy2(backup, exe)


def update_engine(exe, backup_dir, runner=None):
    """yt-dlp -U with backup + verification + rollback.
    Returns (ok, version_or_error)."""
    exe = Path(exe)
    if not exe.is_file():
        return False, 'missing'
    backup = _backup_engine(exe, backup_dir)
    try:
        code, out = _run([exe, '--ignore-config', '-U'], 300, runner)
    except subprocess.TimeoutExpired:
        _restore_engine(exe, backup)
        return False, 'timeout'
    except Exception as e:
        _restore_engine(exe, backup)
        return False, str(e)
    version = engine_version(exe, runner)
    if code != 0 or not version or not engine_ok(exe, runner):
        _restore_engine(exe, backup)
        return False, (out.strip()[-300:] or 'update verification failed')
    return True, version


def parse_sums(text, filename='yt-dlp.exe'):
    for line in str(text or '').splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[-1].lstrip('*') == filename \
                and re.fullmatch(r'[0-9a-fA-F]{64}', parts[0]):
            return parts[0].lower()
    return ''


def repair_engine(exe, backup_dir, get, runner=None):
    """Download the official yt-dlp.exe, verify it against the
    release SHA2-256SUMS and that it runs, then swap it in keeping
    the previous binary as backup. Returns (ok, version_or_error)."""
    exe = Path(exe)
    try:
        reply = get(YTDLP_RELEASES_API, timeout=15,
                    headers={'Accept': 'application/vnd.github+json'})
        if reply.status_code != 200:
            return False, f'HTTP {reply.status_code}'
        assets = {a.get('name'): a for a in reply.json().get('assets') or []
                  if isinstance(a, dict)}
        binary, sums = assets.get('yt-dlp.exe'), assets.get('SHA2-256SUMS')
        if not binary or not sums:
            return False, 'official assets not found'
        for asset, name in ((binary, 'yt-dlp.exe'), (sums, 'SHA2-256SUMS')):
            if not _official_asset_url(asset.get('browser_download_url'),
                                       'yt-dlp/yt-dlp', name):
                return False, 'untrusted download URL'
        sums_reply = get(sums['browser_download_url'], timeout=30)
        expected = parse_sums(sums_reply.text if sums_reply.status_code == 200 else '')
        if not expected:
            return False, 'checksum file unreadable'
        exe.parent.mkdir(parents=True, exist_ok=True)
        part = exe.with_name('yt-dlp-new.exe')  # .exe so Windows can run it for verification
        received = 0
        with get(binary['browser_download_url'], stream=True, timeout=60) as dl:
            if dl.status_code != 200:
                return False, f'HTTP {dl.status_code}'
            with open(part, 'wb') as f:
                for chunk in dl.iter_content(1024 * 1024):
                    if chunk:
                        received += len(chunk)
                        if received > 200 * 1024 * 1024:
                            raise ValueError('engine download too large')
                        f.write(chunk)
        if binary.get('size') and received != binary['size']:
            part.unlink(missing_ok=True)
            return False, 'size mismatch'
        if sha256_file(part) != expected:
            part.unlink(missing_ok=True)
            return False, 'checksum mismatch'
        if not engine_ok(part, runner):
            part.unlink(missing_ok=True)
            return False, 'downloaded engine did not run'
        _backup_engine(exe, backup_dir)
        part.replace(exe)
        return True, engine_version(exe, runner)
    except Exception as e:
        try:
            exe.with_name('yt-dlp-new.exe').unlink()
        except OSError:
            pass
        return False, str(e)


def settings_file_ok(path):
    """Cheap sanity check of options.ini before QSettings trusts it:
    UTF-8 text whose lines look like INI. Garbage/binary means the
    caller backs it up and starts from safe defaults."""
    path = Path(path)
    if not path.exists():
        return True
    try:
        text = path.read_bytes().decode('utf-8')
    except (OSError, UnicodeDecodeError):
        return False
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith((';', '#')):
            continue
        if re.fullmatch(r'\[[^\]]+\]', line) or '=' in line:
            continue
        return False
    return True
