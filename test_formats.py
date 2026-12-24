from engine import *
import http.server
out=Path('checks').resolve()
class Sample(http.server.SimpleHTTPRequestHandler):
    def translate_path(self,path):
        return str(next(out.glob('flower*.mkv')))
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Sample)
threading.Thread(target=server.serve_forever,daemon=True).start()
u=f'http://127.0.0.1:{server.server_port}/sample.mkv'
for fmt in ['MP3','WAV','MP4']:
    o=dict(dir=str(out/fmt),fmt=fmt,height=0,group=0,clip='00:00:00-00:00:02' if fmt=='MP4' else '',items='',rate=0,subs=False,thumb=False,all=False)
    p=launch(command(u,o))
    s=p.communicate()[0]
    print(fmt,p.returncode,s[-300:],flush=True)
    for f in re.findall('^FILE (.+)',s,re.M):
        subprocess.run([str(BIN/'ffprobe.exe'),'-v','error','-show_entries','format=duration:stream=codec_name',f],check=True)
server.shutdown()
