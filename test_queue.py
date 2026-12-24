import tempfile,os
from pathlib import Path
os.environ['ULTRA_DATA']=tempfile.mkdtemp()
exec(Path('main.py').read_text(encoding='utf8').split("if '--smoke'")[0])
from PySide6.QtTest import QTest
win.timer.stop()
win.showMaximized()
win.page(1)
table,search,filt=win.views[0]
QTest.qWait(600)
assert table.empty.isVisible()
win.grab().scaledToWidth(1040,Qt.SmoothTransformation).save('queue-empty.png')
for i,s in enumerate([3,2,0,1],1):
    win.jobs[i]=dict(title='Sample video '+str(i),state=s,at=time.time(),detail='45%  •  2.5 MB/s' if s==1 else '—',url='https://example.org',file='')
win.refresh()
QTest.qWait(300)
table.setCurrentCell(0,0)
assert table.controls[0].isEnabled()
assert table.horizontalHeader().height()>=table.fontMetrics().height()+10
for dark in (False,True):
    win.dark.setChecked(dark)
    QTest.qWait(300)
    filt.showPopup()
    QTest.qWait(300)
    popup=filt.view().window()
    assert popup.isVisible()
    assert popup.y()>=filt.mapToGlobal(QPoint(0,filt.height())).y()
    assert filt.view().visualRect(filt.model().index(5,0)).bottom()<filt.view().viewport().height()
    shot=win.grab()
    painter=QPainter(shot)
    painter.drawPixmap(win.mapFromGlobal(popup.pos()),popup.grab())
    painter.end()
    shot.scaledToWidth(1150,Qt.SmoothTransformation).save('queue-dark.png' if dark else 'queue-light.png')
    QTest.keyClick(filt.view(),Qt.Key_Escape)
    QTest.qWait(150)
    assert not popup.isVisible()
filt.setCurrentIndex(4)
assert table.ids==[1]
search.setText('missing')
assert table.empty.isVisible()
table.emptyButton.click()
assert not search.text() and filt.currentIndex()==0 and table.rowCount()==3
win.page(2)
QTest.qWait(300)
assert win.views[1][0].rowCount()==4
print('Queue, history, selection, filter and reset passed',flush=True)
win.quitApp()
