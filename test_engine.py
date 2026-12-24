from engine import *
import http.server
out=Path('checks').resolve()
out.mkdir(exist_ok=True)
o=dict(dir=str(out),fmt='MKV',height=0,group=0,clip='',items='',rate=0,subs=False,thumb=False,all=False)
assert not valid('bad link') and not valid('file:///C:/')
def run(u):
    p=launch(command(u,o))
    log=p.communicate()[0]
    print(u,p.returncode,log[-500:],flush=True)
    for f in re.findall('^FILE (.+)',log,re.M):
        subprocess.run([str(BIN/'ffprobe.exe'),'-v','error','-show_entries','stream=codec_name,duration',f],check=True)
    return p.returncode
assert not run('https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4')
subprocess.run([str(BIN/'ffmpeg.exe'),'-loglevel','error','-y','-f','lavfi','-i','testsrc2=size=640x360:rate=30','-t','8',str(out/'pattern.mp4')],check=True)
class Handler(http.server.SimpleHTTPRequestHandler):
    fail=True
    def copyfile(self,source,output):
        if Handler.fail:
            Handler.fail=False
            output.write(source.read(16000))
            self.close_connection=True
        else:super().copyfile(source,output)
s=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler)
threading.Thread(target=s.serve_forever,daemon=True).start()
u=f'http://127.0.0.1:{s.server_port}/checks/pattern.mp4'
assert not run(u)
print(inspect_url(u,False)[:3])
s.shutdown()
