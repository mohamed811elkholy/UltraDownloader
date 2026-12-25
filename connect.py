from engine import *
import ctypes as c, requests
from ctypes import wintypes as w
class Blob(c.Structure):
    _fields_=[('size',w.DWORD),('data',c.c_void_p)]
def secret(name,value=None):
    file=DATA/name
    if value is None and not file.exists():return ''
    buf=c.create_string_buffer(file.read_bytes() if value is None else value.encode())
    b=Blob(len(buf)-1,c.addressof(buf))
    out=Blob()
    fn=c.windll.crypt32.CryptUnprotectData if value is None else c.windll.crypt32.CryptProtectData
    if not fn(c.byref(b),None,None,None,None,1,c.byref(out)):raise c.WinError()
    data=c.string_at(out.data,out.size)
    c.windll.kernel32.LocalFree(c.c_void_p(out.data))
    if value is None:return data.decode()
    tmp=file.with_name(file.name+'.tmp')
    tmp.write_bytes(data)
    tmp.replace(file)
def login(path):
    from google_auth_oauthlib.flow import InstalledAppFlow
    flow=InstalledAppFlow.from_client_secrets_file(path,['https://www.googleapis.com/auth/drive.file'])
    secret('drive',flow.run_local_server(port=0,timeout_seconds=180).to_json())
lock=threading.Lock()
def upload(path):
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import AuthorizedSession
    if not Path(path).is_file():raise ValueError('Drive upload: file no longer exists')
    with lock:
        try:cred=Credentials.from_authorized_user_info(json.loads(secret('drive')))
        except Exception:raise ValueError('Drive is not connected: reconnect Google OAuth in Settings') from None
        s=AuthorizedSession(cred)
        size=Path(path).stat().st_size
        try:
            r=s.post('https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable',json={'name':Path(path).name},timeout=30)
            r.raise_for_status()
            location=r.headers.get('Location')
            if not location:raise ValueError('Drive upload session was not created')
            chunk=8*1024*1024
            sent=0
            with open(path,'rb') as f:
                while sent<size or size==0:
                    data=f.read(chunk)
                    end=sent+len(data)-1
                    headers={'Content-Length':str(len(data)),'Content-Range':f'bytes {sent}-{end}/{size}' if size else 'bytes */0'}
                    resumed=False
                    for attempt in range(4):
                        try:
                            resp=s.put(location,data=data,headers=headers,timeout=300)
                            if resp.status_code in (200,201):break
                            if resp.status_code==308:break
                            resp.raise_for_status()
                        except Exception:
                            if attempt==3:raise
                            time.sleep(2**attempt)
                            # Ask Drive how much it already has.
                            try:
                                probe=s.put(location,headers={'Content-Length':'0','Content-Range':f'bytes */{size}'},timeout=30)
                                received=probe.headers.get('Range','')
                                if received.startswith('bytes=0-'):
                                    sent=int(received.split('-')[1])+1
                                    f.seek(sent)
                                    resumed=True
                                    break
                            except Exception:pass
                    else:
                        raise ValueError('Drive upload chunk failed')
                    if resumed:continue
                    if resp.status_code in (200,201):
                        sent=size
                        break
                    sent=end+1
                    if size==0:break
        finally:
            try:secret('drive',cred.to_json())
            except Exception:pass
TELEGRAM_LIMIT=50_000_000  # Bot API send limit for bots (50 MB)
VIDEO_EXTENSIONS={'.mp4','.mov','.m4v'}
def _bot_token(token):
    # Explicit token is for tests; normally the DPAPI-encrypted saved one.
    # The token must never appear in logs or error messages.
    if token is None:
        try:token=secret('bot')
        except Exception:token=''
    return token if isinstance(token,str) and re.fullmatch(r'\d+:[\w-]+',token.strip()) else ''
def _telegram_call(token,method,data=None,files=None,timeout=30):
    try:
        reply=requests.post('https://api.telegram.org/bot'+token+'/'+method,data=data,files=files,timeout=timeout)
        ok=reply.status_code==200 and reply.json().get('ok') is True
    except Exception:
        raise ValueError('Telegram request failed') from None
    if not ok:raise ValueError('Telegram request failed')
def send_message(uid,text,token=None):
    """Send a plain status message; returns False when the bot is not
    configured (no/invalid token or user id) instead of raising."""
    token=_bot_token(token)
    if not token or not str(uid).isdecimal():return False
    _telegram_call(token,'sendMessage',{'chat_id':str(uid),'text':str(text)[:4096]})
    return True
def send_file(uid,path,token=None,caption=''):
    """Send one downloaded file to the owner. Returns 'sent', 'too_large'
    (over the 50 MB bot limit, nothing attempted) or 'disabled'.
    Raises a generic ValueError on send failure (never containing the
    token); the download job itself must not fail because of this."""
    token=_bot_token(token)
    if not token or not str(uid).isdecimal():return 'disabled'
    path=Path(path)
    if not path.is_file() or not path.stat().st_size:raise ValueError('Telegram send failed')
    if path.stat().st_size>TELEGRAM_LIMIT:return 'too_large'
    video=path.suffix.lower() in VIDEO_EXTENSIONS
    method='sendVideo' if video else 'sendDocument'
    field='video' if video else 'document'
    data={'chat_id':str(uid)}
    if caption:data['caption']=str(caption)[:1024]
    if video:data['supports_streaming']='true'
    try:
        with open(path,'rb') as handle:
            _telegram_call(token,method,data,{field:(path.name,handle)},timeout=600)
    except ValueError:
        raise
    except Exception:
        raise ValueError('Telegram send failed') from None
    return 'sent'
