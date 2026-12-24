import os,tempfile
from pathlib import Path
os.environ['ULTRA_DATA']=tempfile.mkdtemp()
exec(Path('main.py').read_text(encoding='utf8').split("if '--smoke'")[0])
def capture():
    win.showPath('C:/Downloads/Ultra')
    win.grab().scaledToWidth(940,Qt.SmoothTransformation).save('preview.png')
    win.more.click()
    win.dark.click()
    app.processEvents()
    win.grab().scaledToWidth(940,Qt.SmoothTransformation).save('night.png')
    win.quitApp()
QTimer.singleShot(700,capture)
app.exec()
