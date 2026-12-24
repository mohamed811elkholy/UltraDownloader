import sys,os,subprocess,json,re,time,threading,sqlite3
from pathlib import Path
from urllib.parse import urlsplit
ROOT=Path(getattr(sys,'_MEIPASS',Path(__file__).parent))
BIN=ROOT/'bin'
DATA=Path(os.getenv('ULTRA_DATA') or Path(os.environ['LOCALAPPDATA'])/'UltraDownloader')
DATA.mkdir(parents=True,exist_ok=True)
def valid(u):
    try:
        p=urlsplit(u)
        return p.scheme in ('http','https') and p.hostname and not p.username and not re.search(r'\s',u)
    except ValueError:return False
def base():
    return [str(BIN/'yt-dlp.exe'),'--ignore-config','--no-color','--encoding','utf-8','--ffmpeg-location',str(BIN),'--js-runtimes','deno:'+str(BIN/'deno.exe'),'--socket-timeout','18','--retries','4','--fragment-retries','5']
def command(u,o):
    a=base()+['--newline','--continue','--no-overwrites','--windows-filenames','--trim-filenames','145','--abort-on-unavailable-fragments','--no-simulate','--progress','--progress-template','download:PROG %(progress._percent_str)s | %(progress._total_bytes_str)s %(progress._total_bytes_estimate_str)s | %(progress._speed_str)s | ETA %(progress._eta_str)s','--print','before_dl:NAME %(title)s','--print','after_move:FILE %(filepath)s']
    folder=['','%(extractor_key)s/','%(channel,uploader|Other)s/'][o['group']]
    a+=['-P',o['dir'],'-o',folder+'%(title).105s [%(id)s]'+o['clip'].replace(':','_')+'.%(ext)s']
    fmt=o['fmt']
    if fmt in ('MP3','WAV'):a+=['-f','ba/b','-x','--audio-format',fmt.lower(),'--audio-quality','0']
    else:
        h=o['height']
        filt=f'[height<={h}]' if h else ''
        f='bv'+filt+'+ba/b'+filt+'/bv'+filt
        if fmt=='WEBM':f='bv[ext=webm]'+filt+'+ba[ext=webm]/b[ext=webm]'+filt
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
    s=p.communicate()[0]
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
