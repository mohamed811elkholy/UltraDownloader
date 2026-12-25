import os
import tempfile
from pathlib import Path

os.environ.setdefault('ULTRA_DATA', tempfile.mkdtemp())
import connect
from connect import TELEGRAM_LIMIT, send_file, send_message, telegram_result
from engine import command, normalize_job

TOKEN = '123456:TEST-token_not_real'
UID = '424242'
calls = []


class Reply:
    status_code = 200

    def json(self):
        return {'ok': True}


def fake_post(url, data=None, files=None, timeout=None):
    entry = {'url': url, 'data': dict(data or {}), 'files': {}}
    for field, (name, handle) in (files or {}).items():
        entry['files'][field] = (name, handle.read())
    calls.append(entry)
    return Reply()


connect.requests.post = fake_post

with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    video = root / 'clip.mp4'; video.write_bytes(b'video-bytes')
    audio = root / 'song.mp3'; audio.write_bytes(b'audio-bytes')
    photo = root / 'pic.jpg'; photo.write_bytes(b'photo-bytes')

    # Video goes via sendVideo with streaming, audio/photos via sendDocument
    assert send_file(UID, video, TOKEN, 'done') == 'sent'
    assert calls[-1]['url'].endswith('/sendVideo')
    assert calls[-1]['data']['chat_id'] == UID
    assert calls[-1]['data']['supports_streaming'] == 'true'
    assert calls[-1]['files']['video'] == ('clip.mp4', b'video-bytes')
    assert send_file(UID, audio, TOKEN) == 'sent'
    assert calls[-1]['url'].endswith('/sendDocument')
    assert 'document' in calls[-1]['files']
    assert send_file(UID, photo, TOKEN) == 'sent'
    assert calls[-1]['url'].endswith('/sendDocument')

    # Over the 50 MB bot limit: nothing is attempted
    big = root / 'big.mp4'
    with open(big, 'wb') as handle:
        handle.truncate(TELEGRAM_LIMIT + 1)
    before = len(calls)
    assert send_file(UID, big, TOKEN) == 'too_large'
    assert len(calls) == before

    # telegram_result explains the too-large file by message, with its size
    result = telegram_result(UID, [str(big)], 'Big clip', TOKEN)
    assert result == {'sent': 0, 'too_large': 1, 'failed': 0, 'skipped': 0}
    assert calls[-1]['url'].endswith('/sendMessage')
    assert '50 MB' in calls[-1]['data']['text'] and 'MB' in calls[-1]['data']['text']

    # Photos: several files are each sent as documents, capped at 10
    photos = []
    for n in range(12):
        p = root / f'p{n}.jpg'; p.write_bytes(b'x')
        photos.append(str(p))
    result = telegram_result(UID, photos, '', TOKEN)
    assert result['sent'] == 10 and result['skipped'] == 2
    assert calls[-1]['url'].endswith('/sendMessage')  # skipped-files note

    # Send failure: telegram_result reports by message and never raises,
    # so the download job cannot fail because Telegram did.
    def broken_post(url, data=None, files=None, timeout=None):
        if url.endswith('/sendMessage'):
            calls.append({'url': url, 'data': dict(data or {}), 'files': {}})
            return Reply()
        raise ConnectionError('network down')

    connect.requests.post = broken_post
    result = telegram_result(UID, [str(video)], 'clip', TOKEN)
    assert result['failed'] == 1 and result['sent'] == 0
    assert 'فشل' in calls[-1]['data']['text']

    # API rejection raises a generic error that never contains the token
    class BadReply:
        status_code = 400

        def json(self):
            return {'ok': False, 'description': 'Bad Request'}

    connect.requests.post = lambda *a, **k: BadReply()
    try:
        send_file(UID, video, TOKEN)
    except ValueError as err:
        assert TOKEN not in str(err)
    else:
        raise AssertionError('API rejection accepted')

    # No/invalid token or user id: disabled, no request attempted
    connect.requests.post = fake_post
    before = len(calls)
    assert send_file(UID, video, '') == 'disabled'
    assert send_file('not-a-number', video, TOKEN) == 'disabled'
    assert send_message(UID, 'hi', 'garbage') is False
    assert len(calls) == before
    assert send_message(UID, 'hi', TOKEN) is True
    assert calls[-1]['url'].endswith('/sendMessage')

# Bot jobs persist their remote flag and file list through history
job = normalize_job('{"url":"https://example.org","remote":true,"files":["a.mp4","b.jpg",3]}')
assert job['remote'] is True and job['files'] == ['a.mp4', 'b.jpg']
assert normalize_job('{"url":"https://example.org"}')['remote'] is False

# MP4 command prefers H.264 + AAC for Telegram/iPhone playback
opts = dict(dir='/tmp/dl', group=0, rate=0, fmt='MP4', height=0, subs=False,
            thumb=False, all=False, items='', clip='', cookies='')
cmd = command('https://www.tiktok.com/@a/video/123', opts)
selector = cmd[cmd.index('-f') + 1]
assert selector.startswith('b[ext=mp4][vcodec^=avc1][acodec^=mp4a]') and 'bv[ext=mp4][vcodec^=avc1]' in selector
assert '--merge-output-format' in cmd and 'mp4' in cmd

print('Telegram delivery checks passed')
