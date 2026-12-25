from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *
from PySide6.QtSvg import QSvgRenderer

class ChoiceRow(QStyledItemDelegate):
    def __init__(self,box):
        super().__init__(box)
        self.box=box
    def sizeHint(self,opt,index):
        return QSize(self.box.fontMetrics().horizontalAdvance(index.data())+64,40)
    def paint(self,p,opt,index):
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        checked=index.row()==self.box.currentIndex()
        hot=opt.state & (QStyle.State_MouseOver|QStyle.State_Selected)
        dark=self.box.palette().color(QPalette.Window).lightness()<128
        rtl=self.box.isRightToLeft()
        accent=QColor('#86e6d6' if dark else '#00685f')
        rect=opt.rect.adjusted(3,1,-3,-1)
        if hot or checked:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(('#214b47' if dark else '#dff4ef') if checked else ('#334854' if dark else '#edf3f6')))
            p.drawRoundedRect(rect,8,8)
        p.setPen(accent if checked else self.box.palette().color(QPalette.Text))
        font=self.box.font()
        if checked:font.setWeight(QFont.DemiBold)
        p.setFont(font)
        textRect=rect.adjusted(35 if rtl else 12,0,-12 if rtl else -35,0)
        p.drawText(textRect,Qt.AlignAbsolute|Qt.AlignVCenter|(Qt.AlignRight if rtl else Qt.AlignLeft),index.data())
        if checked:
            x=rect.left()+19 if rtl else rect.right()-19
            y=rect.center().y()
            p.setPen(QPen(accent,2,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
            p.drawPolyline(QPolygonF([QPointF(x-5,y),QPointF(x-2,y+3),QPointF(x+5,y-4)]))
        p.restore()

class Choices(QListView):
    def __init__(self,box):
        super().__init__(box)
        self.box=box
        self.setWindowFlags(Qt.Popup|Qt.FramelessWindowHint|Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setModel(box.model())
        self.setItemDelegate(ChoiceRow(box))
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.clicked.connect(self.choose)
    def choose(self,index):
        if index.isValid():
            self.box.setCurrentIndex(index.row())
            self.box.activated.emit(index.row())
        self.hide()
    def keyPressEvent(self,event):
        if event.key() in (Qt.Key_Return,Qt.Key_Enter,Qt.Key_Space):
            self.choose(self.currentIndex())
        elif event.key() in (Qt.Key_Escape,Qt.Key_Tab):
            self.hide()
        else:super().keyPressEvent(event)
    def mousePressEvent(self,event):
        if not self.rect().contains(event.position().toPoint()):
            self.setAttribute(Qt.WA_NoMouseReplay)
            self.hide()
        else:super().mousePressEvent(event)
    def hideEvent(self,event):
        super().hideEvent(event)
        self.box.hidePopup()

class Picker(QComboBox):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(46)
        self.setMinimumWidth(126)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover)
        self.choices=view=Choices(self)
        view.setMouseTracking(True)
        view.setCursor(Qt.PointingHandCursor)
        view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        view.setObjectName('choices')
        self.setMaxVisibleItems(9)
    def view(self):
        return self.choices
    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rtl=self.layoutDirection()==Qt.RightToLeft
        dark=self.palette().color(QPalette.Window).lightness()<128
        accent=QColor('#83e0cf' if dark else '#08776e')
        border=QColor('#405c67' if dark else '#cadde0')
        active=self.isEnabled() and (self.underMouse() or self.hasFocus() or self.view().isVisible())
        if not self.isEnabled():p.setOpacity(.55)
        p.setPen(QPen(accent if active else border,1.5 if active else 1))
        p.setBrush(QColor(('#21443f' if dark else '#effaf7') if active else ('#20343e' if dark else '#f7fafb')))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1,1,-1,-1),11,11)
        x=22 if rtl else self.width()-22
        y=self.height()/2
        p.setPen(QPen(accent,2,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
        dy=-2.5 if self.view().isVisible() else 2.5
        p.drawPolyline(QPolygonF([QPointF(x-5,y-dy),QPointF(x,y+dy),QPointF(x+5,y-dy)]))
        rect=self.rect().adjusted(40 if rtl else 16,0,-16 if rtl else -40,0)
        p.setPen(self.palette().color(QPalette.Text))
        p.drawText(rect,Qt.AlignAbsolute|Qt.AlignVCenter|(Qt.AlignRight if rtl else Qt.AlignLeft),self.fontMetrics().elidedText(self.currentText(),Qt.ElideRight,rect.width()))
    def showPopup(self):
        view=self.view()
        panel=view.window()
        screen=self.screen().availableGeometry()
        origin=self.mapToGlobal(QPoint(0,0))
        w=max(self.width(),view.sizeHintForColumn(0)+16,176)
        below=screen.bottom()-origin.y()-self.height()-10
        above=origin.y()-screen.top()-10
        h=min(self.count()*40+20,max(above,below))
        x=origin.x()+self.width()-w if self.isRightToLeft() else origin.x()
        y=origin.y()+self.height()+5 if below>=h or below>=above else origin.y()-h-5
        panel.setFixedSize(w,h)
        panel.move(max(screen.left(),min(x,screen.right()-w+1)),y)
        view.setCurrentIndex(self.model().index(self.currentIndex(),0))
        panel.show()
        view.setFocus(Qt.PopupFocusReason)
        view.scrollToTop()
        view.scrollTo(view.currentIndex())
        self.update()
    def hidePopup(self):
        if self.choices.isVisible():self.choices.hide()
        super().hidePopup()
        self.update()

_root=None
def typography(app,root,ar):
    global _root
    _root=root
    for path in (root/'fonts').glob('*.ttf'):
        QFontDatabase.addApplicationFont(str(path))
    family='IBM Plex Sans Arabic' if ar else 'Segoe UI'
    font=QFont(family)
    font.setPixelSize(16 if ar else 15)
    app.setFont(font)
    app.setStyle('Fusion')

def card(parent):
    frame=QFrame()
    frame.setObjectName('card')
    box=QVBoxLayout(frame)
    box.setContentsMargins(22,17,22,17)
    box.setSpacing(12)
    parent.addWidget(frame)
    return box

def label(text,kind='muted'):
    w=QLabel(text)
    w.setObjectName(kind)
    return w

paths=[
'M12 3v12m-5-5 5 5 5-5M4 15v4q0 2 2 2h12q2 0 2-2v-4',
'M9 6h12M9 12h12M9 18h12M3 6h1M3 12h1M3 18h1',
'M3 5v5h5M3 10a9 9 0 1 1 2 8M12 7v6l3 2',
'M4 6h6m4 0h6M4 18h10m4 0h2M4 12h1m4 0h11M10 6a2 2 0 1 0 4 0 2 2 0 1 0-4 0M5 12a2 2 0 1 0 4 0 2 2 0 1 0-4 0M14 18a2 2 0 1 0 4 0 2 2 0 1 0-4 0',
'M8 5H6q-2 0-2 2v12q0 2 2 2h12q2 0 2-2V7q0-2-2-2h-2M8 3h8v4H8zM8 12h8M8 16h5',
'M17 17l4 4M3 10a7.5 7.5 0 1 0 15 0 7.5 7.5 0 1 0-15 0',
'M3 18V6q0-2 2-2h5l2 3h7q2 0 2 2v9q0 2-2 2H5q-2 0-2-2z',
'M5 12h14M12 5v14',
'M5 12h14']
def symbol(i,color):
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{paths[i]}" stroke="{color}" fill="none" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.8"/></svg>'
    pix=QPixmap(44,44)
    pix.fill(Qt.transparent)
    p=QPainter(pix)
    QSvgRenderer(svg.encode()).render(p)
    p.end()
    pix.setDevicePixelRatio(2)
    return QIcon(pix)

def paint(win,ar):
    dark=win.dark.isChecked()
    bg,surface,fg,muted,line,tint,accent,primary,hover=(
        ('#111d24','#1b2a32','#eff7f7','#b0c4cc','#384c57','#1c4243','#79dfce','#09736b','#08655f') if dark else
        ('#f2f6f7','#ffffff','#182f3b','#3d5866','#d6e3e6','#e2f4ef','#096b63','#08776e','#075c56'))
    suffix='-dark' if dark else ''
    assets=str(_root/'assets').replace('\\','/') if _root else 'assets'
    up_arrow=f'{assets}/arrow-up{suffix}.svg'
    down_arrow=f'{assets}/arrow-down{suffix}.svg'
    pal=QPalette()
    for role,col in [(QPalette.Window,bg),(QPalette.Base,surface),(QPalette.Button,surface),(QPalette.Text,fg),(QPalette.ButtonText,fg),(QPalette.WindowText,fg),(QPalette.PlaceholderText,muted),(QPalette.Highlight,primary),(QPalette.HighlightedText,'white')]:
        pal.setColor(role,QColor(col))
    QApplication.setPalette(pal)
    win.setStyleSheet(f"""
        QMainWindow, QStatusBar {{background:{bg}}}
        QFrame#panel,QFrame#card,QMenu {{background:{surface};border:1px solid {line}}}
        QFrame#card {{border-radius:18px}}
        QLabel#muted {{color:{muted};font-size:14px}}
        QLabel#heading {{font-weight:600;font-size:27px}}
        QLabel#section {{font-weight:600;font-size:18px}}
        QLineEdit,QComboBox,QAbstractSpinBox,QPlainTextEdit {{
            background:{surface};border:1px solid {line};border-radius:9px;padding:7px;
            selection-background-color:{primary};selection-color:white;gridline-color:{line}}}
        QPlainTextEdit#urls {{background:{bg};padding:12px}}
        QLineEdit:focus,QPlainTextEdit:focus,QComboBox:focus,QAbstractSpinBox:focus {{border-color:{accent}}}
        QAbstractSpinBox {{padding:7px 38px 7px 12px;min-height:30px}}
        QAbstractSpinBox::up-button,QAbstractSpinBox::down-button {{
            subcontrol-origin:border;width:27px;
            background:{tint};border-left:1px solid {line}}}
        QAbstractSpinBox::up-button {{subcontrol-position:top right;border-top-right-radius:9px;border-bottom:1px solid {line}}}
        QAbstractSpinBox::down-button {{subcontrol-position:bottom right;border-bottom-right-radius:9px}}
        QAbstractSpinBox::up-button:hover,QAbstractSpinBox::down-button:hover {{background:{line}}}
        QAbstractSpinBox::up-arrow {{image:url({up_arrow});width:12px;height:11px}}
        QAbstractSpinBox::down-arrow {{image:url({down_arrow});width:12px;height:11px}}
        QAbstractSpinBox::up-arrow:disabled,QAbstractSpinBox::down-arrow:disabled {{opacity:0.4}}
        QTableWidget {{background:{surface};border:1px solid {line};border-radius:12px;padding:0;outline:0;selection-background-color:{tint};selection-color:{accent}}}
        QTableWidget::item {{padding:0px 9px;border-bottom:1px solid {line}}}
        QTableWidget::item:hover {{background:{tint}}}
        QHeaderView {{border:none;padding:0;background:{surface}}}
        QHeaderView::section {{background:{surface};color:{muted};padding:0px 8px;border:none;border-bottom:1px solid {line};font-weight:600}}
        QPushButton:disabled {{color:{muted};background:{bg};border-color:{line}}}
        QPushButton {{background:{surface};border:1px solid {line};border-radius:10px;padding:8px 14px;font-weight:600}}
        QPushButton#nav {{text-align:{'right' if ar else 'left'};padding:13px 16px;border:none;color:{muted}}}
        QPushButton:hover,QPushButton#nav:hover,QPushButton#nav:checked,QPushButton#more:checked {{background:{tint};color:{accent}}}
        QPushButton#primary {{background:{primary};color:white;border-color:{primary};padding:10px 24px}}
        QPushButton#primary:hover {{background:{hover}}}
        QPushButton#primary:disabled {{background:{line};color:{muted};border-color:{line}}}
        QPushButton:focus,QCheckBox:focus {{border:2px solid {accent};outline:none}}
        QCalendarWidget QWidget {{background:{surface};color:{fg}}}
        QCalendarWidget QAbstractItemView {{background:{surface};color:{fg};selection-background-color:{primary};selection-color:white}}
        QCalendarWidget QToolButton {{background:{surface};color:{fg};border:none;padding:6px}}
        QCalendarWidget QSpinBox {{background:{surface};color:{fg}}}
        QPushButton#more {{border:none;color:{accent}}}
        QCheckBox::indicator {{width:16px;height:16px;border:1px solid {muted};border-radius:5px;background:{surface}}}
        QCheckBox::indicator:checked {{background:{primary};border:3px solid {accent};width:12px;height:12px}}
        QScrollArea,QWidget#page {{background:{bg};border:none}}
        QListView#choices {{background:{surface};border:1px solid {line};border-radius:12px;padding:6px 4px;outline:none}}
        QMenu {{padding:6px;border-radius:8px}}
        QMenu::item {{padding:7px 18px;border-radius:6px}}
        QMenu::item:selected {{background:{tint};color:{accent}}}
        QToolTip {{background:{surface};color:{fg};border:1px solid {line}}}
    """)
    for b in win.findChildren(QPushButton):
        idx=b.property('glyph')
        if idx is not None:
            if b.objectName()=='more':idx=8 if b.isChecked() else 7
            b.setIcon(symbol(idx,'white' if b.objectName()=='primary' else accent))
            b.setIconSize(QSize(20,20))
