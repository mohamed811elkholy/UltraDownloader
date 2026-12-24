from engine import *
import http.server,tempfile
from functools import partial
assert identity('https://youtu.be/aqz-KE-bpKQ?t=30')==identity('https://www.youtube.com/watch?v=aqz-KE-bpKQ&si=1')==identity('https://youtube.com/shorts/aqz-KE-bpKQ')
assert not valid('http://x:99999') and not valid('bad') and not valid('https://u:p@host')
assert failure('connection reset')[1] and not failure('HTTP Error 404')[1]
assert not failure('DRM protected')[1] and not failure('No space left on device')[1]
sample=next(Path('checks').glob('flower*.mkv')).resolve()
with tempfile.TemporaryDirectory() as temp:
    folder=Path(temp)
    out=folder/'saved'
    out.mkdir()
    shutil.copy('checks/pattern.mp4',folder/'silent.mp4')
    (folder/'bad.mp4').write_bytes(b'not video')
    try:verify_media(folder/'bad.mp4','MP4')
    except ValueError:pass
    else:raise AssertionError('broken file accepted')
    assert not verify_media(folder/'silent.mp4','MP4')
    subprocess.run([str(BIN/'ffmpeg.exe'),'-v','error','-i',str(sample),'-map','0:v:0','-map','0:a:0','-c','copy','-f','dash','manifest.mpd'],cwd=temp,check=True)
    assert (folder/'init-stream0.m4s').is_file(),list(folder.iterdir())
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),partial(http.server.SimpleHTTPRequestHandler,directory=temp))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    def run(path,fmt,height=0):
        u=f'http://127.0.0.1:{server.server_port}/'+path
        o=dict(fmt=fmt,dir=str(out),height=height,group=0,clip='',items='',rate=0,subs=False,thumb=False,all=False)
        p=launch(command(u,o))
        log=p.communicate(timeout=300)[0]
        print(fmt,height,p.returncode,log[-600:],flush=True)
        if path=='missing.mp4':
            assert p.returncode and not failure(log)[1]
            return
        assert not p.returncode
        f=re.findall('^FILE (.+)',log,re.M)[-1]
        assert verify_media(f,fmt)==(path!='silent.mp4')
        return f
    f=run('manifest.mpd','MKV')
    assert run('manifest.mpd','MKV',720)!=f
    run('manifest.mpd','MP4')
    run('silent.mp4','MKV',720)
    run('missing.mp4','MP4')
    server.shutdown()
print('All reliability tests passed')
