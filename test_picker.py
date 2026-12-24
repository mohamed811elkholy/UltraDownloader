import tempfile,os
from pathlib import Path
os.environ['ULTRA_DATA']=tempfile.mkdtemp()
exec(Path('main.py').read_text(encoding='utf8').split("if '--smoke'")[0])
from PySide6.QtTest import QTest
for dark in [False,True]:
    win.dark.setChecked(dark)
    QTest.qWait(300)
    for box in [win.fmt,win.quality]:
        box.setCurrentIndex(0)
        QTest.mouseClick(box,Qt.LeftButton,Qt.NoModifier,QPoint(22,box.height()//2))
        QTest.qWait(130)
        assert box.view().isVisible()
        QTest.keyClick(box.view(),Qt.Key_Down)
        QTest.keyClick(box.view(),Qt.Key_Return)
        QTest.qWait(100)
        assert box.currentIndex()==1
        print(dark,box.currentText(),flush=True)
win.quitApp()
