import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtWidgets import QApplication,QMainWindow,QWidget,QVBoxLayout
from PySide6.QtCore import Qt,QPoint
from PySide6.QtGui import QFont
from PySide6.QtTest import QTest
import appearance as style

app=QApplication.instance() or QApplication([])
font=QFont('DejaVu Sans');font.setPixelSize(17);app.setFont(font)
win=QMainWindow();win.resize(520,320)
page=QWidget(win);win.setCentralWidget(page)
layout=QVBoxLayout(page)
on=style.Switch('ترجمة عربية وإنجليزية');on.setChecked(True)
off=style.Switch('قائمة / قناة')
sched=style.Switch('جدولة')
for w in (on,off,sched):
    w.setLayoutDirection(Qt.RightToLeft);layout.addWidget(w)
win.show();app.processEvents()
assert on.isChecked() and on._pos==1.0
assert not off.isChecked() and off._pos==0.0
assert on.height()>=38 and on.sizeHint().width()>120

# Clicking the label toggles; clicking the pill toggles back.
QTest.mouseClick(off,Qt.LeftButton,pos=QPoint(60,off.height()//2))
app.processEvents();assert off.isChecked()
QTest.mouseClick(off,Qt.LeftButton,pos=QPoint(off.width()-24,off.height()//2))
app.processEvents();assert not off.isChecked()

# Focus halo is rounded: corners stay (nearly) transparent.
sched.setFocus(Qt.TabFocusReason);app.processEvents()
from PySide6.QtGui import QPixmap,QRegion
from PySide6.QtWidgets import QWidget as _W
pix=QPixmap(sched.size());pix.fill(Qt.transparent)
sched.render(pix,QPoint(0,0),QRegion(sched.rect()),_W.DrawChildren)
image=pix.toImage()
for x,y in [(0,0),(image.width()-1,0),(0,image.height()-1),(image.width()-1,image.height()-1)]:
    assert image.pixelColor(x,y).alpha()<40,(x,y,image.pixelColor(x,y))

# English/LTR switch also toggles from label and pill.
en=style.Switch('Schedule');en.setLayoutDirection(Qt.LeftToRight)
layout.addWidget(en);app.processEvents()
QTest.mouseClick(en,Qt.LeftButton,pos=QPoint(24,en.height()//2))
app.processEvents();assert en.isChecked()
QTest.mouseClick(en,Qt.LeftButton,pos=QPoint(en.width()-60,en.height()//2))
app.processEvents();assert not en.isChecked()

print('Switch checks passed')
