import os,tempfile
os.environ.setdefault('ULTRA_DATA',tempfile.mkdtemp())
from engine import command,speed_args,failure,check_folder,verify_media,existing_outputs,output_key,variant_label
import connect
from connect import parse_bot_text

opts=dict(dir='/tmp/dl',group=0,rate=0,fmt='MP4',height=0,subs=False,thumb=False,all=False,items='',clip='',cookies='')

# Quality: YouTube MP4 must try separate high-quality streams before
# the low-quality combined file; TikTok combined first (voice safety).
yt=command('https://www.youtube.com/watch?v=abcdefghijk',opts)
sel=yt[yt.index('-f')+1]
assert sel.startswith('bv[ext=mp4][vcodec^=avc1]'),sel
assert sel.index('bv[ext=mp4]')<sel.index('/b[ext=mp4][vcodec^=avc1][acodec^=mp4a]'),sel
tt=command('https://www.tiktok.com/@a/video/123',opts)
sel=tt[tt.index('-f')+1]
assert sel.startswith('b[ext=mp4][vcodec^=avc1][acodec^=mp4a]'),sel
# Height cap is never dropped by the speed settings.
capped=command('https://www.youtube.com/watch?v=abcdefghijk',dict(opts,height=720))
assert '[height<=720]' in capped[capped.index('-f')+1]
# No second remux pass for MP4/MKV; WEBM still recodes.
assert '--remux-video' not in yt
mkv=command('https://example.org/v',dict(opts,fmt='MKV'))
assert '--remux-video' not in mkv and '--merge-output-format' in mkv
webm=command('https://example.org/v',dict(opts,fmt='WEBM'))
assert '--recode-video' in webm
# Audio picks best bitrate first.
mp3=command('https://example.org/v',dict(opts,fmt='MP3'))
assert mp3[mp3.index('-S')+1]=='abr,asr'
# Playlist keeps going past one bad item; single video does not.
pl=command('https://www.youtube.com/playlist?list=PLx',dict(opts,all=True))
assert '--ignore-errors' in pl and '--yes-playlist' in pl
assert '--ignore-errors' not in yt

# Speed: adaptive fragments/chunks, format choice untouched.
assert speed_args('https://www.youtube.com/watch?v=x')==['--concurrent-fragments','8','--http-chunk-size','10M']
assert speed_args('https://www.tiktok.com/@a/video/1')==['--concurrent-fragments','2']
assert '--concurrent-fragments' in yt and yt[yt.index('--concurrent-fragments')+1]=='8'
assert '--http-chunk-size' not in tt

# Reliability messages.
assert 'bin' in failure('yt-dlp not found: C:/bin/yt-dlp.exe')[0]
assert failure('ERROR: Download stalled: no progress output for 180 seconds (timed out)')[1] is True
try:
    check_folder(__file__)
    raise AssertionError('file as folder accepted')
except OSError as e:
    assert 'not a folder' in str(e)
# Missing output is a clear media error, not a crash.
try:
    verify_media('/tmp/definitely-missing-ultra.mp4','MP4')
    raise AssertionError('missing media accepted')
except ValueError:
    pass
# existing_outputs finds grouped file, ignores intermediates.
import pathlib
root=pathlib.Path(tempfile.mkdtemp())
sub=root/'YouTube';sub.mkdir()
name='Title [id] ['+variant_label(opts)+' '+output_key('https://example.org/v',opts)+'].mp4'
(sub/name).write_bytes(b'x'*10)
(sub/(name.replace('.mp4','.f137.mp4'))).write_bytes(b'x'*10)
found=existing_outputs(str(root),'https://example.org/v',opts)
assert len(found)==1 and found[0].endswith(name),found

# Bot: trailing punctuation on a pasted link still parses.
a=parse_bot_text('720 https://example.org/v.')
assert a and a['url']=='https://example.org/v' and a['height']==720,a
# messages(): malformed update without update_id does not wedge offset.
class Reply:
    def json(self):return {'ok':True,'result':[
        {'message':{'text':'/help','chat':{'type':'private'},'from':{'id':42}}},
        {'update_id':7,'message':{'text':'/status','chat':{'type':'private'},'from':{'id':42}}}]}
connect.requests.get=lambda *a,**k:Reply()
connect.secret=lambda name,value=None:'123456:TEST-token'
offset,actions=connect.messages('42',0)
assert offset==8 and [x['type'] for x in actions]==['help','status'],(offset,actions)
print('Speed/quality/reliability checks passed')
