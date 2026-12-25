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
    with lock:
        cred=Credentials.from_authorized_user_info(json.loads(secret('drive')))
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
def messages(uid,offset):
    token=secret('bot')
    if not uid.isdecimal() or not re.fullmatch(r'\d+:[\w-]+',token):raise ValueError('Telegram ID / token')
    try:
        reply=requests.get('https://api.telegram.org/bot'+token+'/getUpdates',params=dict(offset=offset,timeout=10),timeout=20).json()
        results=reply['result']
    except Exception:raise ValueError('Telegram connection failed') from None
    urls=[]
    for item in results:
        try:
            offset=item['update_id']+1
            msg=item.get('message') or {}
            u=str(msg.get('text') or '').strip()
            chat=msg.get('chat') or {}
            sender=msg.get('from') or {}
            if str(sender.get('id'))==uid and chat.get('type')=='private' and valid(u):
                import ipaddress,socket
                try:
                    if all(ipaddress.ip_address(x[4][0]).is_global for x in socket.getaddrinfo(urlsplit(u).hostname,443)):urls.append(u)
                except Exception:pass
        except Exception:
            continue
    return offset,urls
