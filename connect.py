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
    file.write_bytes(data)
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
        r=s.post('https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable',json={'name':Path(path).name},timeout=30)
        r.raise_for_status()
        with open(path,'rb') as f:
            resp=s.put(r.headers['Location'],data=f,timeout=600)
            resp.raise_for_status()
        secret('drive',cred.to_json())
def messages(uid,offset):
    token=secret('bot')
    if not uid.isdecimal() or not re.fullmatch(r'\d+:[\w-]+',token):raise ValueError('Telegram ID / token')
    try:
        reply=requests.get('https://api.telegram.org/bot'+token+'/getUpdates',params=dict(offset=offset,timeout=10),timeout=20).json()
        results=reply['result']
    except Exception:raise ValueError('Telegram connection failed') from None
    urls=[]
    for item in results:
        offset=item['update_id']+1
        msg=item.get('message',{})
        u=msg.get('text','').strip()
        if str(msg.get('from',{}).get('id'))==uid and msg['chat']['type']=='private' and valid(u):
            import ipaddress,socket
            try:
                if all(ipaddress.ip_address(x[4][0]).is_global for x in socket.getaddrinfo(urlsplit(u).hostname,443)):urls.append(u)
            except Exception:pass
    return offset,urls
