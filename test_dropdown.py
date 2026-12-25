import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6.QtWidgets import QApplication,QMainWindow,QWidget
from PySide6.QtCore import Qt,QPoint,QRect
from PySide6.QtGui import QFont
from PySide6.QtTest import QTest
import appearance as style

app=QApplication.instance() or QApplication([])
font=QFont('DejaVu Sans');font.setPixelSize(17);app.setFont(font)

def make_picker(parent,y,descriptions=True):
    values=['MP4','MKV','WEBM','MP3','WAV','Photos']
    descs=['فيديو متوافق مع كل الأجهزة','أعلى جودة وحاويات متقدمة','فيديو ويب خفيف',
           'صوت فقط','صوت خام بدون ضغط','صور المنشور'] if descriptions else None
    picker=style.Picker(descs)
    picker.addItems(values)
    picker.setParent(parent)
    picker.setGeometry(300,y,220,46)
    picker.setLayoutDirection(Qt.RightToLeft)
    return picker

def bounds(win):
    return QRect(win.mapToGlobal(QPoint(0,0)),win.size())

win=QMainWindow();win.resize(620,460);win.move(40,30)
page=QWidget(win);win.setCentralWidget(page)
win.show();app.processEvents()

# MP4 is the first/default choice and the popup uses the app font size.
picker=make_picker(page,390)
assert picker.currentText()=='MP4'
assert picker.font().pixelSize()>=16
assert picker.view().font().pixelSize()>=16

def assert_down_full(picker):
    # Always downward at full natural size: never shrunk to the
    # room below, never flipped upward, no internal scrolling --
    # even near the bottom of a small window.
    picker.showPopup();app.processEvents()
    popup=picker.view();geo=popup.geometry()
    field_bottom=picker.mapToGlobal(QPoint(0,0)).y()+picker.height()
    full=picker.count()*picker.rowHeight+2*style.ChoiceRow.INSET
    assert geo.top()>field_bottom,('must open down',geo,field_bottom)
    assert geo.height()==full,('must keep full size',geo,full)
    assert popup.verticalScrollBar().maximum()==0
    return popup,geo

# Near the bottom of a small app window: still down, full size.
popup,geo=assert_down_full(picker)
# Transparent corners: no square background behind the rounded island.
image=popup.grab().toImage()
for x,y in [(0,0),(image.width()-1,0),(0,image.height()-1),(image.width()-1,image.height()-1)]:
    assert image.pixelColor(x,y).alpha()==0,(x,y,image.pixelColor(x,y))
assert image.pixelColor(image.width()//2,image.height()//2).alpha()>200
# The window itself is clipped to the rounded island (mask), so no
# square backing can show behind the corners on Windows either.
mask=popup.mask()
assert not mask.isEmpty()
for x,y in [(0,0),(popup.width()-1,0),(0,popup.height()-1),(popup.width()-1,popup.height()-1)]:
    assert not mask.contains(QPoint(x,y)),('corner inside mask',x,y)
assert mask.contains(QPoint(popup.width()//2,popup.height()//2))
picker.hidePopup();app.processEvents()

# Near the top, in the middle (the format field's natural position),
# and with tight room below: same downward full-size opening.
for y in (20,230,320):
    picker.move(300,y)
    assert_down_full(picker)
    picker.hidePopup();app.processEvents()

# Very short window: size unchanged, still downward.
win.resize(620,210);app.processEvents()
picker.move(300,82)
assert_down_full(picker)
picker.hidePopup();app.processEvents()

# Every other dropdown type (no descriptions) follows the same rules.
plain=make_picker(page,140,descriptions=False)
assert_down_full(plain)
plain.hidePopup();app.processEvents()

# Choosing a row with a real click applies it and closes immediately,
# with no need to press the arrow again. MP4 first, then another row.
win.resize(620,460);app.processEvents()
picker.move(300,390);picker.setCurrentIndex(1)
picker.showPopup();app.processEvents()
popup=picker.view()
index=popup.list.model().index(0,0)
QTest.mouseClick(popup.list.viewport(),Qt.LeftButton,
                 pos=popup.list.visualRect(index).center())
app.processEvents()
assert picker.currentText()=='MP4',picker.currentText()
assert not popup.isVisible(),'popup stayed open after choosing MP4'
picker.showPopup();app.processEvents()
index=popup.list.model().index(3,0)
QTest.mouseClick(popup.list.viewport(),Qt.LeftButton,
                 pos=popup.list.visualRect(index).center())
app.processEvents()
assert picker.currentText()=='MP3',picker.currentText()
assert not popup.isVisible(),'popup stayed open after choosing MP3'
picker.setCurrentIndex(0)

# Same downward full-size rule for a plain dropdown near the bottom.
plain.move(300,390)
assert_down_full(plain)
plain.hidePopup();app.processEvents()

# Same for a plain dropdown (quality/filter/sort/theme/organization).
plain.move(300,140);plain.setCurrentIndex(0)
plain.showPopup();app.processEvents()
index=plain.view().list.model().index(2,0)
QTest.mouseClick(plain.view().list.viewport(),Qt.LeftButton,
                 pos=plain.view().list.visualRect(index).center())
app.processEvents()
assert plain.currentIndex()==2 and not plain.view().isVisible()

# Clicking outside closes without changing the choice; Esc too.
picker.showPopup();app.processEvents()
QTest.mouseClick(page,Qt.LeftButton,pos=QPoint(30,30))
app.processEvents()
assert not picker.view().isVisible() and picker.currentText()=='MP4'
picker.showPopup();app.processEvents()
QTest.keyClick(picker.view().list,Qt.Key_Escape)
app.processEvents()
assert not picker.view().isVisible() and picker.currentText()=='MP4'

print('Dropdown checks passed')
