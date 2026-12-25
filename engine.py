import sys,os,subprocess,json,re,time,threading,sqlite3
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
import hashlib,shutil,math
ROOT=Path(getattr(sys,'_MEIPASS',Path(__file__).parent))
BIN=ROOT/'bin'
DATA=Path(os.getenv('ULTRA_DATA') or Path(os.getenv('LOCALAPPDATA') or Path.home())/'UltraDownloader')
try:DATA.mkdir(parents=True,exist_ok=True)
except OSError:
    DATA=Path.home()/'.ultradownloader'
    DATA.mkdir(parents=True,exist_ok=True)
def valid(u):
    try:
        p=urlsplit(u)
        return bool(p.scheme in ('http','https') and p.hostname and p.username is None and (p.port is None or p.port>0) and not re.search(r'[\s\x00-\x1f\\]',u))
    except ValueError:return False
def _host_is(host,*names):
    return any(host==n or host.endswith('.'+n) for n in names)
def identity(url,playlist=False):
    p=urlsplit(url)
    host=(p.hostname or '').lower()
    if playlist:
        lst=parse_qs(p.query).get('list',[''])[0]
        if _host_is(host,'youtube.com','youtu.be') and lst:return 'youtube-playlist:'+lst
    if not playlist and _host_is(host,'youtube.com','youtu.be'):
        video=parse_qs(p.query).get('v',[''])[0]
        if host=='youtu.be' or p.path.startswith(('/shorts/','/embed/','/live/','/clip/')):
            video=p.path.rstrip('/').split('/')[-1]
        if re.fullmatch(r'[\w-]{11}',video):return 'youtube:'+video
    m=re.search(r'/(?:video|photo)/(\d+)',p.path)
    if _host_is(host,'tiktok.com') and m:return 'tiktok:'+m.group(1)
    m=re.search(r'/(?:reel|reels|p|tv)/([\w-]+)',p.path)
    if _host_is(host,'instagram.com') and m:return 'instagram:'+m.group(1)
    m=re.search(r'/status/(\d+)',p.path)
    if _host_is(host,'x.com','twitter.com') and m:return 'x:'+m.group(1)
    video=parse_qs(p.query).get('v',[''])[0]
    m=re.search(r'/(?:reel|videos?)/(\d+)',p.path)
    if _host_is(host,'facebook.com') and (video.isdigit() or m):return 'facebook:'+(video if video.isdigit() else m.group(1))
    # Share/short links cannot be resolved to the canonical id offline;
    # normalise them (host+path, no tracking) so the same share link at
    # least dedupes against itself.
    from urllib.parse import parse_qsl,urlencode
    keep=[(k,v) for k,v in parse_qsl(p.query) if not k.startswith('utm_') and k not in ('fbclid','igsh','igshid','si','feature','sender_device','is_from_webapp','s','t')]
    query=('?'+urlencode(keep)) if keep else ''
    return f'{p.scheme}://{host}{p.path.rstrip("/") or "/"}{query}'
