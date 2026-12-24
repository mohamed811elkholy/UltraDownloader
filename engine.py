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
    return url.partition('#')[0]
def check_folder(folder):
    path=Path(folder)
    path.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(path).free<16*1024*1024:raise OSError('No space left on device')

def verify_media(file,fmt):
    path=Path(file)
    if not path.is_file() or not path.stat().st_size:raise ValueError('Empty or missing output')
    if path.suffix.lower()!='.'+fmt.lower():raise ValueError('Unexpected output format: '+path.suffix)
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
      ('timed out|timeout|connection|network|resolve|temporarily unavailable','تعذّر الاتصال بالمصدر.','Network or source unavailable.',True)]
    for pattern,arabic,english,retry in rules:
        if re.search(pattern,msg,re.I):return (arabic if ar else english),retry
    return ('تعذّر التحميل. راجع التفاصيل.' if ar else 'Download failed. See details.'),True
def base():
    return [str(BIN/'yt-dlp.exe'),'--ignore-config','--no-color','--encoding','utf-8','--ffmpeg-location',str(BIN),'--js-runtimes','deno:'+str(BIN/'deno.exe'),'--socket-timeout','18','--retries','4','--fragment-retries','5']
def command(u,o):
    a=base()+['--newline','--continue','--no-overwrites','--windows-filenames','--trim-filenames','145','--abort-on-unavailable-fragments','--no-simulate','--progress','--progress-template','download:PROG %(progress._percent_str)s | %(progress._total_bytes_str)s %(progress._total_bytes_estimate_str)s | %(progress._speed_str)s | ETA %(progress._eta_str)s','--print','before_dl:NAME %(title)s','--print','after_move:FILE %(filepath)s']
    folder=['','%(extractor_key)s/','%(channel,uploader|Other)s/'][o['group']]
    fmt=o['fmt']
    variant=fmt+('-'+str(o['height'])+'p' if o['height'] and fmt not in ('MP3','WAV') else '')
    if o['clip']:variant+=' '+o['clip'].replace(':','_')
    key=hashlib.sha256(identity(u,o['all']).encode()).hexdigest()[:10]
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
def inspect_url(u,playlist):
    a=base()+['--no-warnings','-J']+(['--flat-playlist','--yes-playlist'] if playlist else ['--no-playlist'])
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
