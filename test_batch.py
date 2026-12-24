import tempfile,os
from pathlib import Path
os.environ['ULTRA_DATA']=tempfile.mkdtemp()
exec(Path('main.py').read_text(encoding='utf8').split("if '--smoke'")[0])
win.timer.stop()
win.urls.setPlainText('bad\nhttps://youtu.be/aqz-KE-bpKQ\nhttps://www.youtube.com/watch?v=aqz-KE-bpKQ')
win.add(True)
assert len(win.jobs)==1 and win.urls.toPlainText()=='bad'
win.jobs[1]['state']=1
win.receive(('end',1,'ERROR: HTTP Error 404'))
assert win.jobs[1]['state']==4
win.jobs[1]['state']=1
win.receive(('end',1,'Connection timed out'))
assert win.jobs[1]['state']==0 and win.jobs[1]['at']>time.time()
win.jobs[1]['state']=1
win.receive(('silent',1,True))
win.receive(('end',1,''))
assert 'صوت' in win.jobs[1]['detail']
print('Mixed batch, duplicate, permanent/transient error and no-audio notices passed',flush=True)
win.quitApp()