def check_folder(folder):
    path=Path(folder).expanduser()
    if path.exists() and not path.is_dir():raise OSError('Permission denied: save path is not a folder')
    try:path.mkdir(parents=True,exist_ok=True)
    except OSError as e:raise OSError('Permission denied: cannot create save folder') from e
    try:free=shutil.disk_usage(path).free
    except OSError:free=None
    if free is not None and free<64*1024*1024:raise OSError('No space left on device')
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
    if not isinstance(job,dict) or not isinstance(job.get('url'),str) or not valid(job['url']):return None
    opts=job.get('opts') if isinstance(job.get('opts'),dict) else {}
    defaults=dict(dir=str(Path.home()/'Downloads'/'Ultra'),group=1,rate=0,fmt='MKV',height=0,subs=False,thumb=False,all=False,items='',clip='',cookies='',insecure=False)
    defaults.update({k:v for k,v in opts.items() if k in defaults})
    defaults['dir']=str(defaults['dir']) if isinstance(defaults['dir'],str) and defaults['dir'].strip() else str(Path.home()/'Downloads'/'Ultra')
    defaults['group']=safe_int(defaults['group'],1,0,2)
    defaults['rate']=safe_int(defaults['rate'],0,0,999999)
    defaults['height']=safe_int(defaults['height'],0,0,4320)
    if defaults['fmt'] not in ('MKV','MP4','WEBM','MP3','WAV','Photos'):defaults['fmt']='MKV'
    for key in ('subs','thumb','all','insecure'):defaults[key]=bool(defaults[key])
    defaults['items']=str(defaults['items'] or '')
    if not re.fullmatch(r'[1-9]\d*(?:-[1-9]\d*)?(?:,[1-9]\d*(?:-[1-9]\d*)?)*',defaults['items']):defaults['items']=''
    defaults['clip']=str(defaults['clip'] or '')
    if not re.fullmatch(r'\d\d:[0-5]\d:[0-5]\d-\d\d:[0-5]\d:[0-5]\d',defaults['clip']) or defaults['clip'][:8]>=defaults['clip'][9:]:defaults['clip']=''
    if defaults['cookies'] not in ('','chrome','edge','firefox'):defaults['cookies']=''
    state=safe_int(job.get('state'),4,0,4)
    if state==1:state=0
    try:at=float(job.get('at'))
    except (TypeError,ValueError,OverflowError):at=time.time() if now is None else now
    if not math.isfinite(at) or not 0<=at<=4102444800:at=time.time() if now is None else now
    files=[str(x) for x in job.get('files') if isinstance(x,str) and x][:50] if isinstance(job.get('files'),list) else []
    return dict(url=job['url'],opts=defaults,title=str(job.get('title') or job['url']),state=state,at=at,detail=str(job.get('detail') or ''),file=str(job.get('file') or ''),files=files,remote=bool(job.get('remote')),tries=safe_int(job.get('tries'),0,0,99),error=str(job.get('error') or ''),silent=bool(job.get('silent')),engineRetried=bool(job.get('engineRetried')),partial=str(job.get('partial') or ''),size=safe_int(job.get('size'),0,0),speed=str(job.get('speed') or ''),eta=str(job.get('eta') or ''))