def telegram_result(uid,paths,title='',token=None):
    """Deliver a finished bot job: send each file (max 10, e.g. Photos),
    and message the owner about anything too large or failed. Never
    raises, so a Telegram problem cannot fail the download job.
    Returns a small status dict for tests/logging."""
    token=_bot_token(token)
    result=dict(sent=0,too_large=0,failed=0,skipped=0)
    if not token or not str(uid).isdecimal():return result
    paths=[str(p) for p in (paths or []) if p]
    caption='اكتمل التحميل ✅'+(('\n'+str(title)) if title and title not in paths else '')
    for index,path in enumerate(paths):
        if index>=10:
            result['skipped']=len(paths)-index
            break
        try:
            status=send_file(uid,path,token,caption if index==0 else '')
        except Exception:
            status='failed'
        result[status if status in result else 'failed']+=1
        if status=='too_large':
            try:size=Path(path).stat().st_size/1_000_000
            except OSError:size=0
            try:send_message(uid,f'اكتمل التحميل على اللاب ✅ لكن الملف حجمه {size:.1f} MB، أكبر من حد Telegram للبوتات (50 MB)، فمش هقدر أبعته هنا. هتلاقيه في مجلد الحفظ على اللاب.',token)
            except Exception:pass
    if result['failed']:
        try:send_message(uid,'اكتمل التحميل على اللاب ✅ لكن إرسال الملف إلى Telegram فشل. هتلاقي الملف في مجلد الحفظ على اللاب.',token)
        except Exception:pass
    if result['skipped']:
        try:send_message(uid,f"بعت أول 10 ملفات، وباقي {result['skipped']} ملف موجودين على اللاب في مجلد الحفظ.",token)
        except Exception:pass
    if not paths:
        try:send_message(uid,'اكتمل التحميل على اللاب ✅',token)
        except Exception:pass
    return result

BOT_HELP=('أهلًا 👋 ابعتلي رابط فيديو وأنا أنزّله على اللاب وأبعتلك الملف هنا (لحد 50 MB).\n\n'
'خيارات مع الرابط، اكتبها قبل الرابط أو بعده:\n'
'• صوت — صوت فقط MP3\n• صور — صور فقط\n• 360 أو 480 أو 720 أو 1080 — أقصى جودة\n• أفضل — أعلى جودة (الافتراضي)\n\n'
'أوامر:\n/help — المساعدة دي\n/status — حالة التحميلات\n/cancel — إلغاء آخر تحميل من البوت\n\n'
'مثال: صوت https://…\nمثال: 720 https://…')
def parse_bot_text(text):
    """Parse one owner message into an action dict, or None.
    Commands: /help /start /status /cancel. Otherwise the first valid
    URL in the text, with simple option words around it."""
    text=str(text or '').strip()
    if not text:return None
    low=text.lower()
    command=low.split()[0].split('@')[0] if low.startswith('/') else ''
    if command in ('/help','/start'):return dict(type='help')
    if command=='/status':return dict(type='status')
    if command=='/cancel':return dict(type='cancel')
    url=''
    for token in re.split(r'\s+',text):
        token=token.strip('<>()[]{}"\'.,')
        if valid(token):url=token;break
    if not url:return None
    words=set(re.split(r'[\s,،]+',low))
    fmt='MP4';height=0
    if words & {'صوت','audio','mp3'}:fmt='MP3'
    elif words & {'صور','photos','photo'}:fmt='Photos'
    for h in (360,480,720,1080,1440,2160):
        if str(h) in words or f'{h}p' in words:height=h
    if fmt in ('MP3','Photos'):height=0
    return dict(type='url',url=url,fmt=fmt,height=height)
def set_bot_commands(token=None):
    token=_bot_token(token)
    if not token:return False
    _telegram_call(token,'setMyCommands',{'commands':json.dumps([
        {'command':'help','description':'المساعدة وخيارات التحميل'},
        {'command':'status','description':'حالة التحميلات'},
        {'command':'cancel','description':'إلغاء آخر تحميل من البوت'}])})
    return True

def messages(uid,offset):
    token=_bot_token(None)
    if not uid.isdecimal() or not token:raise ValueError('Telegram ID / token')
    try:
        reply=requests.get('https://api.telegram.org/bot'+token+'/getUpdates',params=dict(offset=offset,timeout=10),timeout=20).json()
        if not reply.get('ok'):raise ValueError('Telegram connection failed')
        results=reply.get('result') or []
    except ValueError:raise
    except Exception:raise ValueError('Telegram connection failed') from None
    actions=[]
    for item in results:
        try:
            offset=max(offset,int(item.get('update_id',offset-1))+1)
            msg=item.get('message') or {}
            chat=msg.get('chat') or {}
            sender=msg.get('from') or {}
            # Owner-only, private chat only: anyone else is ignored.
            if str(sender.get('id'))!=uid or chat.get('type')!='private':continue
            action=parse_bot_text(msg.get('text'))
            if not action:continue
            if action['type']=='url':
                import ipaddress,socket
                try:
                    if not all(ipaddress.ip_address(x[4][0]).is_global for x in socket.getaddrinfo(urlsplit(action['url']).hostname,443)):continue
                except Exception:continue
            actions.append(action)
        except Exception:
            continue
    return offset,actions
