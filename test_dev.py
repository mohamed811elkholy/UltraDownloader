import os,tempfile,datetime
os.environ.setdefault('ULTRA_DATA',tempfile.mkdtemp())
from engine import command,failure,filter_sort_jobs,normalize_job,parse_progress,ytdlp_stale
import connect
from connect import parse_bot_text,BOT_HELP

# SSL diagnosis is specific, never auto-retried blindly
assert 'ساعة الجهاز' in failure('SSL: certificate has expired')[0]
assert 'VPN' in failure('self-signed certificate')[0]
assert 'سلسلة شهادة' in failure('unable to get local issuer certificate')[0]
assert not failure('SSL: CERTIFICATE_VERIFY_FAILED')[1]
# Certificate bypass only when explicitly opted in
opts=dict(dir='/tmp/dl',group=0,rate=0,fmt='MP4',height=0,subs=False,thumb=False,all=False,items='',clip='',cookies='')
assert '--no-check-certificate' not in command('https://example.org/v',opts)
assert '--no-check-certificate' in command('https://example.org/v',dict(opts,insecure=True))
assert normalize_job('{"url":"https://example.org","opts":{"insecure":true}}')['opts']['insecure'] is True
assert normalize_job('{"url":"https://example.org"}')['opts']['insecure'] is False
# yt-dlp age + progress parsing
assert ytdlp_stale('2026.01.01',datetime.date(2026,3,1)) is True
assert ytdlp_stale('2026.02.20',datetime.date(2026,3,1)) is False
assert ytdlp_stale('garbage') is None
prog=parse_progress('42.0% | 10.00MiB ~ | 1.20MiB/s | ETA 00:05')
assert prog=={'percent':'42.0%','size':'10.00MiB','speed':'1.20MiB/s','eta':'00:05'},prog
# Bot commands and options
assert parse_bot_text('/help')['type']=='help'
assert parse_bot_text('/status@ultra_downloader_mhd_bot')['type']=='status'
assert parse_bot_text('/cancel')['type']=='cancel'
a=parse_bot_text('صوت https://example.org/v');assert a['fmt']=='MP3' and a['height']==0
a=parse_bot_text('https://example.org/v 720');assert a['fmt']=='MP4' and a['height']==720
a=parse_bot_text('صور https://example.org/p');assert a['fmt']=='Photos'
assert parse_bot_text('hello') is None and '/status' in BOT_HELP
# messages(): owner-only, commands pass, strangers ignored
class Reply:
    def json(self):return {'ok':True,'result':[
        {'update_id':1,'message':{'text':'/help','chat':{'type':'private'},'from':{'id':42}}},
        {'update_id':2,'message':{'text':'https://example.org/v','chat':{'type':'private'},'from':{'id':99}}},
        {'update_id':3,'message':{'text':'/status','chat':{'type':'group'},'from':{'id':42}}}]}
connect.requests.get=lambda *a,**k:Reply()
connect.secret=lambda name,value=None:'123456:TEST-token'
offset,actions=connect.messages('42',0)
assert offset==4 and actions==[{'type':'help'}],actions
# Queue filter/sort
jobs={1:dict(url='https://a',title='Beta',state=3),2:dict(url='https://b',title='alpha',state=0),3:dict(url='https://c',title='Gamma',state=1)}
assert filter_sort_jobs(jobs,sort='newest')==[3,2,1]
assert filter_sort_jobs(jobs,sort='title')==[2,1,3]
assert filter_sort_jobs(jobs,needle='ALPH')==[2]
assert filter_sort_jobs(jobs,state=3)==[1]
assert filter_sort_jobs(jobs,queue_only=True)==[3,2]
print('Development checks passed')