def verify_media(file,fmt):
    path=Path(file)
    if not path.is_file() or not path.stat().st_size:raise ValueError('Empty or missing output')
    allowed={'.mp3','.wav','.m4a','.opus','.ogg','.flac'} if fmt in ('MP3','WAV') else {'.mkv','.mp4','.webm','.mov','.avi','.m4v','.ts'}
    if path.suffix.lower() not in allowed:raise ValueError('Unexpected output format: '+path.suffix)
    probe=BIN/'ffprobe.exe'
    if not probe.is_file():
        import shutil as _sh
        found=_sh.which('ffprobe')
        if not found:raise ValueError('ffmpeg is not installed: ffprobe missing from bin')
        probe=Path(found)
    try:
        result=subprocess.run([str(probe),'-v','error','-show_entries','stream=codec_type,codec_name:stream_disposition=attached_pic:format=duration','-of','json',str(path)],capture_output=True,encoding='utf8',errors='replace',timeout=45,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    except subprocess.TimeoutExpired:raise ValueError('Unreadable media: ffprobe timed out') from None
    except OSError as e:raise ValueError('ffmpeg is not installed: '+str(e)) from None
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
      ('sign in to confirm you.re not a bot|verify you are human|captcha','الموقع طالب تحقق إنك مش بوت. افتح الرابط في المتصفح وكمّل التحقق، وفعّل كوكيز المتصفح من الإعدادات.','The site wants a human check. Open the link in your browser, finish it, and enable browser cookies in Settings.',False),
      ('geo.restricted|not available in your country|blocked in your country|not available from your location','المحتوى غير متاح في منطقتك.','Not available in your region.',False),
      ('certificate has expired|certificate is not yet valid|cert.*expired','شهادة الموقع منتهية أو ساعة الجهاز مش مظبوطة. فعّل ضبط الوقت التلقائي في ويندوز وجرّب تاني.','The site certificate is expired or the device clock is wrong. Enable automatic time in Windows and retry.',False),
      ('hostname mismatch|certificate.*doesn.t match|self.signed certificate|self-signed','الشهادة اللي وصلت مش بتاعة الموقع، وده بيحصل غالبًا مع VPN أو بروكسي أو فحص أنتي فيروس للاتصال. اقفل الـVPN وجرّب، ومتفعّلش تجاوز الشهادة إلا لو واثق في الشبكة.','The certificate received is not for this site, usually a VPN/proxy or antivirus HTTPS inspection. Turn off the VPN and retry; only bypass certificate checks on a network you trust.',False),
      ('unable to get local issuer|certificate verify failed|certification path','الجهاز مش قادر يتحقق من سلسلة شهادة الموقع. حدّث ويندوز وyt-dlp، واقفل فحص HTTPS في الأنتي فيروس أو الـVPN وجرّب تاني.','The device cannot verify the site certificate chain. Update Windows and yt-dlp, disable antivirus HTTPS inspection or the VPN, and retry.',False),
      ('ssl|certificate|tlsv1|handshake','مشكلة شهادة/تشفير في الاتصال بالمصدر. راجع ساعة الجهاز وأي VPN أو بروكسي.','TLS/certificate problem reaching the source. Check the device clock and any VPN/proxy.',False),
      ('name or service not known|nodename nor servname|getaddrinfo failed|failed to resolve|temporary failure in name resolution','تعذّر الوصول لاسم الموقع (DNS). اتأكد من النت وجرّب تاني.','DNS lookup failed. Check your connection and retry.',True),
      ('http error 416|requested range not satisfiable','ملف الاستئناف الجزئي غير صالح. هيتحذف ويبدأ التحميل من الأول عند الاستكمال.','The partial resume file is invalid; it will be discarded and restarted on resume.',False),
      ('winerror 206|filename or extension is too long','مسار الحفظ طويل زيادة. اختر مجلد حفظ أقرب لجذر القرص.','Save path is too long. Pick a folder closer to the drive root.',False),
      ('ffmpeg exited|postprocessing|conversion failed|error opening output','فشلت معالجة ffmpeg للملف. جرّب صيغة MKV وأفضل جودة.','ffmpeg post-processing failed. Try MKV with Best quality.',False),
      ('drm|protected content','المحتوى محمي ولا يمكن تنزيله.','Protected media cannot be downloaded.',False),
      ('private video|sign in|login required|members.only|http error 401','المحتوى يتطلب صلاحية أو غير متاح في منطقتك.','Access or regional restriction.',False),
      ('unsupported url|invalid url|http error 404|httperror: 404|video unavailable|this post is unavailable','الرابط غير مدعوم أو المحتوى غير متاح.','Unsupported link or unavailable media.',False),
      ('requested format|no video formats|unexpected output format|not supported in container|could not write header','الصيغة أو الدقة غير متاحة. جرّب MKV وأفضل جودة.','Try MKV with Best quality.',False),
      ('unreadable media|empty or missing output|required stream missing','لم يجتز الملف فحص الوسائط. راجع الملف قبل إعادة التحميل.','Output validation failed. Check the file before retrying.',False),
      ('http error 429|too many requests','الموقع يطلب الانتظار. حاول لاحقًا.','Rate limited. Try later.',False),
      ('could not copy.*cookie|failed to decrypt|cookie.*database|dpapi|browser.*locked','مقدرناش نقرأ كوكيز المتصفح. اقفل المتصفح خالص وجرّب تاني، أو اختار متصفح تاني من الإعدادات.','Could not read browser cookies. Close the browser fully and retry, or pick another browser in Settings.',False),
      ('yt-dlp.*not found|no such file or directory.*yt-dlp|winerror 2','محرك yt-dlp ناقص من مجلد bin. أعد تثبيت البرنامج أو رجّع ملفات bin الأصلية.','yt-dlp is missing from the bin folder. Reinstall the app or restore the original bin files.',False),
      ('ffmpeg.*not found|ffprobe.*not found|ffmpeg is not installed','مكوّن ffmpeg ناقص من مجلد bin. أعد تثبيت البرنامج أو رجّع ملفات bin الأصلية.','ffmpeg is missing from the bin folder. Reinstall the app or restore the original bin files.',False),
      ('unrecognized arguments|no such option|please update yt-dlp|yt-dlp.*outdated','محرك yt-dlp قديم أو غير متوافق. حدّثه من الإعدادات وجرّب تاني.','yt-dlp is outdated or incompatible. Update it in Settings and retry.',False),
      ('impersonate target|no impersonate|curl_cffi','محرك التحميل ناقصه مكوّن محاكاة المتصفح. حدّث yt-dlp من الإعدادات.','yt-dlp impersonation support is missing. Update yt-dlp in Settings.',False),
      ('no video found|cannot parse data|only available for registered|age-restricted|requires authentication|login required|sign in to|check if this post is accessible|fresh cookies|cookies are no longer valid|login to access|this content isn.t available|content not available','الموقع طالب تسجيل دخول أو المحتوى خاص. افتح الرابط في المتصفح وانت مسجل دخول، ولو اشتغل فالتحميل محتاج كوكيز حسابك.','The site requires login or the post is private. Open it signed-in in your browser; downloading it needs your account cookies.',False),
      ('http error 403|http error 412|forbidden|ip address is blocked|blocked|captcha|verify you are human|unexpected response|unable to extract webpage|unable to download api page|sign in to confirm you.re not a bot','الموقع حظر الطلب أو طالب تحقق. حدّث yt-dlp من الإعدادات وجرّب تاني، ولو استمر فالموقع مانع التحميل من غير تسجيل دخول.','The site blocked the request or wants verification. Update yt-dlp in Settings and retry; if it persists, the site requires a signed-in session.',False),
      ('unable to download webpage|http error 5\\d\\d|temporarily unavailable','المصدر مش بيرد دلوقتي.','The source is not responding right now.',True),
      ('download stalled|timed out|timeout|connection|network|resolve','تعذّر الاتصال بالمصدر. اتأكد من النت واقفل أي VPN وجرّب تاني.','Could not reach the source. Check your connection, turn off any VPN, and retry.',True)]
    for pattern,arabic,english,retry in rules:
        if re.search(pattern,msg,re.I):
            summary=arabic if ar else english
            code=re.search(r'http error (\d{3})',msg,re.I)
            if code and code.group(1) not in summary:summary+=f" (HTTP {code.group(1)})"
            return summary,retry
    return ('تعذّر التحميل. افتح «تفاصيل» لعرض خطأ yt-dlp الحقيقي، وحدّث yt-dlp من الإعدادات لو استمر.' if ar else 'Download failed. Open Details for the real yt-dlp error, and update yt-dlp in Settings if it persists.'),False
