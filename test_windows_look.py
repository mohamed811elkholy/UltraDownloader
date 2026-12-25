import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from pathlib import Path
from PySide6.QtWidgets import QApplication,QMainWindow,QWidget,QHBoxLayout,QCalendarWidget
from PySide6.QtCore import Qt,QDate,QDateTime,QTime,QPoint
from PySide6.QtTest import QTest
import appearance as style

app=QApplication.instance() or QApplication([])
style.typography(app,Path('.'),True)
# Fusion is forced, not the Windows native style.
assert 'fusion' in app.style().objectName().lower(),app.style().objectName()

win=QMainWindow();win.resize(900,600)
page=QWidget(win);win.setCentralWidget(page)
row=QHBoxLayout(page)
sched=style.Switch('جدولة');sched.setChecked(True)
sched.setLayoutDirection(Qt.RightToLeft)
field=style.DateTimeField(True)
row.addWidget(sched);row.addWidget(field,1)
win.show();app.processEvents()

# Switch keeps its natural width in a stretched row: no long frame.
assert sched.width()==sched.sizeHint().width(),(sched.width(),sched.sizeHint())
assert sched.width()<220,sched.width()
assert field.width()>sched.width()

# Custom calendar: no QCalendarWidget anywhere in the field/popup.
assert not field.findChildren(QCalendarWidget)
assert not field.popup.findChildren(QCalendarWidget)
field.setDateTime(QDateTime(QDate(2026,12,25),QTime(14,2)))
field.toggle();app.processEvents()
assert field.popup.isVisible()
# Arabic month/weekday names in the Arabic UI, never December/Sat.
assert 'ديسمبر' in field.popup.title.text(),field.popup.title.text()
assert 'December' not in field.popup.title.text()
# Pick the 26th and confirm the value follows.
start=field.popup.first_cell()
idx=start.daysTo(QDate(2026,12,26))
QTest.mouseClick(field.popup.days[idx],Qt.LeftButton)
app.processEvents()
assert field.dateTime().date()==QDate(2026,12,26),field.dateTime()
assert field.text().startswith('2026-12-26')
# Month navigation works and stays Arabic.
field.popup.next.click();app.processEvents()
assert 'يناير' in field.popup.title.text(),field.popup.title.text()
field.popup.prev.click();app.processEvents()
assert 'ديسمبر' in field.popup.title.text()
field.popup.hide()

# English field uses English names.
en=style.DateTimeField(False)
en.setDateTime(QDateTime(QDate(2026,12,25),QTime(9,30)))
en.popup.refresh()
assert 'December' in en.popup.title.text()

print('Windows-look checks passed')
