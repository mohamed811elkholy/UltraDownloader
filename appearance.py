from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *
from PySide6.QtSvg import QSvgRenderer

_dark=False

class ChoiceRow(QStyledItemDelegate):
    # One radius system for the whole popup: the outer island is 24px,
    # rows sit 7px inside it, so their pills use 17px (24 - 7). No
    # square row can ever poke out of the rounded outer box.
    OUTER_RADIUS=24
    INSET=7
    ROW_RADIUS=OUTER_RADIUS-INSET
    def __init__(self,box):
        super().__init__(box)
        self.box=box
    def _fonts(self,checked=False,title_text=''):
        # Balanced pair: the name (MP4/MKV/…) stands out at 18px
        # demi-bold without shouting, and its Arabic description
        # stays clearly readable at 15px medium instead of fading
        # into a small, pale footnote. Latin/digit names get a hair
        # of letter-spacing so they sit comfortably beside Arabic;
        # Arabic titles never do (it would break the joins).
        base=max(16,self.box.font().pixelSize())
        title=QFont(self.box.font())
        title.setPixelSize(base+1)
        title.setWeight(QFont.Bold if checked else QFont.DemiBold)
        if title_text and all(ord(c)<128 for c in title_text):
            title.setLetterSpacing(QFont.AbsoluteSpacing,0.3)
        desc=QFont(self.box.font())
        desc.setPixelSize(max(14,base-2))
        desc.setWeight(QFont.Medium)
        return title,desc
    def sizeHint(self,opt,index):
        desc=self.box.descriptions[index.row()] if index.row()<len(self.box.descriptions) else ''
        title_font,desc_font=self._fonts(title_text=index.data() or '')
        width=max(QFontMetrics(title_font).horizontalAdvance(index.data() or ''),
                  QFontMetrics(desc_font).horizontalAdvance(desc or ''))+78
        return QSize(width,self.box.rowHeight)
    def paint(self,p,opt,index):
        p.save()
        p.setRenderHint(QPainter.Antialiasing)
        checked=index.row()==self.box.currentIndex()
        hot=bool(opt.state & (QStyle.State_MouseOver|QStyle.State_Selected))
        rtl=self.box.isRightToLeft()
        # The view already insets its viewport by INSET; only the small
        # vertical gap between rows is applied here.
        rect=QRectF(opt.rect).adjusted(0,1,0,-1)
        if checked:
            gradient=QLinearGradient(rect.left(),rect.top(),rect.right(),rect.bottom())
            gradient.setColorAt(0,QColor('#1668d8'))
            gradient.setColorAt(1,QColor('#2b7de0'))
            p.setPen(Qt.NoPen);p.setBrush(gradient)
            p.drawRoundedRect(rect,self.ROW_RADIUS,self.ROW_RADIUS)
        elif hot:
            p.setPen(Qt.NoPen);p.setBrush(QColor(109,179,255,42))
            p.drawRoundedRect(rect,self.ROW_RADIUS,self.ROW_RADIUS)
        desc=self.box.descriptions[index.row()] if index.row()<len(self.box.descriptions) else ''
        font,small=self._fonts(checked,index.data() or '')
        p.setFont(font)
        p.setPen(QColor('white') if checked else QColor('#f7fbff'))
        align=Qt.AlignAbsolute|(Qt.AlignRight if rtl else Qt.AlignLeft)
        # 20px breathing room on the text side, 44px reserved for
        # the check mark on the other side: clean RTL alignment.
        textRect=rect.adjusted(44 if rtl else 20,0,-20 if rtl else -44,0).toRect()
        if desc:
            titleRect=QRect(textRect.left(),int(rect.top())+3,textRect.width(),29)
            p.drawText(titleRect,align|Qt.AlignVCenter,
                       p.fontMetrics().elidedText(index.data() or '',Qt.ElideRight,titleRect.width()))
            p.setFont(small)
            p.setPen(QColor('#e8f3ff') if checked else QColor('#c7dcf2'))
            descRect=QRect(textRect.left(),int(rect.top())+31,textRect.width(),25)
            p.drawText(descRect,align|Qt.AlignVCenter,
                       p.fontMetrics().elidedText(desc,Qt.ElideRight,descRect.width()))
        else:
            p.drawText(textRect,align|Qt.AlignVCenter,
                       p.fontMetrics().elidedText(index.data() or '',Qt.ElideRight,textRect.width()))
        if checked:
            x=rect.left()+21 if rtl else rect.right()-21
            y=rect.center().y()
            p.setPen(QPen(QColor('white'),2.2,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
            p.drawPolyline(QPolygonF([QPointF(x-5,y),QPointF(x-2,y+3.5),QPointF(x+5.5,y-4.5)]))
        p.restore()

class Choices(QWidget):
    """Dropdown popup: a rounded island containing the choice list.

    A plain container (not the list itself) paints the island, so the
    corners are genuinely transparent and the rows sit inside the
    rounded border. Choosing a row applies it and closes immediately;
    clicking outside or pressing Esc closes without choosing.
    """
    def __init__(self,box):
        super().__init__(box)
        self.box=box
        self.setWindowFlags(Qt.Popup|Qt.FramelessWindowHint|Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setAutoFillBackground(False)
        self.setObjectName('choicesPopup')
        layout=QVBoxLayout(self)
        inset=ChoiceRow.INSET
        layout.setContentsMargins(inset,inset,inset,inset)
        layout.setSpacing(0)
        self.list=QListView(self)
        self.list.setObjectName('choices')
        self.list.setModel(box.model())
        self.list.setItemDelegate(ChoiceRow(box))
        self.list.setUniformItemSizes(True)
        # No list spacing: the delegate already leaves a 1px gap above
        # and below each pill, so the popup height stays exact.
        self.list.setSpacing(0)
        self.list.setFrameShape(QFrame.NoFrame)
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.list.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setMouseTracking(True)
        self.list.viewport().setMouseTracking(True)
        self.list.setAutoFillBackground(False)
        self.list.viewport().setAutoFillBackground(False)
        self.list.viewport().installEventFilter(self)
        self.list.clicked.connect(self.choose)
        layout.addWidget(self.list)
    # Small forwarding surface used by Picker.
    def viewport(self):return self.list.viewport()
    def sizeHintForColumn(self,column):return self.list.sizeHintForColumn(column)
    def setCurrentIndex(self,index):self.list.setCurrentIndex(index)
    def currentIndex(self):return self.list.currentIndex()
    def scrollTo(self,index,hint=QAbstractItemView.EnsureVisible):self.list.scrollTo(index,hint)
    def verticalScrollBar(self):return self.list.verticalScrollBar()
    def choose(self,index):
        if not self.isVisible():
            return
        if index is not None and index.isValid():
            self.box.setCurrentIndex(index.row())
            self.box.activated.emit(index.row())
        self.hide()
    def eventFilter(self,watched,event):
        # A real click on a row: apply and close at once, without
        # waiting for the arrow or a second click. Handling the
        # release here (before the list sees it) makes the close
        # immediate and reliable for every dropdown in the app.
        if watched is self.list.viewport() and self.isVisible():
            if event.type()==QEvent.MouseButtonRelease and event.button()==Qt.LeftButton:
                index=self.list.indexAt(event.position().toPoint())
                if index.isValid():
                    self.choose(index)
                    return True
            if event.type()==QEvent.KeyPress and event.key()==Qt.Key_Escape:
                self.hide();return True
        # Click anywhere outside the popup (and not on the field,
        # whose own click toggles it) closes it.
        if self.isVisible() and event.type()==QEvent.MouseButtonPress:
            pos=event.globalPosition().toPoint()
            field=QRect(self.box.mapToGlobal(QPoint(0,0)),self.box.size())
            if not self.geometry().contains(pos) and not field.contains(pos):
                self.hide()
        if self.isVisible() and event.type()==QEvent.KeyPress and event.key()==Qt.Key_Escape:
            self.hide();return True
        return super().eventFilter(watched,event)
    def _apply_mask(self):
        # Belt and braces for Windows: besides the translucent
        # background, clip the popup window itself to the rounded
        # island shape, so no square backing can ever show behind
        # the corners whatever the platform compositor does.
        if self.width()<=0 or self.height()<=0:return
        path=QPainterPath()
        path.addRoundedRect(QRectF(self.rect()),ChoiceRow.OUTER_RADIUS,ChoiceRow.OUTER_RADIUS)
        self.setMask(QRegion(path.toFillPolygon().toPolygon()))
    def resizeEvent(self,event):
        super().resizeEvent(event)
        self._apply_mask()
    def showEvent(self,event):
        self._apply_mask()
        super().showEvent(event)
        app=QApplication.instance()
        if app is not None:app.installEventFilter(self)
        self.list.setFocus(Qt.PopupFocusReason)
    def hideEvent(self,event):
        app=QApplication.instance()
        if app is not None:app.removeEventFilter(self)
        super().hideEvent(event)
        self.box.hidePopup()
    def keyPressEvent(self,event):
        if event.key() in (Qt.Key_Return,Qt.Key_Enter,Qt.Key_Space):
            self.choose(self.list.currentIndex())
        elif event.key() in (Qt.Key_Escape,Qt.Key_Tab):
            self.hide()
        else:super().keyPressEvent(event)
    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        # Erase to transparent first so nothing square survives behind
        # the rounded corners, then paint only the island itself.
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.fillRect(self.rect(),Qt.transparent)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        p.setPen(QPen(QColor(255,255,255,40),1))
        p.setBrush(QColor(4,16,31,255))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5,0.5,-0.5,-0.5),
                          ChoiceRow.OUTER_RADIUS,ChoiceRow.OUTER_RADIUS)
        p.end()

class Picker(QComboBox):
    def __init__(self,descriptions=None):
        super().__init__()
        self.descriptions=list(descriptions or [])
        self.rowHeight=60 if self.descriptions else 45
        self.setMinimumHeight(46)
        self.setMinimumWidth(126)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_Hover)
        # Same improved type system in the closed field and the popup:
        # the app font (IBM Plex Sans Arabic on Windows) at full size,
        # never the smaller generic field size.
        font=QFont(QApplication.font())
        font.setPixelSize(max(16,font.pixelSize()))
        # Demi-bold so the closed field (MP4, quality, theme…)
        # matches the prominence of the names inside the popup.
        font.setWeight(QFont.DemiBold)
        self.setFont(font)
        self.choices=view=Choices(self)
        view.setFont(font)
        view.viewport().setFont(font)
        view.setMouseTracking(True)
        view.setCursor(Qt.PointingHandCursor)
        self.setMaxVisibleItems(9)
        self._watched_window=None
    def view(self):
        return self.choices
    def mousePressEvent(self,event):
        # Clicking the field/arrow while its popup is open closes it
        # (instead of QComboBox reopening it); choosing a row already
        # closes it on its own.
        if event.button()==Qt.LeftButton and self.choices.isVisible():
            self.hidePopup()
            event.accept()
            return
        super().mousePressEvent(event)
    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rtl=self.layoutDirection()==Qt.RightToLeft
        dark=_dark
        accent=QColor('#6db3ff' if dark else '#0f63d6')
        border=QColor('#1d3a5c' if dark else '#c7d9ef')
        active=self.isEnabled() and (self.underMouse() or self.hasFocus() or self.view().isVisible())
        if not self.isEnabled():p.setOpacity(.55)
        p.setPen(QPen(accent if active else border,1.5 if active else 1))
        fill=QColor('#12325c' if dark else '#dbeafe') if active else QColor('#0a1a2e' if dark else '#f2f7fd')
        p.setBrush(fill)
        radius=self.height()/2
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1,1,-1,-1),radius,radius)
        x=22 if rtl else self.width()-22
        y=self.height()/2
        p.setPen(QPen(accent,2,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
        dy=-2.5 if self.view().isVisible() else 2.5
        p.drawPolyline(QPolygonF([QPointF(x-5,y-dy),QPointF(x,y+dy),QPointF(x+5,y-dy)]))
        rect=self.rect().adjusted(44 if rtl else 20,0,-20 if rtl else -44,0)
        font=QFont(self.font())
        if self.currentText() and all(ord(c)<128 for c in self.currentText()):
            font.setLetterSpacing(QFont.AbsoluteSpacing,0.3)
        p.setFont(font)
        p.setPen(self.palette().color(QPalette.Text))
        p.drawText(rect,Qt.AlignAbsolute|Qt.AlignVCenter|(Qt.AlignRight if rtl else Qt.AlignLeft),QFontMetrics(font).elidedText(self.currentText(),Qt.ElideRight,rect.width()))
    def popup_geometry(self):
        """Popup rect in global coordinates.

        The popup always opens downward at its full natural size:
        never shrunk to the room below the field and never flipped
        upward, even when the app window itself is small. When the
        window is maximized it simply fits below as usual. Only the
        horizontal position is kept inside the window.
        """
        view=self.view()
        win=self.window()
        if win is not None and win.isVisible() and win.width()>0:
            bounds=QRect(win.mapToGlobal(QPoint(0,0)),win.size())
        else:
            bounds=self.screen().availableGeometry()
        margin=8
        gap=5
        origin=self.mapToGlobal(QPoint(0,0))
        desired_w=max(self.width(),view.sizeHintForColumn(0)+2*ChoiceRow.INSET+10,188)
        w=max(1,min(desired_w,bounds.width()-2*margin))
        # Exactly as tall as the items (plus insets): full natural
        # size, no empty slab and no shrinking.
        h=self.count()*self.rowHeight+2*ChoiceRow.INSET
        y=origin.y()+self.height()+gap
        x=origin.x()+self.width()-w if self.isRightToLeft() else origin.x()
        x=max(bounds.left()+margin,min(x,bounds.right()+1-margin-w))
        return QRect(x,y,w,h)
    def _place_popup(self):
        geometry=self.popup_geometry()
        self.choices.setFixedSize(geometry.size())
        self.choices.move(geometry.topLeft())
        return geometry
    def eventFilter(self,watched,event):
        # If the app window moves/resizes under an open popup, keep the
        # popup anchored below its field at full size.
        if watched is self._watched_window and self.choices.isVisible() \
                and event.type() in (QEvent.Move,QEvent.Resize):
            self._place_popup()
        return super().eventFilter(watched,event)
    def showPopup(self):
        view=self.view()
        self._place_popup()
        view.setCurrentIndex(self.model().index(self.currentIndex(),0))
        win=self.window()
        if win is not None and win is not self:
            self._watched_window=win
            win.installEventFilter(self)
        view.show()
        view.setFocus(Qt.PopupFocusReason)
        view.scrollTo(view.currentIndex(),QAbstractItemView.PositionAtCenter)
        self.update()
    def hidePopup(self):
        if self._watched_window is not None:
            self._watched_window.removeEventFilter(self)
            self._watched_window=None
        if self.choices.isVisible():self.choices.hide()
        super().hidePopup()
        self.update()

class Switch(QCheckBox):
    """Dynamic-Island pill switch replacing the old round checkbox.

    The whole row (label + pill) is the press target. Focus and hover
    are soft rounded halos, never a sharp rectangular frame. The knob
    slides with a short animation; on is blue, off is a quiet tint.
    """
    TRACK_W=46
    TRACK_H=26
    GAP=10
    def __init__(self,text='',parent=None):
        super().__init__(text,parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAttribute(Qt.WA_Hover)
        self.setMinimumHeight(38)
        # Compact: never stretch into a long empty pill in a row.
        self.setSizePolicy(QSizePolicy.Fixed,QSizePolicy.Fixed)
        self.setToolTip(text)
        font=QFont(QApplication.font())
        font.setPixelSize(max(16,font.pixelSize()))
        self.setFont(font)
        # Hard-fixed width: a layout must never stretch the switch
        # across the whole row (on Windows that turned it into a long
        # rectangular frame with a circle at the edge).
        self.setFixedSize(self.sizeHint())
        self._pos=1.0 if self.isChecked() else 0.0
        self._anim=QPropertyAnimation(self,b'knobPos',self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self.toggled.connect(self._slide)
    def _slide(self,checked):
        target=1.0 if checked else 0.0
        if not self.isVisible():
            self._pos=target;self.update();return
        self._anim.stop()
        self._anim.setStartValue(self._pos)
        self._anim.setEndValue(target)
        self._anim.start()
    def getKnobPos(self):return self._pos
    def setKnobPos(self,value):
        self._pos=max(0.0,min(1.0,float(value)));self.update()
    knobPos=Property(float,getKnobPos,setKnobPos)
    def sizeHint(self):
        # Label + gap + pill + both side insets, with breathing room
        # so the label is never elided at its natural size.
        width=self.fontMetrics().horizontalAdvance(self.text())+self.TRACK_W+self.GAP+36
        return QSize(width,38)
    def minimumSizeHint(self):
        return self.sizeHint()
    def setText(self,text):
        super().setText(text)
        self.setFixedSize(self.sizeHint())
    def hitButton(self,pos):
        return self.rect().contains(pos)
    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rtl=self.isRightToLeft()
        if not self.isEnabled():p.setOpacity(0.55)
        rect=QRectF(self.rect()).adjusted(1,1,-1,-1)
        # Soft rounded halo for hover/focus/press — no sharp frame.
        if self.hasFocus() or self.underMouse() or self.isDown():
            halo=QColor(109,179,255,44 if self.hasFocus() else 26) if _dark else QColor(15,99,214,34 if self.hasFocus() else 20)
            p.setPen(QPen(QColor(109,179,255,150) if _dark else QColor(15,99,214,130),1.4) if self.hasFocus() else Qt.NoPen)
            p.setBrush(halo)
            p.drawRoundedRect(rect,rect.height()/2,rect.height()/2)
        track_y=rect.center().y()-self.TRACK_H/2
        track_x=rect.right()-7-self.TRACK_W if rtl else rect.left()+7
        track=QRectF(track_x,track_y,self.TRACK_W,self.TRACK_H)
        if self._pos>0.02:
            gradient=QLinearGradient(track.left(),track.top(),track.right(),track.bottom())
            gradient.setColorAt(0,QColor('#1668d8'));gradient.setColorAt(1,QColor('#2b7de0'))
            p.setBrush(gradient)
            p.setPen(QPen(QColor(255,255,255,70),1))
        else:
            fill=QColor('#102a49') if _dark else QColor('#d7e5f5')
            p.setBrush(fill)
            p.setPen(QPen(QColor(109,179,255,120) if _dark else QColor(70,97,126,110),1))
        if self._pos>0.02 and self._pos<0.98:
            # Blend the track colour while the knob travels.
            p.setBrush(QColor(43,125,224,int(90+165*self._pos)))
        p.drawRoundedRect(track,self.TRACK_H/2,self.TRACK_H/2)
        knob_d=self.TRACK_H-6
        travel=self.TRACK_W-knob_d-6
        # Mirrored in RTL: off rests at the outer edge, on slides in.
        offset=self._pos*travel if not rtl else (1-self._pos)*travel
        knob=QRectF(track.left()+3+offset,track.top()+3,knob_d,knob_d)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(4,20,42,55))
        p.drawEllipse(knob.translated(0,1.2))
        p.setBrush(QColor('white'))
        p.drawEllipse(knob)
        # Label beside the pill, vertically centred, elided if tight.
        if rtl:
            text_rect=QRectF(rect.left()+12,rect.top(),track.left()-self.GAP-rect.left()-12,rect.height())
            align=Qt.AlignAbsolute|Qt.AlignRight|Qt.AlignVCenter
        else:
            text_rect=QRectF(track.right()+self.GAP,rect.top(),rect.right()-12-track.right()-self.GAP,rect.height())
            align=Qt.AlignAbsolute|Qt.AlignLeft|Qt.AlignVCenter
        p.setFont(self.font())
        p.setPen(self.palette().color(QPalette.Text))
        p.drawText(text_rect.toRect(),align,
                   p.fontMetrics().elidedText(self.text(),Qt.ElideRight,int(text_rect.width())))
        p.end()

class CalendarDay(QStyledItemDelegate):
    # Rounded Dynamic-Island day cells instead of the old Windows grid.
    def __init__(self,cal):
        super().__init__(cal)
        self.cal=cal
    def paint(self,p,opt,index):
        p.save();p.setRenderHint(QPainter.Antialiasing)
        if index.row()==0:  # weekday header row inside the model
            names={'السبت':'سبت','الأحد':'أحد','الاثنين':'اثنين','الثلاثاء':'ثلاثاء','الأربعاء':'أربعاء','الخميس':'خميس','الجمعة':'جمعة'}
            text=str(index.data(Qt.DisplayRole) or '')
            text=names.get(text,text[:3])
            font=self.cal.font();font.setPixelSize(max(13,font.pixelSize()-4));font.setWeight(QFont.DemiBold)
            p.setFont(font);p.setPen(QColor('#9db8d4' if _dark else '#46617e'))
            p.drawText(opt.rect,Qt.AlignCenter,text);p.restore();return
        if index.column()==0:p.restore();return
        # The calendar model exposes no QDate role; derive it from the cell.
        first=QDate(self.cal.yearShown(),self.cal.monthShown(),1)
        offset=(first.dayOfWeek()-self.cal.firstDayOfWeek().value+7)%7
        date=first.addDays(-offset+(index.row()-1)*7+(index.column()-1))
        selected=bool(opt.state & QStyle.State_Selected)
        today=date==QDate.currentDate()
        in_month=bool(date and date.month()==self.cal.monthShown() and date.year()==self.cal.yearShown())
        rect=QRectF(opt.rect).adjusted(3,3,-3,-3)
        side=min(rect.width(),rect.height())
        cell=QRectF(rect.center().x()-side/2,rect.center().y()-side/2,side,side)
        if selected:
            p.setPen(Qt.NoPen);p.setBrush(QColor('#1668d8'));p.drawRoundedRect(cell,cell.height()/2,cell.height()/2)
        elif opt.state & QStyle.State_MouseOver:
            p.setPen(Qt.NoPen);p.setBrush(QColor(109,179,255,52) if _dark else QColor(15,99,214,36))
            p.drawRoundedRect(cell,cell.height()/2,cell.height()/2)
        if today and not selected:
            p.setPen(QPen(QColor('#6db3ff' if _dark else '#0f63d6'),1.6));p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(cell.adjusted(1,1,-1,-1),cell.height()/2,cell.height()/2)
        if selected:color=QColor('white')
        elif not in_month:color=QColor(157,184,212,110) if _dark else QColor(70,97,126,120)
        else:color=QColor('#eaf3ff' if _dark else '#10243e')
        font=self.cal.font()
        if selected or today:font.setWeight(QFont.DemiBold)
        p.setFont(font);p.setPen(color)
        p.drawText(opt.rect,Qt.AlignCenter,str(index.data(Qt.DisplayRole) or ''))
        p.restore()

def style_calendar(edit,ar):
    cal=edit.calendarWidget()
    if cal is None:return
    locale=QLocale('ar_EG' if ar else 'en_US')
    # Calendar names follow the UI language; the field itself keeps
    # plain Latin digits (2026-12-25 12:43) in both languages.
    edit.setLocale(QLocale('en_US'));cal.setLocale(locale)
    cal.setGridVisible(False)
    cal.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
    cal.setHorizontalHeaderFormat(QCalendarWidget.ShortDayNames)
    cal.setFirstDayOfWeek(Qt.Saturday if ar else Qt.Monday)
    cal.setNavigationBarVisible(True)
    cal.setAutoFillBackground(True)
    view=cal.findChild(QAbstractItemView,'qt_calendar_calendarview')
    if view is not None:
        view.setItemDelegate(CalendarDay(cal))
        view.setMouseTracking(True)
        view.setShowGrid(False) if hasattr(view,'setShowGrid') else None
        view.setFrameShape(QFrame.NoFrame)
        view.viewport().setAutoFillBackground(False)
    for name,glyph in [('qt_calendar_prevmonth','‹'),('qt_calendar_nextmonth','›')]:
        btn=cal.findChild(QToolButton,name)
        if btn is not None:
            btn.setIcon(QIcon());btn.setText(glyph);btn.setToolButtonStyle(Qt.ToolButtonTextOnly)
            btn.setCursor(Qt.PointingHandCursor);btn.setFixedSize(38,38)
    for name in ('qt_calendar_monthbutton','qt_calendar_yearbutton'):
        btn=cal.findChild(QToolButton,name)
        if btn is not None:btn.setCursor(Qt.PointingHandCursor);btn.setMinimumHeight(38)
    edit.setButtonSymbols(QAbstractSpinBox.NoButtons)

class CalendarPopup(QWidget):
    """Fully custom calendar: no QCalendarWidget, so no native
    Windows painting, English month names, or red weekend grid can
    ever leak through. Arabic names in the Arabic UI."""
    MONTHS_AR=['يناير','فبراير','مارس','أبريل','مايو','يونيو','يوليو','أغسطس','سبتمبر','أكتوبر','نوفمبر','ديسمبر']
    MONTHS_EN=['January','February','March','April','May','June','July','August','September','October','November','December']
    DAYS_AR=['سبت','أحد','اثنين','ثلاثاء','أربعاء','خميس','جمعة']  # week starts Saturday
    DAYS_EN=['Mon','Tue','Wed','Thu','Fri','Sat','Sun']  # week starts Monday
    def __init__(self,field,ar):
        super().__init__(field)
        self.field=field;self.ar=ar
        self.setWindowFlags(Qt.Popup|Qt.FramelessWindowHint|Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setAutoFillBackground(False)
        self.setLayoutDirection(Qt.RightToLeft if ar else Qt.LeftToRight)
        self.shown=QDate(field.dateTime().date())
        root=QVBoxLayout(self)
        root.setContentsMargins(18,16,18,16);root.setSpacing(10)
        head=QHBoxLayout();head.setSpacing(8)
        self.prev=QPushButton('‹');self.next=QPushButton('›')
        for b in (self.prev,self.next):
            b.setObjectName('calNav');b.setFixedSize(38,38);b.setCursor(Qt.PointingHandCursor)
        self.title=QLabel();self.title.setObjectName('calTitle');self.title.setAlignment(Qt.AlignCenter)
        head.addWidget(self.prev);head.addWidget(self.title,1);head.addWidget(self.next)
        root.addLayout(head)
        grid=QGridLayout();grid.setSpacing(3)
        for col,name in enumerate(self.DAYS_AR if ar else self.DAYS_EN):
            lab=QLabel(name);lab.setObjectName('calWeekday');lab.setAlignment(Qt.AlignCenter)
            grid.addWidget(lab,0,col)
        self.days=[]
        for i in range(42):
            b=QPushButton();b.setObjectName('calDay');b.setFixedSize(43,38)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False,n=i:self.pick(n))
            grid.addWidget(b,1+i//7,i%7);self.days.append(b)
        root.addLayout(grid)
        trow=QHBoxLayout();trow.setSpacing(8)
        self.time=QTimeEdit();self.time.setDisplayFormat('HH:mm')
        self.time.setButtonSymbols(QAbstractSpinBox.NoButtons)
        self.time.setAlignment(Qt.AlignCenter);self.time.setLayoutDirection(Qt.LeftToRight)
        self.time.setObjectName('calTime');self.time.setFixedSize(96,40)
        self.ok=QPushButton('تم' if ar else 'Done');self.ok.setObjectName('primary')
        self.ok.setCursor(Qt.PointingHandCursor);self.ok.clicked.connect(self.apply)
        trow.addWidget(QLabel('الوقت' if ar else 'Time'))
        trow.addWidget(self.time)
        trow.addStretch();trow.addWidget(self.ok)
        root.addLayout(trow)
        self.prev.clicked.connect(lambda:self.shift(-1))
        self.next.clicked.connect(lambda:self.shift(1))
        self.refresh()
    def shift(self,months):
        self.shown=self.shown.addMonths(months);self.refresh()
    def first_cell(self):
        first=QDate(self.shown.year(),self.shown.month(),1)
        start=6 if self.ar else 1  # Qt dayOfWeek: Mon=1..Sun=7; ar week starts Sat=6
        offset=(first.dayOfWeek()-start)%7
        return first.addDays(-offset)
    def refresh(self):
        months=self.MONTHS_AR if self.ar else self.MONTHS_EN
        self.title.setText(f"{months[self.shown.month()-1]} {self.shown.year()}")
        start=self.first_cell();sel=self.field.dateTime().date();today=QDate.currentDate()
        for i,b in enumerate(self.days):
            date=start.addDays(i)
            b.setText(str(date.day()))
            b.setProperty('other',date.month()!=self.shown.month())
            b.setProperty('selected',date==sel)
            b.setProperty('today',date==today and date!=sel)
            b.style().unpolish(b);b.style().polish(b)
        self.time.setTime(self.field.dateTime().time())
    def pick(self,n):
        date=self.first_cell().addDays(n)
        self.field.setDateTime(QDateTime(date,self.time.time()))
        self.shown=QDate(date);self.refresh()
    def apply(self):
        self.field.setDateTime(QDateTime(self.field.dateTime().date(),
                                         self.time.time()))
        self.hide()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.fillRect(self.rect(),Qt.transparent)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        p.setPen(QPen(QColor('#1d3a5c' if _dark else '#c7d9ef'),1))
        p.setBrush(QColor('#0a1a2e' if _dark else '#ffffff'))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5,0.5,-0.5,-0.5),26,26)
        p.end()

class DateTimeField(QPushButton):
    """Schedule date/time field with the custom calendar popup.
    Drop-in for the QDateTimeEdit use in main (dateTime())."""
    def __init__(self,ar,parent=None):
        super().__init__(parent)
        self.ar=ar
        self._value=QDateTime.currentDateTime()
        self.setMinimumHeight(46);self.setMinimumWidth(210)
        self.setCursor(Qt.PointingHandCursor)
        self.setLayoutDirection(Qt.LeftToRight)
        self.popup=CalendarPopup(self,ar)
        self.clicked.connect(self.toggle)
        self._sync()
    def dateTime(self):return QDateTime(self._value)
    def setDateTime(self,value):
        self._value=QDateTime(value);self._sync()
    def _sync(self):
        self.setText(self._value.toString('yyyy-MM-dd HH:mm'))
    def toggle(self):
        if self.popup.isVisible():
            self.popup.hide();return
        self.popup.shown=QDate(self._value.date());self.popup.refresh()
        self.popup.adjustSize()
        pos=self.mapToGlobal(QPoint(0,self.height()+6))
        self.popup.move(pos);self.popup.show();self.popup.raise_()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing)
        dark=_dark
        accent=QColor('#6db3ff' if dark else '#0f63d6')
        border=QColor('#1d3a5c' if dark else '#c7d9ef')
        active=self.underMouse() or self.hasFocus() or self.popup.isVisible()
        p.setPen(QPen(accent if active else border,1.5 if active else 1))
        p.setBrush(QColor('#12325c' if dark else '#dbeafe') if active else QColor('#061222' if dark else '#f2f7fd'))
        r=self.height()/2
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1,1,-1,-1),r,r)
        p.setFont(self.font());p.setPen(self.palette().color(QPalette.Text))
        p.drawText(self.rect().adjusted(18,0,-48,0),Qt.AlignAbsolute|Qt.AlignLeft|Qt.AlignVCenter,'\u200e'+self.text()+'\u200e')
        x=self.width()-24;y=self.height()/2
        p.setPen(QPen(accent,2,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
        p.drawPolyline(QPolygonF([QPointF(x-5,y-2.5),QPointF(x,y+2.5),QPointF(x+5,y-2.5)]))
        p.end()

class JobRow(QStyledItemDelegate):
    # Queue/history rows as rounded cards, not square grid cells.
    def __init__(self,table):
        super().__init__(table);self.table=table
    def paint(self,p,opt,index):
        p.save();p.setRenderHint(QPainter.Antialiasing)
        rtl=self.table.isRightToLeft()
        selected=bool(opt.state & QStyle.State_Selected)
        hover=bool(opt.state & QStyle.State_MouseOver)
        first=index.column()==(self.table.columnCount()-1 if rtl else 0)
        last=index.column()==(0 if rtl else self.table.columnCount()-1)
        rect=QRectF(opt.rect).adjusted(0,4,0,-4)
        if first:rect.setLeft(rect.left()+2)
        if last:rect.setRight(rect.right()-2)
        fill=QColor('#12325c' if _dark else '#dbeafe') if selected else QColor('#0a1a2e' if _dark else '#ffffff')
        if hover and not selected:fill=QColor('#102a49' if _dark else '#eef5fd')
        border=QColor('#2b7de0') if selected else QColor(255,255,255,30) if _dark else QColor(16,36,62,28)
        path=QPainterPath();r=16
        tl=r if first else 0;bl=r if first else 0;tr=r if last else 0;br=r if last else 0
        path.moveTo(rect.left()+tl,rect.top());path.lineTo(rect.right()-tr,rect.top())
        if tr:path.arcTo(rect.right()-2*tr,rect.top(),2*tr,2*tr,90,-90)
        path.lineTo(rect.right(),rect.bottom()-br)
        if br:path.arcTo(rect.right()-2*br,rect.bottom()-2*br,2*br,2*br,0,-90)
        path.lineTo(rect.left()+bl,rect.bottom())
        if bl:path.arcTo(rect.left(),rect.bottom()-2*bl,2*bl,2*bl,270,-90)
        path.lineTo(rect.left(),rect.top()+tl)
        if tl:path.arcTo(rect.left(),rect.top(),2*tl,2*tl,180,-90)
        path.closeSubpath()
        p.setPen(Qt.NoPen);p.setBrush(fill);p.drawPath(path)
        # Stroke only the card outline (top/bottom + rounded end caps),
        # never vertical lines between cells.
        p.setPen(QPen(border,1.2 if selected else 1));p.setBrush(Qt.NoBrush)
        p.drawLine(QPointF(rect.left()+(r if first else 0),rect.top()),QPointF(rect.right()-(r if last else 0),rect.top()))
        p.drawLine(QPointF(rect.left()+(r if first else 0),rect.bottom()),QPointF(rect.right()-(r if last else 0),rect.bottom()))
        if first:
            cap=QPainterPath();cap.moveTo(rect.left()+r,rect.top())
            cap.arcTo(rect.left(),rect.top(),2*r,2*r,90,90);cap.lineTo(rect.left(),rect.bottom()-r)
            cap.arcTo(rect.left(),rect.bottom()-2*r,2*r,2*r,180,90);p.drawPath(cap)
        if last:
            cap=QPainterPath();cap.moveTo(rect.right()-r,rect.top())
            cap.arcTo(rect.right()-2*r,rect.top(),2*r,2*r,90,-90);cap.lineTo(rect.right(),rect.bottom()-r)
            cap.arcTo(rect.right()-2*r,rect.bottom()-2*r,2*r,2*r,0,-90);p.drawPath(cap)
        text=index.data(Qt.DisplayRole) or ''
        fg=QColor('#eaf3ff' if _dark else '#10243e')
        muted=QColor('#9db8d4' if _dark else '#46617e')
        font=self.table.font();p.setFont(font)
        inner=opt.rect.adjusted(10,4,-10,-4)
        if index.column()==1:
            state=index.data(Qt.UserRole)
            colors={0:'#8fb6dd',1:'#2b7de0',2:'#d99a2b',3:'#1f9d6c',4:'#d9534f'}
            c=QColor(colors.get(state,'#2b7de0'))
            fm=p.fontMetrics();w=min(inner.width(),fm.horizontalAdvance(text)+46)
            pill=QRectF(inner.center().x()-w/2,inner.center().y()-15,w,30)
            bg=QColor(c);bg.setAlpha(46 if _dark else 34)
            p.setPen(QPen(c,1));p.setBrush(bg);p.drawRoundedRect(pill,15,15)
            p.setPen(Qt.NoPen);p.setBrush(c)
            dotx=pill.right()-13 if rtl else pill.left()+13
            p.drawEllipse(QPointF(dotx,pill.center().y()),3.5,3.5)
            p.setPen(fg);font.setWeight(QFont.DemiBold);font.setPixelSize(max(13,font.pixelSize()-2));p.setFont(font)
            p.drawText(pill.adjusted(8 if rtl else 18,0,-18 if rtl else -8,0),Qt.AlignCenter,p.fontMetrics().elidedText(text,Qt.ElideRight,int(pill.width())-36))
        elif index.column()==2:
            small=QFont(font);small.setPixelSize(max(14,font.pixelSize()-3));p.setFont(small)
            p.setPen(muted if text.startswith(('مشكلة','تعذّر','تعذر')) else fg)
            shown=p.fontMetrics().elidedText(text,Qt.ElideRight,int(inner.width()*1.7))
            p.drawText(inner,Qt.AlignCenter|Qt.TextWordWrap,shown)
            import re as _re
            m=_re.search(r'(\d+(?:\.\d+)?)\s*%',text)
            if m:
                pct=max(0,min(100,float(m.group(1))))/100
                bar=QRectF(inner.left()+10,opt.rect.bottom()-11,inner.width()-20,4)
                p.setPen(Qt.NoPen);p.setBrush(QColor(109,179,255,45));p.drawRoundedRect(bar,2,2)
                if pct:p.setBrush(QColor('#2b7de0'));p.drawRoundedRect(QRectF(bar.left(),bar.top(),bar.width()*pct,bar.height()),2,2)
        elif index.column()==0:
            font.setWeight(QFont.Medium);p.setFont(font);p.setPen(fg)
            align=Qt.AlignAbsolute|Qt.AlignVCenter|(Qt.AlignRight if rtl else Qt.AlignLeft)
            p.drawText(inner,align,p.fontMetrics().elidedText(text,Qt.ElideRight,inner.width()))
        else:
            small=QFont(font);small.setPixelSize(max(14,font.pixelSize()-3));p.setFont(small)
            p.setPen(muted);p.drawText(inner,Qt.AlignCenter,p.fontMetrics().elidedText(text,Qt.ElideRight,inner.width()))
        p.restore()

def style_table(table):
    table.setItemDelegate(JobRow(table))
    table.setMouseTracking(True)
    table.viewport().setMouseTracking(True)
    table.setShowGrid(False)
    table.setFrameShape(QFrame.NoFrame)
    table.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
    table.verticalHeader().setDefaultSectionSize(62)
    table.horizontalHeader().setFixedHeight(52)

_root=None
def typography(app,root,ar):
    global _root
    _root=root
    for path in (root/'fonts').glob('*.ttf'):
        QFontDatabase.addApplicationFont(str(path))
    # One type system for every element: IBM Plex Sans Arabic carries
    # Arabic and Latin on Windows; Segoe UI is only a fallback. Arabic
    # needs a touch more size and line height than Latin to read at
    # the same comfort, and never letter-spacing (it breaks joins).
    families=['IBM Plex Sans Arabic','Segoe UI','Tahoma'] if ar else ['Segoe UI','IBM Plex Sans Arabic','Tahoma']
    font=QFont(families[0])
    font.setFamilies(families)
    font.setPixelSize(17 if ar else 16)
    font.setWeight(QFont.Normal)
    font.setHintingPreference(QFont.PreferFullHinting)
    font.setStyleStrategy(QFont.PreferAntialias)
    try:font.setFeature(QFont.Tag('tnum'),1)  # tabular figures: speeds/percents don't jitter
    except Exception:pass
    app.setFont(font)
    # Force Fusion explicitly, before any window exists. On Windows the
    # default windowsvista style overrides QSS radii/indicators and
    # paints calendar/checkbox parts natively, which made the whole
    # Dynamic-Island look silently disappear on the user's machine
    # while Linux offscreen screenshots looked correct.
    fusion=QStyleFactory.create('Fusion')
    if fusion is not None:app.setStyle(fusion)
    else:app.setStyle('Fusion')

def shadow(widget,blur=26,dy=7,alpha=42):
    # Static soft shadow only (no blur effect on moving/large surfaces).
    effect=QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(blur)
    effect.setOffset(0,dy)
    effect.setColor(QColor(4,20,42,alpha))
    widget.setGraphicsEffect(effect)

def card(parent):
    frame=QFrame()
    frame.setObjectName('card')
    box=QVBoxLayout(frame)
    box.setContentsMargins(24,19,24,19)
    box.setSpacing(12)
    parent.addWidget(frame)
    shadow(frame)
    return box

def label(text,kind='muted'):
    w=QLabel(text)
    w.setObjectName(kind)
    if kind=='hint':w.setWordWrap(True)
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
    global _dark
    dark=win.dark.isChecked()
    _dark=dark
    # Dynamic Island language: solid near-black floating pills with
    # very large radii and soft shadows over a calm gradient.
    # Light is white/blue, dark is black/blue; no transparency.
    if dark:
        bg1,bg2='#02060d','#071426'
        fg,muted='#eaf3ff','#9db8d4'
        line='#1d3a5c'
        card='#0a1a2e'
        field='#061222'
        island='#010409'
        tint='#12325c'
        accent,primary,hover='#6db3ff','#1668d8','#2b7de0'
        head='#0d2440'
    else:
        bg1,bg2='#f7fbff','#e1edfb'
        fg,muted='#10243e','#46617e'
        line='#c7d9ef'
        card='#ffffff'
        field='#f2f7fd'
        island='#07182e'
        tint='#dbeafe'
        accent,primary,hover='#0b53b8','#0f63d6','#0a469b'
        head='#07182e'
    island_fg,island_muted='#f2f8ff','#9db8d4'
    suffix='-dark' if dark else ''
    assets=str(_root/'assets').replace('\\','/') if _root else 'assets'
    up_arrow=f'{assets}/arrow-up{suffix}.svg'
    down_arrow=f'{assets}/arrow-down{suffix}.svg'
    pal=QPalette()
    solid_bg=bg2
    solid_card='#0a1a2e' if dark else '#ffffff'
    for role,col in [(QPalette.Window,solid_bg),(QPalette.Base,solid_card),(QPalette.Button,solid_card),(QPalette.Text,fg),(QPalette.ButtonText,fg),(QPalette.WindowText,fg),(QPalette.PlaceholderText,muted),(QPalette.Highlight,primary),(QPalette.HighlightedText,'white')]:
        pal.setColor(role,QColor(col))
    QApplication.setPalette(pal)
    for cal in win.findChildren(QCalendarWidget):
        cal.setPalette(pal)
        view=cal.findChild(QAbstractItemView,'qt_calendar_calendarview')
        if view is not None:
            view.setPalette(pal);view.viewport().setPalette(pal)
            view.viewport().setAutoFillBackground(False)
    sheet=f"""
        QMainWindow {{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 {bg1},stop:0.55 {bg2},stop:1 {bg1})}}
        QStatusBar {{background:transparent;color:{muted};font-size:14px}}
        QStatusBar QLabel {{color:{muted};font-size:14px}}
        QWidget#root,QWidget#page,QScrollArea,QStackedWidget {{background:transparent;border:none}}
        QScrollArea > QWidget > QWidget {{background:transparent}}
        QFrame#panel {{background:{island};border:1px solid rgba(255,255,255,0.10);border-radius:34px}}
        QFrame#card {{background:{card};border:1px solid {line};border-radius:26px}}
        QLabel {{color:{fg};background:transparent}}
        QLabel#muted {{color:{muted};font-size:15px;line-height:145%}}
        QLabel#heading {{font-weight:700;font-size:30px;color:{fg}}}
        QLabel#section {{font-weight:650;font-size:19px;color:{fg}}}
        QLabel#brand {{color:{island_fg};font-weight:700;font-size:17px}}
        QLabel#islandMuted {{color:{island_muted};font-size:13.5px;line-height:140%}}
        QLineEdit,QComboBox,QAbstractSpinBox,QPlainTextEdit,QDateTimeEdit {{
            background:{field};color:{fg};border:1px solid {line};border-radius:16px;padding:8px 14px;
            selection-background-color:{primary};selection-color:white;gridline-color:{line}}}
        QPlainTextEdit#urls {{border-radius:18px;padding:12px}}
        QLineEdit:focus,QPlainTextEdit:focus,QComboBox:focus,QAbstractSpinBox:focus,QDateTimeEdit:focus {{border:1.5px solid {accent}}}
        QLineEdit:disabled,QPlainTextEdit:disabled {{color:{muted}}}
        QAbstractSpinBox {{padding:7px 40px 7px 12px;min-height:30px;border-radius:23px}}
        QAbstractSpinBox::up-button,QAbstractSpinBox::down-button {{
            subcontrol-origin:border;width:28px;background:{tint};border-left:1px solid {line}}}
        QAbstractSpinBox::up-button {{subcontrol-position:top right;border-top-right-radius:23px;border-bottom:1px solid {line}}}
        QAbstractSpinBox::down-button {{subcontrol-position:bottom right;border-bottom-right-radius:23px}}
        QAbstractSpinBox::up-button:hover,QAbstractSpinBox::down-button:hover {{background:{line}}}
        QAbstractSpinBox::up-arrow {{image:url({up_arrow});width:12px;height:11px}}
        QAbstractSpinBox::down-arrow {{image:url({down_arrow});width:12px;height:11px}}
        QAbstractSpinBox::up-arrow:disabled,QAbstractSpinBox::down-arrow:disabled {{opacity:0.4}}
        QLabel#fieldTitle {{color:{fg};font-weight:600;font-size:16px}}
        QLabel#hint {{color:{muted};font-size:13.5px;line-height:150%}}
        QLabel#unit {{color:{muted};font-weight:600;font-size:13.5px;background:{tint};border:1px solid {line};border-radius:14px;padding:6px 8px}}
        QFrame#stepper {{background:{field};border:1px solid {line};border-radius:24px}}
        QFrame#stepper:focus-within {{border:1.5px solid {accent}}}
        QSpinBox#stepperValue {{background:transparent;border:none;padding:4px 2px;font-weight:650;font-size:17px;color:{fg}}}
        QPushButton#stepperBtn {{background:{island};color:{island_fg};border:1px solid rgba(255,255,255,0.12);border-radius:19px;padding:0;font-size:20px;font-weight:700;min-height:0}}
        QPushButton#stepperBtn:hover {{background:{primary};color:white;border-color:{primary}}}
        QPushButton#stepperBtn:pressed {{background:{accent};color:white}}
        QPushButton#stepperBtn:disabled {{background:{tint};color:{muted};border-color:{line}}}
        QTableWidget {{background:transparent;color:{fg};border:none;padding:0;outline:0;selection-background-color:transparent;selection-color:{fg}}}
        QTableWidget::item {{padding:0;border:none;background:transparent}}
        QTableWidget::item:hover,QTableWidget::item:selected {{background:transparent;color:{fg}}}
        QHeaderView {{border:none;padding:0;background:transparent}}
        QHeaderView::section {{background:{head};color:{island_fg};padding:0px 12px;border:none;font-weight:650;font-size:15px}}
        QHeaderView::section:first {{border-top-left-radius:24px;border-bottom-left-radius:24px}}
        QHeaderView::section:last {{border-top-right-radius:24px;border-bottom-right-radius:24px}}
        QPushButton {{background:{field};color:{fg};border:1px solid {line};border-radius:21px;padding:9px 16px;font-weight:600;font-size:15.5px;min-height:24px}}
        QPushButton:hover {{background:{tint};color:{accent};border-color:{accent}}}
        QPushButton:pressed {{background:{tint}}}
        QPushButton:disabled {{color:{muted};background:{field};border-color:{line}}}
        QPushButton#nav {{text-align:{'right' if ar else 'left'};padding:12px 14px;border:1px solid transparent;border-radius:24px;color:{island_muted};background:transparent;font-size:15.5px;font-weight:600}}
        QPushButton#nav:hover {{background:rgba(255,255,255,0.10);color:{island_fg}}}
        QPushButton#nav:checked {{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {primary},stop:1 {hover});color:white;border-color:rgba(255,255,255,0.22)}}
        QPushButton#primary {{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {primary},stop:1 {hover});color:white;border:1px solid rgba(255,255,255,0.18);padding:10px 24px;border-radius:23px}}
        QPushButton#primary:hover {{background:{hover};color:white}}
        QPushButton#primary:disabled {{background:{line};color:{muted};border-color:{line}}}
        QPushButton#more {{border:none;background:transparent;color:{accent};border-radius:18px}}
        QPushButton#more:hover,QPushButton#more:checked {{background:{tint};color:{accent}}}
        QPushButton:focus {{border:2px solid {accent};outline:none}}
        QPushButton#nav:focus {{border:2px solid {accent}}}
        QCheckBox {{color:{fg};background:transparent;border:none;outline:none;padding:0}}
        QDateTimeEdit {{border-radius:23px;padding:8px 52px 8px 16px;min-height:28px}}
        QDateTimeEdit::drop-down {{subcontrol-origin:border;subcontrol-position:center right;width:42px;background:{tint};border:none;border-top-right-radius:22px;border-bottom-right-radius:22px}}
        QDateTimeEdit::drop-down:hover {{background:{primary}}}
        QDateTimeEdit::down-arrow {{image:url({down_arrow});width:15px;height:15px}}
        QCalendarWidget {{background:{card};color:{fg};border:1px solid {line};border-radius:26px;padding:10px}}
        QCalendarWidget QWidget {{background:transparent;color:{fg};alternate-background-color:transparent}}
        QCalendarWidget QWidget#qt_calendar_navigationbar {{background:{head};border-radius:22px;padding:4px}}
        QCalendarWidget QAbstractItemView {{background:transparent;color:{fg};border:none;outline:none;selection-background-color:transparent;selection-color:{fg}}}
        QCalendarWidget QToolButton {{background:transparent;color:{island_fg};border:none;padding:6px 10px;border-radius:18px;font-weight:650;font-size:16px}}
        QCalendarWidget QToolButton:hover {{background:rgba(255,255,255,0.14);color:white}}
        QCalendarWidget QToolButton#qt_calendar_prevmonth,QCalendarWidget QToolButton#qt_calendar_nextmonth {{font-size:24px;font-weight:400;padding:0}}
        QCalendarWidget QSpinBox {{background:{tint};color:{fg};border:none;border-radius:14px;padding:4px 8px}}
        QCalendarWidget QMenu {{background:{island};color:{island_fg};border-radius:18px;padding:6px}}
        QWidget#choicesPopup {{background:transparent;border:none}}
        QListView#choices {{background:transparent;border:none;padding:0;outline:none;color:{island_fg}}}
        QListView#choices::item {{background:transparent;border:none;padding:0}}
        QListView#choices QScrollBar:vertical {{background:transparent;width:8px;margin:14px 2px 14px 0}}
        QListView#choices QScrollBar::handle:vertical {{background:rgba(157,184,212,0.55);border-radius:4px;min-height:32px}}
        QListView#choices QScrollBar::handle:vertical:hover {{background:rgba(109,179,255,0.85)}}
        QMenu {{background:{island};border:1px solid rgba(255,255,255,0.14);padding:8px;border-radius:20px;color:{island_fg}}}
        QMenu::item {{padding:9px 18px;border-radius:13px;color:{island_fg};font-size:15.5px}}
        QMenu::item:selected {{background:rgba(255,255,255,0.12);color:white}}
        QToolTip {{background:{island};color:{island_fg};border:1px solid rgba(255,255,255,0.14);border-radius:12px;padding:7px 10px;font-size:14px}}
        QProgressBar {{background:{field};border:1px solid {line};border-radius:11px;text-align:center;color:{fg};min-height:20px;font-size:14px;font-weight:600}}
        QProgressBar::chunk {{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 {primary},stop:1 {accent});border-radius:10px}}
        QLineEdit,QAbstractSpinBox,QDateTimeEdit {{font-size:16px}}
        QPlainTextEdit {{font-size:16px;line-height:150%}}
        QMessageBox {{background:{card};color:{fg}}}
        QMessageBox QLabel {{color:{fg};font-size:16px;line-height:150%}}
        QMessageBox QPushButton {{min-width:104px}}
        QDialog {{background:{card};color:{fg}}}
        QScrollBar:vertical {{background:transparent;width:10px;margin:4px 2px}}
        QScrollBar::handle:vertical {{background:{line};border-radius:5px;min-height:36px}}
        QScrollBar::handle:vertical:hover {{background:{muted}}}
        QScrollBar:horizontal {{background:transparent;height:10px;margin:2px 4px}}
        QScrollBar::handle:horizontal {{background:{line};border-radius:5px;min-width:36px}}
        QScrollBar::add-line,QScrollBar::sub-line {{width:0;height:0}}
        QScrollBar::add-page,QScrollBar::sub-page {{background:transparent}}
        QPushButton#calDay {{background:transparent;border:none;border-radius:19px;padding:0;min-height:38px;font-size:15.5px;font-weight:550}}
        QPushButton#calDay:hover {{background:{tint}}}
        QPushButton#calDay[other="true"] {{color:{muted}}}
        QPushButton#calDay[selected="true"] {{background:{primary};color:white;font-weight:700}}
        QPushButton#calDay[today="true"] {{border:1.6px solid {accent}}}
        QPushButton#calNav {{background:{tint};border:none;border-radius:19px;padding:0;min-height:38px;font-size:22px;font-weight:600}}
        QLabel#calTitle {{font-weight:700;font-size:17px}}
        QLabel#calWeekday {{color:{muted};font-weight:650;font-size:12.5px}}
        QTimeEdit#calTime {{padding:4px 2px;border-radius:20px;font-size:16px;font-weight:650}}
    """
    # App-level, not window-level: popups (calendar, menus, dialogs)
    # are separate top-level windows on Windows and never inherited a
    # stylesheet set only on the main window.
    app=QApplication.instance()
    if app is not None:app.setStyleSheet(sheet)
    win.setStyleSheet(sheet)
    panel=win.findChild(QFrame,'panel')
    if panel is not None:shadow(panel,blur=34,dy=10,alpha=70)
    for b in win.findChildren(QPushButton):
        idx=b.property('glyph')
        if idx is not None:
            if b.objectName()=='more':idx=8 if b.isChecked() else 7
            if b.objectName()=='primary' or (b.objectName()=='nav' and b.isChecked()):
                color='white'
            elif b.objectName()=='nav':
                color=island_muted
            else:
                color=accent
            b.setIcon(symbol(idx,color))
            b.setIconSize(QSize(19,19))