def base():
    return [str(BIN/'yt-dlp.exe'),'--ignore-config','--no-color','--encoding','utf-8','--ffmpeg-location',str(BIN),'--js-runtimes','deno:'+str(BIN/'deno.exe'),'--socket-timeout','30','--retries','4','--fragment-retries','5']
def speed_args(u):
    # Speed only, never quality: parallel fragments and HTTP chunking
    # change how bytes arrive, not which format is chosen. YouTube
    # throttles single connections, so it gets more fragments and
    # 10M chunks; TikTok serves one combined file, where extra
    # fragments do nothing and can trigger rate limits.
    host=(urlsplit(u).hostname or '').lower()
    if _host_is(host,'youtube.com','youtu.be','googlevideo.com'):
        return ['--concurrent-fragments','8','--http-chunk-size','10M']
    if _host_is(host,'tiktok.com'):
        return ['--concurrent-fragments','2']
    return ['--concurrent-fragments','6','--http-chunk-size','5M']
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
def variant_label(o):
    fmt=o['fmt']
    label=fmt+('-'+str(o['height'])+'p' if o['height'] and fmt not in ('MP3','WAV') else '')
    if o['clip']:label+=' '+o['clip'].replace(':','_')
    return label
def existing_outputs(destination,u,o):
    root=Path(destination)
    if not root.is_dir():return []
    tag='['+variant_label(o)+' '+output_key(u,o)+']'
    found=[]
    scanned=0
    patterns=['*'+output_key(u,o)+'*','*/*'+output_key(u,o)+'*']
    candidates=[]
    for pattern in patterns:
        try:candidates.extend(root.glob(pattern))
        except OSError:pass
    for candidate in candidates:
        scanned+=1
        if scanned>4000:break
        name=candidate.name
        if tag not in name:continue
        if re.search(r'\.f\d+\.|\.temp\.|\.part$|\.ytdl$',name,re.I):continue
        if not candidate.is_file():continue
        try:found.append(checked_output(candidate,root,o['fmt']))
        except Exception:continue
    return found
