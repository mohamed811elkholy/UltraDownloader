import sys,os,subprocess,json,re,time,threading,sqlite3
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
import hashlib,shutil
ROOT=Path(getattr(sys,'_MEIPASS',Path(__file__).parent))
BIN=ROOT/'bin'
DATA=Path(os.getenv('ULTRA_DATA') or Path(os.environ['LOCALAPPDATA'])/'UltraDownloader')
DATA.mkdir(parents=True,exist_ok=True)
def valid(u):
    try:
        p=urlsplit(u)
        return bool(p.scheme in ('http','https') and p.hostname and p.username is None and (p.port is None or p.port>0) and not re.search(r'[\s\x00-\x1f\\]',u))
    except ValueError:return False
def identity(url,playlist=False):
    p=urlsplit(url)
    if not playlist and p.hostname in ('youtu.be','www.youtube.com','youtube.com','m.youtube.com','music.youtube.com'):
        video=parse_qs(p.query).get('v',[''])[0]
        if p.hostname=='youtu.be' or p.path.startswith(('/shorts/','/embed/','/live/')):
            video=p.path.rstrip('/').split('/')[-1]
        if re.fullmatch(r'[\w-]{11}',video):return 'youtube:'+video
    host=(p.hostname or '').lower()
    m=re.search(r'/(?:video|photo)/(\d+)',p.path)
    if host.endswith('tiktok.com') and m:return 'tiktok:'+m.group(1)
    m=re.search(r'/(?:reel|p|tv)/([\w-]+)',p.path)
    if host.endswith('instagram.com') and m:return 'instagram:'+m.group(1)
    m=re.search(r'/status/(\d+)',p.path)
    if host in ('x.com','twitter.com','www.x.com','www.twitter.com') and m:return 'x:'+m.group(1)
    video=parse_qs(p.query).get('v',[''])[0]
    m=re.search(r'/(?:reel|videos?)/(\d+)',p.path)
    if host.endswith('facebook.com') and (video.isdigit() or m):return 'facebook:'+(video if video.isdigit() else m.group(1))
    return url.partition('#')[0]
def check_folder(folder):
    path=Path(folder)
    path.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(path).free<16*1024*1024:raise OSError('No space left on device')
def safe_int(value,default,minimum=None,maximum=None):
    try:number=int(float(value))
    except (TypeError,ValueError,OverflowError):number=default
    if minimum is not None:number=max(minimum,number)
    if maximum is not None:number=min(maximum,number)
    return number
IMAGE_EXTENSIONS={'.jpg','.jpeg','.png','.webp','.gif','.avif'}
def checked_output(file,destination,fmt):
    root=Path(destination).expanduser().resolve()
    path=Path(str(file)).expanduser()
    path=(path if path.is_absolute() else root/path).resolve()
    try:path.relative_to(root)
    except ValueError:raise ValueError('Output outside destination: '+str(path)) from None
    expected=IMAGE_EXTENSIONS if fmt=='Photos' else ({'.mp3','.wav','.m4a','.opus','.ogg','.flac'} if fmt in ('MP3','WAV') else {'.mkv','.mp4','.webm','.mov','.avi','.m4v','.ts'})
    if path.suffix.lower() not in expected:raise ValueError('Unexpected output format: '+path.suffix)
    if not path.is_file() or not path.stat().st_size:raise ValueError('Empty or missing output')
    return str(path)
def normalize_job(raw,now=None):
    try:job=json.loads(raw) if isinstance(raw,(str,bytes)) else raw
    except (TypeError,ValueError):return None
    if not isinstance(job,dict) or not isinstance(job.get('url'),str) or not job['url']:return None
    opts=job.get('opts') if isinstance(job.get('opts'),dict) else {}
    defaults=dict(dir=str(Path.home()/'Downloads'/'Ultra'),group=1,rate=0,fmt='MKV',height=0,subs=False,thumb=False,all=False,items='',clip='',cookies='')
    defaults.update({k:v for k,v in opts.items() if k in defaults})
    defaults['dir']=str(defaults['dir'] or Path.home()/'Downloads'/'Ultra')
    defaults['group']=safe_int(defaults['group'],1,0,2)
    defaults['rate']=safe_int(defaults['rate'],0,0,999999)
    defaults['height']=safe_int(defaults['height'],0,0,4320)
    if defaults['fmt'] not in ('MKV','MP4','WEBM','MP3','WAV','Photos'):defaults['fmt']='MKV'
    for key in ('subs','thumb','all'):defaults[key]=bool(defaults[key])
    for key in ('items','clip'):defaults[key]=str(defaults[key] or '')
    if defaults['cookies'] not in ('','chrome','edge','firefox'):defaults['cookies']=''
    state=safe_int(job.get('state'),4,0,4)
    if state==1:state=0
    try:at=float(job.get('at'))
    except (TypeError,ValueError,OverflowError):at=time.time() if now is None else now
    return dict(url=job['url'],opts=defaults,title=str(job.get('title') or job['url']),state=state,at=at,detail=str(job.get('detail') or ''),file=str(job.get('file') or ''),tries=safe_int(job.get('tries'),0,0,99),error=str(job.get('error') or ''),silent=bool(job.get('silent')),partial=str(job.get('partial') or ''))