def error_lines(logs):
    lines=[str(x) for x in logs if str(x).strip()]
    errors=[x for x in lines if re.search(r'\bERROR\b|Traceback|Exception',x)]
    return '\n'.join(errors[-6:] or lines[-8:])
def command(u,o,variant=0):
    a=base()+speed_args(u)+(['--no-check-certificate'] if o.get('insecure') else [])+site_args(u,variant,o.get('cookies',''))+['--newline','--continue','--no-overwrites','--windows-filenames','--trim-filenames','145','--abort-on-unavailable-fragments','--no-simulate','--progress','--progress-template','download:PROG %(progress._percent_str)s | %(progress._total_bytes_str)s %(progress._total_bytes_estimate_str)s | %(progress._speed_str)s | ETA %(progress._eta_str)s','--print','before_dl:NAME %(title)s','--print','after_move:FILE %(filepath)s']
    folder=['','%(extractor_key)s/','%(channel,uploader|Other).40s/'][o['group']]
    fmt=o['fmt']
    suffix=' ['+variant_label(o)+' '+output_key(u,o)+']'
    a+=['-P',o['dir'],'-o',folder+'%(title).70s [%(id).24s]'+suffix+'.%(ext)s',
        '--retry-sleep','http:exp=1:15','--retry-sleep','fragment:exp=1:12','--progress-delta','0.5']
    if fmt in ('MP3','WAV'):a+=['-f','ba/b','-S','abr,asr','-x','--audio-format',fmt.lower(),'--audio-quality','0']
    else:
        h=o['height']
        filt=f'[height<={h}]' if h else ''
        # Strict cap first; if nothing fits under it, fall back to the
        # closest available height instead of failing outright. Unknown
        # heights are not waved through the cap.
        f='bv*'+filt+'+ba/b'+filt+'/bv'+filt
        if h:f+='/bv*+ba/b/bv'
        if fmt=='MP4':
            # Prefer H.264 + AAC inside MP4 so the file plays in Telegram
            # and on iPhone; fall back to any MP4, then to any container
            # remuxed to MP4, rather than failing.
            separate=('bv[ext=mp4][vcodec^=avc1]'+filt+'+ba[ext=m4a][acodec^=mp4a]'
               '/bv[ext=mp4][vcodec^=avc1]'+filt+'+ba[ext=m4a]'
               '/bv[ext=mp4]'+filt+'+ba[ext=m4a]')
            combined=('b[ext=mp4][vcodec^=avc1][acodec^=mp4a]'+filt
               +'/b[ext=mp4][vcodec^=avc1]'+filt)
            # TikTok: combined first, its separate audio can be the
            # music track alone without the speaker's voice.
            # Everywhere else (YouTube above all) separate first:
            # combined MP4 there is capped at low quality, so picking
            # it first would silently drop the chosen quality.
            f=(combined+'/'+separate if host_is_tiktok(u) else separate+'/'+combined)+'/b[ext=mp4]'+filt+'/'+f
        if fmt=='WEBM':
            f='bv[ext=webm]'+filt+'+ba[ext=webm]/b[ext=webm]'+filt+'/bv[ext=webm]'+filt+'/'+f
        sort='res,fps,hdr,br' if not h else f'height~{h},fps,hdr,br'
        a+=['-f',f,'-S',sort,'--merge-output-format',fmt.lower()]
        # WEBM from an MP4-only source needs a real recode; remuxing
        # H.264 into WebM is invalid and would fail after downloading.
        # No remux pass for MP4/MKV: merge-output-format already puts
        # the streams in the right container, and a second ffmpeg pass
        # only costs time. WEBM from an MP4-only source needs recode.
        if fmt=='WEBM':a+=['--recode-video','webm']
    if o['subs']:a+=['--write-subs','--write-auto-subs','--sub-langs','ar.*,en.*']
    if o['thumb']:a+=['--write-thumbnail']
    if o['items']:a+=['-I',o['items']]
    if o['clip']:a+=['--download-sections','*'+o['clip']]
    if o['rate']:a+=['-r',str(o['rate'])+'K']
    return a+(['--yes-playlist','--ignore-errors'] if o['all'] else ['--no-playlist'])+['--',u]
def launch(args):
    try:
        return subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf8',errors='replace',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),env=dict(os.environ,PATH=str(BIN)+os.pathsep+os.environ.get('PATH','')))
    except FileNotFoundError:
        raise ValueError('yt-dlp not found: '+str(args[0])) from None
def stop(p):
    if p and p.poll() is None:
        try:subprocess.run(['taskkill','/T','/F','/PID',str(p.pid)],creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),capture_output=True,timeout=10)
        except Exception:
            try:p.kill()
            except Exception:pass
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
    for i,e in enumerate((d.get('entries') or [])[:500],1):
        if e:rows.append(f"{i}   {e.get('title')}   {e.get('duration_string','')}")
    for f in (d.get('formats') or [])[-120:]:
        rows.append('   '.join(str(f.get(k) or '—') for k in ['format_id','ext','resolution','fps','dynamic_range','vcodec','acodec'])+'   '+(sizes(f['filesize']) if f.get('filesize') else '~'+sizes(f.get('filesize_approx'))))
    pic=None
    if valid(d.get('thumbnail') or ''):
        try:
            import ipaddress,socket,requests
            host=urlsplit(d['thumbnail']).hostname
            if all(ipaddress.ip_address(x[4][0]).is_global for x in socket.getaddrinfo(host,443)):
                with requests.get(d['thumbnail'],stream=True,timeout=6) as r:
                    if r.status_code==200 and r.headers.get('Content-Type','').startswith('image/'):
                        data=r.raw.read(2000001)
                        if len(data)<=2000000:pic=data
        except Exception:pass
    return (str(d.get('title')),str(d.get('duration_string') or '')+'   '+sizes(d.get('filesize') or d.get('filesize_approx')),rows,pic)


def ytdlp_stale(version,today=None):
    """yt-dlp versions are dates (YYYY.MM.DD); stale after 45 days."""
    m=re.match(r'(\d{4})\.(\d{1,2})\.(\d{1,2})',str(version or ''))
    if not m:return None
    import datetime
    try:released=datetime.date(int(m.group(1)),int(m.group(2)),int(m.group(3)))
    except ValueError:return None
    return ((today or datetime.date.today())-released).days>45
def parse_progress(text):
    """Parse the PROG template payload: '42.0% | 10.00MiB ~ | 1.20MiB/s | ETA 00:05'."""
    parts=[x.strip() for x in str(text).split('|')]
    out=dict(percent='',size='',speed='',eta='')
    if parts:out['percent']=parts[0].replace('~','').strip()
    if len(parts)>1:out['size']=parts[1].replace('~','').strip()
    if len(parts)>2:out['speed']=parts[2].replace('Unknown','').strip()
    if len(parts)>3:out['eta']=parts[3].replace('ETA','').replace('Unknown','').strip()
    return out
def filter_sort_jobs(jobs,needle='',state=None,sort='newest',queue_only=False):
    needle=str(needle or '').lower()
    ids=[i for i,j in jobs.items()
         if (not queue_only or j['state']!=3 or state==3)
         and (state is None or j['state']==state)
         and (not needle or needle in (j['url']+' '+j['title']).lower())]
    if sort=='oldest':ids.sort()
    elif sort=='title':ids.sort(key=lambda i:jobs[i]['title'].lower())
    elif sort=='state':ids.sort(key=lambda i:(jobs[i]['state'],-i))
    else:ids.sort(reverse=True)
    return ids