def verify_media(file,fmt):
    path=Path(file)
    if not path.is_file() or not path.stat().st_size:raise ValueError('Empty or missing output')
    allowed={'.mp3','.wav','.m4a','.opus','.ogg','.flac'} if fmt in ('MP3','WAV') else {'.mkv','.mp4','.webm','.mov','.avi','.m4v','.ts'}
    if path.suffix.lower() not in allowed:raise ValueError('Unexpected output format: '+path.suffix)
    result=subprocess.run([str(BIN/'ffprobe.exe'),'-v','error','-show_entries','stream=codec_type,codec_name:stream_disposition=attached_pic:format=duration','-of','json',str(path)],capture_output=True,encoding='utf8',errors='replace',timeout=90,creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:raise ValueError('Unreadable media: '+result.stderr[-300:])
    data=json.loads(result.stdout)
    tracks={s.get('codec_type') for s in data.get('streams',[]) if s.get('codec_name') and not s.get('disposition',{}).get('attached_pic')}
    if ('audio' if fmt in ('MP3','WAV') else 'video') not in tracks:raise ValueError('Required stream missing')
    if data.get('format',{}).get('duration')=='0.000000':raise ValueError('Unreadable media: zero duration')
    return 'audio' in tracks

def failure(msg,ar=True):
    rules=[
      ('no space left|disk full|not enough space|winerror 112','المساحة غير كافية. حرّر مساحة ثم استأنف التحميل.','Free disk space and resume.',False),
      ('permission denied|access is denied|winerror 5|winerror 32','تعذّرت الكتابة. راجع المجلد وأغلق الملف المفتوح.','Check folder permissions and close the file.',False),
      ('drm|protected content','المحتوى محمي ولا يمكن تنزيله.','Protected media cannot be downloaded.',False),
      ('private video|sign in|login required|members.only|http error 401|geo.restricted|not available in your country','المحتوى يتطلب صلاحية أو غير متاح في منطقتك.','Access or regional restriction.',False),
      ('unsupported url|invalid url|http error 404|video unavailable','الرابط غير مدعوم أو المحتوى غير متاح.','Unsupported link or unavailable media.',False),
      ('requested format|no video formats|unexpected output format|not supported in container|could not write header','الصيغة أو الدقة غير متاحة. جرّب MKV وأفضل جودة.','Try MKV with Best quality.',False),
      ('unreadable media|empty or missing output|required stream missing','لم يجتز الملف فحص الوسائط. راجع الملف قبل إعادة التحميل.','Output validation failed. Check the file before retrying.',False),
      ('http error 429|too many requests','الموقع يطلب الانتظار. حاول لاحقًا.','Rate limited. Try later.',False),
      ('could not copy.*cookie|failed to decrypt|cookie.*database|dpapi|browser.*locked','مقدرناش نقرأ كوكيز المتصفح. اقفل المتصفح خالص وجرّب تاني، أو اختار متصفح تاني من الإعدادات.','Could not read browser cookies. Close the browser fully and retry, or pick another browser in Settings.',False),
      ('ffmpeg.*not found|ffprobe.*not found|ffmpeg is not installed','مكوّن ffmpeg ناقص من مجلد bin. أعد تثبيت البرنامج أو رجّع ملفات bin الأصلية.','ffmpeg is missing from the bin folder. Reinstall the app or restore the original bin files.',False),
      ('unrecognized arguments|no such option|please update yt-dlp|yt-dlp.*outdated','محرك yt-dlp قديم أو غير متوافق. حدّثه من الإعدادات وجرّب تاني.','yt-dlp is outdated or incompatible. Update it in Settings and retry.',False),
      ('impersonate target|no impersonate|curl_cffi','محرك التحميل ناقصه مكوّن محاكاة المتصفح. حدّث yt-dlp من الإعدادات.','yt-dlp impersonation support is missing. Update yt-dlp in Settings.',False),
      ('no video found|cannot parse data|only available for registered|age-restricted|requires authentication|login required|sign in to|check if this post is accessible|fresh cookies|cookies are no longer valid|login to access|this content isn.t available|content not available','الموقع طالب تسجيل دخول أو المحتوى خاص. افتح الرابط في المتصفح وانت مسجل دخول، ولو اشتغل فالتحميل محتاج كوكيز حسابك.','The site requires login or the post is private. Open it signed-in in your browser; downloading it needs your account cookies.',False),
      ('http error 403|http error 412|forbidden|ip address is blocked|blocked|captcha|verify you are human|unexpected response|unable to extract webpage|unable to download api page|sign in to confirm you.re not a bot','الموقع حظر الطلب أو طالب تحقق. حدّث yt-dlp من الإعدادات وجرّب تاني، ولو استمر فالموقع مانع التحميل من غير تسجيل دخول.','The site blocked the request or wants verification. Update yt-dlp in Settings and retry; if it persists, the site requires a signed-in session.',False),
      ('unable to download webpage|http error 5\\d\\d|temporarily unavailable','المصدر مش بيرد دلوقتي.','The source is not responding right now.',True),
      ('timed out|timeout|connection|network|resolve','تعذّر الاتصال بالمصدر. اتأكد من النت واقفل أي VPN وجرّب تاني.','Could not reach the source. Check your connection, turn off any VPN, and retry.',True)]
    for pattern,arabic,english,retry in rules:
        if re.search(pattern,msg,re.I):
            summary=arabic if ar else english
            code=re.search(r'http error (\d{3})',msg,re.I)
            if code and code.group(1) not in summary:summary+=f" (HTTP {code.group(1)})"
            return summary,retry
    return ('تعذّر التحميل. افتح «تفاصيل» لعرض خطأ yt-dlp الحقيقي، وحدّث yt-dlp من الإعدادات لو استمر.' if ar else 'Download failed. Open Details for the real yt-dlp error, and update yt-dlp in Settings if it persists.'),False
def base():
    return [str(BIN/'yt-dlp.exe'),'--ignore-config','--no-color','--encoding','utf-8','--ffmpeg-location',str(BIN),'--js-runtimes','deno:'+str(BIN/'deno.exe'),'--socket-timeout','30','--retries','4','--fragment-retries','5']
CHROME_UA='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36'
def site_host(u):
    host=(urlsplit(u).hostname or '').lower()
    return host=='fb.watch' or host.endswith(('.tiktok.com','.facebook.com','.instagram.com','.twitter.com')) or host in ('tiktok.com','facebook.com','instagram.com','x.com','www.x.com','twitter.com')
def site_args(u,variant=0,cookies=''):
    args=[]
    if site_host(u):
        if variant==1 and not cookies:
            # TikTok/X WAF workaround: recent desktop Chrome UA + Referer.
            # Skipped with cookies: a logged-in session is tied to the exact
            # browser UA it came from, and a fixed UA can itself cause 403.
            origin='https://'+(urlsplit(u).hostname or 'www.tiktok.com')+'/'
            args+=['--add-headers','User-Agent:'+CHROME_UA,'--add-headers','Referer:'+origin]
        elif variant!=2:
            args+=['--impersonate','chrome']
        if host_is_tiktok(u):
            args+=['--retries','2','--extractor-retries','1']
    if cookies in ('chrome','edge','firefox'):
        args+=['--cookies-from-browser',cookies]
    return args
def host_is_tiktok(u):
    host=(urlsplit(u).hostname or '').lower()
    return host=='tiktok.com' or host.endswith('.tiktok.com')
def download_variants(u,cookies=''):
    if host_is_tiktok(u):return [0,2] if cookies else [0,1,2]
    if site_host(u):return [0] if cookies else [0,1]
    return [0]
def output_key(u,o):
    return hashlib.sha256(identity(u,o['all']).encode()).hexdigest()[:10]
def existing_outputs(destination,u,o):
    root=Path(destination)
    if not root.is_dir():return []
    found=[]
    for candidate in root.rglob('*'+output_key(u,o)+'*'):
        if not candidate.is_file() or candidate.suffix.lower() in ('.part','.ytdl','.temp'):continue
        try:found.append(checked_output(candidate,root,o['fmt']))
        except Exception:continue
    return found
def error_lines(logs):
    lines=[str(x) for x in logs if str(x).strip()]
    errors=[x for x in lines if re.search(r'\bERROR\b|Traceback|Exception',x)]
    return '\n'.join(errors[-6:] or lines[-8:])
def command(u,o,variant=0):
    a=base()+site_args(u,variant,o.get('cookies',''))+['--newline','--continue','--no-overwrites','--windows-filenames','--trim-filenames','145','--abort-on-unavailable-fragments','--no-simulate','--progress','--progress-template','download:PROG %(progress._percent_str)s | %(progress._total_bytes_str)s %(progress._total_bytes_estimate_str)s | %(progress._speed_str)s | ETA %(progress._eta_str)s','--print','before_dl:NAME %(title)s','--print','after_move:FILE %(filepath)s']
    folder=['','%(extractor_key)s/','%(channel,uploader|Other)s/'][o['group']]
    fmt=o['fmt']
    variant=fmt+('-'+str(o['height'])+'p' if o['height'] and fmt not in ('MP3','WAV') else '')
    if o['clip']:variant+=' '+o['clip'].replace(':','_')
    key=output_key(u,o)
    suffix=' ['+variant+' '+key+']'
    a+=['-P',o['dir'],'-o',folder+'%(title).82s [%(id).24s]'+suffix+'.%(ext)s',
        '--retry-sleep','http:exp=1:15','--retry-sleep','fragment:exp=1:12','--progress-delta','0.5']
    if fmt in ('MP3','WAV'):a+=['-f','ba/b','-x','--audio-format',fmt.lower(),'--audio-quality','0']
    else:
        h=o['height']
        filt=f'[height<=?{h}]' if h else ''
        f='bv*'+filt+'+ba/b'+filt+'/bv'+filt
        if fmt=='MP4':
            f='bv[ext=mp4]'+filt+'+ba[ext=m4a]/b[ext=mp4]'+filt+'/'+f
        if fmt=='WEBM':f='bv[ext=webm]'+filt+'+ba[ext=webm]/b[ext=webm]'+filt+'/bv[ext=webm]'+filt
        a+=['-f',f,'-S','res,fps,hdr,br','--merge-output-format',fmt.lower(),'--remux-video',fmt.lower()]
    if o['subs']:a+=['--write-subs','--sub-langs','ar.*,en.*']
    if o['thumb']:a+=['--write-thumbnail']
    if o['items']:a+=['-I',o['items']]
    if o['clip']:a+=['--download-sections','*'+o['clip']]
    if o['rate']:a+=['-r',str(o['rate'])+'K']
    return a+['--yes-playlist' if o['all'] else '--no-playlist','--',u]
def launch(args):
    return subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf8',errors='replace',creationflags=subprocess.CREATE_NO_WINDOW,env=dict(os.environ,PATH=str(BIN)+os.pathsep+os.environ['PATH']))
def stop(p):
    if p and p.poll() is None:
        subprocess.run(['taskkill','/T','/F','/PID',str(p.pid)],creationflags=subprocess.CREATE_NO_WINDOW,capture_output=True)
def sizes(n):return f'{n/1048576:.1f} MB' if n else '—'
def inspect_url(u,playlist,cookies=''):
    a=base()+site_args(u,0,cookies)+['--no-warnings','-J']+(['--flat-playlist','--yes-playlist'] if playlist else ['--no-playlist'])
    p=launch(a+['--',u])
    try:s=p.communicate(timeout=300 if playlist else 120)[0]
    except subprocess.TimeoutExpired:
        stop(p)
        raise ValueError('Analysis timed out')
    if p.returncode:raise ValueError(s[-800:])
    d=json.loads(s)
    rows=[]
    for i,e in enumerate(d.get('entries') or [],1):
        if e:rows.append(f"{i}   {e.get('title')}   {e.get('duration_string','')}")
    for f in d.get('formats',[]):
        rows.append('   '.join(str(f.get(k) or '—') for k in ['format_id','ext','resolution','fps','dynamic_range','vcodec','acodec'])+'   '+(sizes(f['filesize']) if f.get('filesize') else '~'+sizes(f.get('filesize_approx'))))
    pic=None
    if valid(d.get('thumbnail') or ''):
        try:
            import requests
            with requests.get(d['thumbnail'],stream=True,timeout=6) as r:pic=r.raw.read(4000000)
        except Exception:pass
    return (str(d.get('title')),str(d.get('duration_string') or '')+'   '+sizes(d.get('filesize') or d.get('filesize_approx')),rows,pic)
