from connect import *
if len(sys.argv) in (4,5) and sys.argv[1]=='--photos' and valid(sys.argv[3]):
    import gallery_dl
    target=Path(sys.argv[2])
    sys.stdout=sys.stderr=open(target/'photos.log','w',encoding='utf8',buffering=1)
    extra=['--cookies-from-browser',sys.argv[4]] if len(sys.argv)==5 and sys.argv[4] in ('chrome','edge','firefox') else []
    sys.argv=['gallery-dl','--config-ignore']+extra+['--filter',"extension in ('jpg','jpeg','png','webp','gif','avif')",'--Print','after:FILE {_path}','-d',str(target),'--',sys.argv[3]]
    sys.exit(gallery_dl.main())
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *
from collections import deque
app=QApplication(sys.argv)
app.setApplicationName('Ultra Downloader')
guard=QLockFile(str(DATA/'app.lock'))
if not guard.tryLock(0):sys.exit()
prefs=QSettings(str(DATA/'options.ini'),QSettings.IniFormat)
get=prefs.value
ar=get('lang','ar')=='ar'
def t(a,b):return a if ar else b
app.setLayoutDirection(Qt.RightToLeft if ar else Qt.LeftToRight)
import appearance as style
style.typography(app,ROOT,ar)
icon=QIcon(str(ROOT/'ultra.ico'))
app.setWindowIcon(icon)
def row(layout,*widgets):
    h=QHBoxLayout()
    layout.addLayout(h)
    for w in widgets:
        if isinstance(w,str):w=QLabel(w)
        h.addWidget(w)
    return h
def button(label,fn,main=False,glyph=None):
    w=QPushButton(('  ' if glyph is not None else '')+label)
    if glyph is not None:w.setProperty('glyph',glyph)
    w.clicked.connect(lambda:fn())
    w.setObjectName('primary' if main else 'btn')
    w.setCursor(Qt.PointingHandCursor)
    return w
def combo(values):
    w=style.Picker()
    w.addItems(values)
    return w
def spin(maximum,value=0):
    w=QSpinBox()
    w.setRange(0,maximum)
    w.setValue(value)
    w.setLayoutDirection(Qt.LeftToRight)
    w.setAlignment(Qt.AlignCenter)
    w.setMinimumHeight(46)
    w.setMinimumWidth(118)
    w.setButtonSymbols(QAbstractSpinBox.UpDownArrows)
    w.setKeyboardTracking(False)
    return w
def check(key,label):
    w=QCheckBox(label)
    w.setChecked(get(key,'0')=='1')
    w.toggled.connect(lambda v:prefs.setValue(key,str(int(v))))
    return w
def edit(hint):
    w=QLineEdit()
    w.setPlaceholderText(hint)
    w.setLayoutDirection(Qt.LeftToRight)
    return w
def background(fn,*args):
    threading.Thread(target=fn,args=args,daemon=True).start()
states=[t('انتظار','Queued'),t('جارٍ التحميل','Running'),t('متوقف','Paused'),t('مكتمل','Done'),t('تعذر التحميل','Failed')]
class Window(QMainWindow):
    eventData=Signal(object)
    def __init__(self):
        super().__init__()
        self.setWindowTitle('Ultra Downloader')
        self.resize(1110,735)
        self.eventData.connect(self.receive)
        self.jobs={}
        self.db=self.openHistory()
        try:
            rows=list(self.db.execute('select id,data from jobs order by id desc'))
        except sqlite3.Error:
            self.db.close()
            self.db=self.openHistory(replace=True)
            rows=[]
        for i,d in rows:
            j=normalize_job(d)
            if j:self.jobs[i]=j
        self.active={}
        self.runSeq=0
        self.updating=False
        self.analyzing=False
        self.uploadQueue=None
        self.analysisSeq=0
        self.polling=False
        self.nextPoll=0
        root=QWidget()
        self.setCentralWidget(root)
        h=QHBoxLayout(root)
        h.setContentsMargins(0,0,0,0)
        panel=QFrame()
        panel.setObjectName('panel')
        panel.setFixedWidth(230)
        nav=QVBoxLayout(panel)
        nav.setContentsMargins(14,28,14,20)
        logo=QLabel()
        logo.setPixmap(icon.pixmap(42,42))
        brand=QLabel('Ultra Downloader')
        brand.setStyleSheet('font:600 16px "Segoe UI"')
        row(nav,logo,brand)
        nav.addSpacing(32)
        h.addWidget(panel)
        self.stack=QStackedWidget()
        self.stack.setAutoFillBackground(True)
        self.navGroup=QButtonGroup(self)
        self.navGroup.setExclusive(True)
        h.addWidget(self.stack,1)
        self.nav=[]
        pages=[]
        for idx,name in enumerate([t('تحميل جديد','New download'),t('قائمة التحميل','Queue'),t('السجل','History'),t('الإعدادات','Settings')]):
            b=button(name,lambda n=idx:self.page(n),glyph=idx)
            b.setObjectName('nav')
            b.setCheckable(True)
            self.navGroup.addButton(b,idx)
            nav.addWidget(b)
            self.nav.append(b)
            frame=QWidget()
            frame.setObjectName('page')
            frame.setAutoFillBackground(True)
            v=QVBoxLayout(frame)
            v.setContentsMargins(26,19,26,20)
            v.setSpacing(12)
            v.addWidget(style.label(name,'heading'))
            pages.append(v)
            if idx in (0,3):
                area=QScrollArea()
                area.setObjectName('page')
                area.setAutoFillBackground(True)
                area.viewport().setAutoFillBackground(True)
                area.setWidgetResizable(True)
                area.setWidget(frame)
                self.stack.addWidget(area)
            else:self.stack.addWidget(frame)
        nav.addStretch()
        self.count=QLabel()
        nav.addWidget(self.count)
        nav.addWidget(style.label('v1.2.0    •    Windows x64'))
        v,q,hist,s=pages
        source=style.card(v)
        self.urls=QPlainTextEdit()
        self.urls.setObjectName('urls')
        self.urls.setLayoutDirection(Qt.LeftToRight)
        self.urls.setPlaceholderText(t('ألصق الرابط هنا','Paste a link here'))
        opt=self.urls.document().defaultTextOption()
        opt.setTextDirection(Qt.LeftToRight)
        self.urls.document().setDefaultTextOption(opt)
        self.urls.setFixedHeight(104)
        row(source,style.label(t('روابط التحميل','Download links'),'section'),button(t('لصق','Paste'),self.pasteLinks,glyph=4)).setStretch(0,1)
        source.addWidget(self.urls)
        row(source,style.label(t('ضع كل رابط في سطر مستقل','Enter one URL per line')),button(t('تحليل أول رابط','Analyze first link'),self.analyze,glyph=5),button(t('تحميل بأعلى جودة','Best quality'),lambda:self.add(best=True),True,0)).setStretch(0,1)
        preview=style.card(v)
        self.previewFrame=preview.parentWidget()
        self.previewFrame.hide()
        self.pic=QLabel()
        self.pic.setFixedSize(125,70)
        self.title=QLabel(t('تفاصيل الوسائط','Media details'))
        self.title.setWordWrap(True)
        self.title.setTextFormat(Qt.PlainText)
        self.title.setMaximumHeight(98)
        row(preview,self.pic,self.title).setStretch(1,1)
        self.info=QPlainTextEdit()
        self.info.setReadOnly(True)
        self.info.setLayoutDirection(Qt.LeftToRight)
        self.info.setPlaceholderText('ID    Format    Resolution    FPS    HDR    Video    Audio    Size')
        self.info.setFixedHeight(154)
        preview.addWidget(self.info)
        self.urls.textChanged.connect(lambda:(setattr(self,'analysisSeq',self.analysisSeq+1),self.previewFrame.hide()))
        custom=style.card(v)
        self.more=button(t('خيارات إضافية','More options'),lambda:None,glyph=7)
        self.more.setObjectName('more')
        self.more.setCheckable(True)
        row(custom,style.label(t('تخصيص التحميل','Customize download'),'section'),self.more).setStretch(0,1)
        self.fmt=combo(['MKV','MP4','WEBM','MP3','WAV','Photos'])
        self.quality=combo([t('الأفضل','Best'),'4320p','2160p','1440p','1080p','720p','480p','360p'])
        settings=row(custom,t('الصيغة','Format'),self.fmt,t('الجودة','Quality'),self.quality)
        settings.setStretch(1,1)
        settings.setStretch(3,1)
        advanced=QWidget()
        details=QVBoxLayout(advanced)
        details.setContentsMargins(0,6,0,6)
        custom.addWidget(advanced)
        advanced.hide()
        self.more.toggled.connect(advanced.setVisible)
        self.more.toggled.connect(lambda on:self.theme())
        self.sub=QCheckBox(t('ترجمة عربية وإنجليزية','AR / EN subtitles'))
        self.thumb=QCheckBox(t('الصورة المصغرة','Thumbnail'))
        row(details,self.sub,self.thumb)
        self.play=QCheckBox(t('قائمة / قناة','Playlist / channel'))
        self.items=edit(t('أرقام مثل 1,3-6 أو فارغ للكل','Items 1,3-6 or blank for all'))
        self.clip=edit('00:00:10-00:01:30')
        row(details,self.play,self.items,t('مقطع','Clip'),self.clip)
        self.when=QDateTimeEdit(QDateTime.currentDateTime())
        self.when.setCalendarPopup(True)
        self.when.setLayoutDirection(Qt.LeftToRight)
        self.when.setDisplayFormat('yyyy-MM-dd HH:mm')
        self.scheduled=QCheckBox(t('جدولة','Schedule'))
        row(details,self.scheduled,self.when)
        self.fmt.currentIndexChanged.connect(lambda n:self.quality.setEnabled(n<3))
        self.pathLabel=style.label('')
        self.pathLabel.setLayoutDirection(Qt.LeftToRight)
        self.pathLabel.setTextFormat(Qt.PlainText)
        self.pathLabel.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        row(custom,button(t('مجلد الحفظ','Save to'),self.folder,glyph=6),self.pathLabel,button(t('إضافة إلى القائمة','Add to queue'),self.add,False,0)).setStretch(1,1)
        v.addStretch()
        self.views=[]
        for pageIndex,page in enumerate([q,hist]):
            search=edit(t('بحث بالعنوان أو الرابط','Search title or URL'))
            filt=combo([t('كل الحالات','All states')]+states)
            search.setClearButtonEnabled(True)
            search.setLayoutDirection(app.layoutDirection())
            search.setMinimumHeight(46)
            filt.setMinimumWidth(182)
            row(page,search,filt).setStretch(0,1)
            table=QTableWidget(0,4)
            table.setHorizontalHeaderLabels([t('العنوان','Title'),t('الحالة','State'),t('التقدم والتفاصيل','Progress and details'),t('الموعد','Scheduled')])
            table.horizontalHeader().setSectionResizeMode(0,QHeaderView.Stretch)
            table.horizontalHeader().setFixedHeight(50)
            table.horizontalHeader().setMinimumSectionSize(95)
            table.setColumnWidth(1,135)
            table.setColumnWidth(2,287)
            table.setColumnWidth(3,125)
            table.setSelectionBehavior(QAbstractItemView.SelectRows)
            table.setSelectionMode(QAbstractItemView.SingleSelection)
            table.setEditTriggers(QAbstractItemView.NoEditTriggers)
            table.verticalHeader().hide()
            table.verticalHeader().setDefaultSectionSize(49)
            table.setShowGrid(False)
            table.controls=[button(label,lambda k=k,w=table:self.action(w,k)) for k,label in enumerate([t('إيقاف مؤقت','Pause'),t('استكمال / إعادة','Resume / retry'),t('فتح الملف','Open file'),t('المجلد','Folder'),t('تفاصيل','Details'),t('حذف','Delete')])]
            row(page,*table.controls)
            if pageIndex==0:
                table.allControls=[button(t('إيقاف الكل','Pause all'),self.pauseAll),button(t('استكمال الكل','Resume all'),self.resumeAll)]
                row(page,*table.allControls).addStretch()
            table.itemSelectionChanged.connect(lambda w=table:self.controls(w))
            page.addWidget(table,1)
            overlay=QVBoxLayout(table.viewport())
            overlay.setContentsMargins(0,0,0,0)
            table.empty=QWidget()
            empty=QVBoxLayout(table.empty)
            empty.setAlignment(Qt.AlignCenter)
            image=QLabel()
            image.setPixmap(style.symbol(2 if page is hist else 0,'#388e86').pixmap(44,44))
            empty.addWidget(image,0,Qt.AlignCenter)
            table.emptyText=style.label('','section')
            empty.addWidget(table.emptyText,0,Qt.AlignCenter)
            table.emptyButton=button('',lambda w=table:self.resetOrAdd(w),True)
            empty.addWidget(table.emptyButton,0,Qt.AlignCenter)
            overlay.addWidget(table.empty,0,Qt.AlignCenter)
            self.views.append((table,search,filt))
            debounce=QTimer(self)
            debounce.setSingleShot(True)
            debounce.setInterval(180)
            debounce.timeout.connect(self.refresh)
            table.debounce=debounce
            search.textChanged.connect(lambda _text,d=debounce:d.start())
            filt.currentIndexChanged.connect(self.refresh)
        self.dest=edit('')
        self.dest.setText(str(get('folder',str(Path.home()/'Downloads'/'Ultra')) or Path.home()/'Downloads'/'Ultra'))
        self.dest.setReadOnly(True)
        self.dest.textChanged.connect(self.showPath)
        self.showPath(self.dest.text())
        row(s,self.dest,button(t('مجلد الحفظ','Destination'),self.folder))
        self.group=combo([t('مجلد واحد','Single folder'),t('حسب الموقع','By site'),t('حسب القناة','By channel')])
        self.group.setMinimumWidth(176)
        self.group.setCurrentIndex(safe_int(get('group',1),1,0,2))
        self.limit=spin(10,safe_int(get('limit',2),2,1,10))
        self.limit.setMinimum(1)
        self.rate=spin(999999,safe_int(get('rate',0),0,0,999999))
        for key,w,sig in [('limit',self.limit,self.limit.valueChanged),('rate',self.rate,self.rate.valueChanged),('group',self.group,self.group.currentIndexChanged)]:
            sig.connect(lambda n,k=key:prefs.setValue(k,n))
        row(s,self.group,t('التزامن','Concurrent'),self.limit,t('السرعة لكل مهمة','Rate per job'),self.rate,style.label('KiB/s'),style.label(t('0 = بلا حد','0 = unlimited')))
        self.cookies=combo([t('بدون كوكيز','No cookies'),'Chrome','Edge','Firefox'])
        self.cookies.setCurrentIndex(safe_int(get('cookies',0),0,0,3))
        self.cookies.currentIndexChanged.connect(lambda n:prefs.setValue('cookies',n))
        row(s,t('كوكيز المتصفح للمواقع اللي بتطلب تسجيل دخول','Browser cookies for login-walled sites'),self.cookies,style.label(t('اختياري — بيقرأ جلسة المتصفح المختار بس','Optional — reads only the chosen browser session')))
        self.dark=check('dark',t('الوضع الليلي','Dark mode'))
        self.dark.toggled.connect(self.theme)
        self.monitor=check('monitor',t('التقاط الروابط المنسوخة','Capture copied links'))
        self.hideTray=check('tray',t('إغلاق إلى الخلفية','Close to tray'))
        row(s,self.dark,self.monitor,self.hideTray)
        row(s,button(t('English • بعد إعادة التشغيل','العربية • restart required'),self.language),button(t('تحديث محرك yt-dlp','Update yt-dlp'),lambda:self.work(self.updateEngine)))
        s.addWidget(QLabel('<h3>'+t('التكاملات الاختيارية','Optional integrations')+'</h3>'))
        self.drive=check('upload',t('رفع تلقائي إلى Drive','Auto-upload to Drive'))
        row(s,self.drive,button('Google OAuth • Desktop JSON',self.oauth))
        self.bot=check('telegram','Telegram')
        self.token=edit('Bot token')
        self.token.setEchoMode(QLineEdit.Password)
        self.uid=edit('Telegram user ID')
        self.uid.setText(str(get('uid','') or ''))
        row(s,self.bot,self.uid,self.token,button(t('حفظ','Save'),self.saveBot))
        s.addWidget(QLabel(t('عنوان ملف JSON اختياري للتحقق من تحديث البرنامج','Optional release manifest URL')))
        self.release=edit('https://…/version.json')
        self.release.setText(str(get('release','') or ''))
        row(s,self.release,button(t('فحص التحديث','Check version'),lambda:self.checkVersion()))
        s.addStretch()
        self.tray=QSystemTrayIcon(icon,self)
        self.menu=QMenu()
        self.menu.addAction('Ultra Downloader',self.restore)
        self.menu.addAction(t('خروج','Quit'),self.quitApp)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(lambda reason:self.restore() if reason==QSystemTrayIcon.Trigger else None)
        self.tray.show()
        app.clipboard().dataChanged.connect(self.capture)
        self.theme()
        self.page(0)
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(800)
        self.refresh()

    def openHistory(self,replace=False):
        path=DATA/'history.sqlite'
        if replace and path.exists():
            backup=path.with_name(path.name+'.corrupt-'+time.strftime('%Y%m%d-%H%M%S'))
            try:path.replace(backup)
            except OSError:path=DATA/'history-recovered.sqlite'
        try:
            db=sqlite3.connect(path)
            db.execute('CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, data TEXT)')
            db.commit()
            return db
        except sqlite3.Error:
            if replace:raise
            return self.openHistory(replace=True)
    def page(self,n):
        for i in range(self.stack.count()):
            if i!=n:self.stack.widget(i).hide()
        self.stack.setCurrentIndex(n)
        current=self.stack.currentWidget()
        current.show()
        current.raise_()
        for i,b in enumerate(self.nav):b.setChecked(n==i)
        self.stack.update()
        current.repaint()
        if hasattr(self,'views'):self.refresh()
    def theme(self):
        style.paint(self,ar)
    def pasteLinks(self):
        text=app.clipboard().text().strip()
        if text:self.urls.appendPlainText(text)
        self.urls.setFocus()
    def showPath(self,path):
        self.pathLabel.setText(self.pathLabel.fontMetrics().elidedText(QDir.toNativeSeparators(path),Qt.ElideMiddle,305))
        self.pathLabel.setToolTip(path)
    def note(self,msg):self.statusBar().showMessage(str(msg),13000)
    def folder(self):
        p=QFileDialog.getExistingDirectory(self,'Ultra Downloader',self.dest.text())
        if p:self.dest.setText(p);prefs.setValue('folder',p)
    def language(self):
        prefs.setValue('lang','en' if ar else 'ar')
        self.note(t('أعد تشغيل البرنامج لتطبيق اللغة','Restart to apply'))
    def capture(self):
        u=app.clipboard().text().strip()
        if self.monitor.isChecked() and valid(u) and u not in self.urls.toPlainText().splitlines():self.urls.appendPlainText(u)
    def saveBot(self):
        if self.token.text():
            secret('bot',self.token.text().strip())
            self.token.clear()
            prefs.setValue('offset',0)
        prefs.setValue('uid',self.uid.text().strip())
        self.note(t('تم الحفظ','Saved'))
    def oauth(self):
        path=QFileDialog.getOpenFileName(self,'OAuth','','JSON (*.json)')[0]
        if path:self.work(lambda:login(path))
    def checkVersion(self):
        u=self.release.text().strip()
        if not valid(u) or not u.startswith('https://'):return self.note('HTTPS URL required')
        prefs.setValue('release',u)
        self.work(lambda:'Installed 1.2.0 • Latest '+str(requests.get(u,timeout=10).json()['version']))
    def updateEngine(self):
        if self.active or self.analyzing:raise ValueError(t('أوقف التحميلات الشغالة الأول قبل تحديث yt-dlp','Pause running downloads before updating yt-dlp'))
        if self.updating:raise ValueError(t('التحديث شغال أصلًا','Update already running'))
        self.updating=True
        try:
            p=launch([str(BIN/'yt-dlp.exe'),'--ignore-config','-U'])
            out=p.communicate(timeout=300)[0]
            version=launch([str(BIN/'yt-dlp.exe'),'--ignore-config','--version']).communicate(timeout=60)[0].strip()
            targets=launch([str(BIN/'yt-dlp.exe'),'--ignore-config','--list-impersonate-targets']).communicate(timeout=60)[0]
        finally:self.updating=False
        note=t('محاكاة المتصفح متاحة','Browser impersonation available') if 'Chrome' in targets and 'unavailable' not in targets.split('Chrome')[1].splitlines()[0] else t('تحذير: محاكاة المتصفح غير متاحة في نسخة yt-dlp دي','Warning: impersonation unavailable in this yt-dlp build')
        return (out[-300:]+'\nyt-dlp '+version+' • '+note).strip()
    def work(self,fn,kind='note'):
        def run():
            try:self.eventData.emit((kind,fn() or 'OK'))
            except Exception as e:self.eventData.emit(('boterr' if kind=='bot' else 'error',str(e)))
        self.note('…')
        background(run)
    def analyze(self):
        u=self.urls.toPlainText().strip().partition('\n')[0].strip()
        if not valid(u):return self.note(t('الرابط غير صالح','Invalid URL'))
        if self.analyzing:return self.note(t('التحليل شغال، استنى يخلص','Analysis already running'))
        play=self.play.isChecked()
        cookies=['','chrome','edge','firefox'][self.cookies.currentIndex()]
        self.analyzing=True
        self.analysisSeq+=1
        seq=self.analysisSeq
        self.pic.clear()
        self.previewFrame.show()
        self.title.setText('…')
        self.info.clear()
        self.note('…')
        def run():
            try:self.eventData.emit(('info',inspect_url(u,play,cookies),seq))
            except Exception as e:self.eventData.emit(('error',str(e),seq))
        background(run)
    def receive(self,event):
        k,d=event[:2]
        if k in ('info','error') and len(event)>2:
            self.analyzing=False
            if event[2]!=self.analysisSeq:return
        if k=='info':
            title,dur,rows,pic=d
            self.title.setText(title+'\n'+dur)
            self.title.setToolTip(title)
            self.info.setPlainText('\n'.join(rows))
            if pic:
                p=QPixmap()
                p.loadFromData(pic)
                self.pic.setPixmap(p.scaled(self.pic.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
            self.note('')
        elif k=='bot':
            self.polling=False
            offset,urls=d
            if self.bot.isChecked():
                for u in urls:
                    if self.add(True,u):
                        self.notifyBot('وصل الرابط ✅ بدأ التحميل على اللاب، وهبعتلك الملف هنا لما يخلص (لو حجمه لحد 50 MB).')
                    else:
                        self.notifyBot('الرابط ده موجود أصلًا في قائمة التحميل، مش هضيفه تاني.')
                prefs.setValue('offset',offset)
        elif k=='boterr':
            self.polling=False
            self.nextPoll=time.time()+45
            self.note(d)
        elif k=='error':
            self.note(d)
            if self.title.text()=='…':self.info.setPlainText(d);self.title.clear()
        elif k=='note':self.note(d)
        else:
            if d not in self.jobs:return
            j=self.jobs[d]
            value=event[2]
            gen=event[3] if len(event)>3 else None
            handle=self.active.get(d)
            if gen is not None and (handle is None or handle[2]!=gen):
                return
            if k=='end':
                self.active.pop(d,None)
                if j['state']==1:
                    if value:
                        summary,retry=failure(value,ar)
                        j['error']=value
                        j['tries']+=1
                        j['state']=4 if not retry or j['tries']>=3 else 0
                        j['detail']=summary
                        if j['state']==0:
                            j['at']=time.time()+20*j['tries']
                            j['detail']+=t(f" إعادة تلقائية ({j['tries']}/3) بعد {20*j['tries']} ثانية.",f" Retrying ({j['tries']}/3) in {20*j['tries']}s.")
                        else:
                            self.tray.showMessage(t('تعذّر التحميل','Failed'),summary)
                            if j.get('remote'):self.notifyBot('تعذّر التحميل ❌ '+summary)
                    else:
                        partial=j.get('partial','')
                        if partial:
                            # Partial is resumable, not done: keep it in the
                            # queue as failed so Resume can fetch the rest.
                            j.update(state=4,error=partial,detail=t('اكتمل جزئيًا — ','Completed partially — ')+failure(partial,ar)[0]+t(' دوس استكمال لإكمال الباقي.',' Press Resume to fetch the rest.'))
                            self.tray.showMessage(t('اكتمل جزئيًا','Partially completed'),j['title'])
                            if j.get('remote'):self.notifyBot('اكتمل التحميل جزئيًا ⚠️ اللي اتحمّل موجود على اللاب. دوس «استكمال» في البرنامج لإكمال الباقي، وبعدها هبعتلك الملف هنا.')
                        else:
                            detail=('100%' if not j.get('silent') else t('100% • فيديو بلا مسار صوت','100% • No audio track'))
                            j.update(state=3,error='',detail=detail)
                            self.tray.showMessage(t('اكتمل التحميل','Completed'),j['title'])
                            if j.get('remote'):self.deliverBot(j)
                self.save(d)
                self.refresh()
            elif j['state']==1:
                if k=='partial':j['partial']=value
                elif k=='file':
                    j['file']=value
                    if value not in j.setdefault('files',[]):j['files'].append(value)
                    if self.drive.isChecked():self.queueUpload(value)
                else:j[k]=value
    def queueUpload(self,path):
        import queue as queue_module
        if self.uploadQueue is None:
            self.uploadQueue=queue_module.Queue()
            def worker():
                while True:
                    item=self.uploadQueue.get()
                    try:upload(item)
                    except Exception as e:self.eventData.emit(('error',str(e)))
                    finally:self.uploadQueue.task_done()
            background(worker)
        self.uploadQueue.put(path)
    def save(self,i,commit=True):
        self.db.execute('insert or replace into jobs values(?,?)',(i,json.dumps(self.jobs[i])))
        if commit:self.db.commit()
    def add(self,best=False,remote=None):
        lines=[remote] if remote else [x.strip() for x in self.urls.toPlainText().splitlines() if x.strip()]
        invalid=[x for x in lines if not valid(x)]
        lines=[x for x in lines if valid(x)]
        if not lines:return self.note(t('تحقق من الروابط','Check URLs'))
        items='' if remote else self.items.text().strip()
        clip='' if remote else self.clip.text().strip()
        if items and not re.fullmatch(r'[1-9]\d*(?:-[1-9]\d*)?(?:,[1-9]\d*(?:-[1-9]\d*)?)*',items):return self.note('1,3-6')
        if clip and (not re.fullmatch(r'\d\d:[0-5]\d:[0-5]\d-\d\d:[0-5]\d:[0-5]\d',clip) or clip[:8]>=clip[9:]):return self.note('00:00:10-00:01:30')
        # Bot jobs download as MP4 (H.264/AAC preferred in engine.command)
        # so the file sent back plays in Telegram/iPhone; manual Best
        # quality stays MKV. Height 0 = best available.
        o=dict(dir=self.dest.text(),group=self.group.currentIndex(),rate=self.rate.value(),cookies=['','chrome','edge','firefox'][self.cookies.currentIndex()],fmt='MP4' if remote else ('MKV' if best else self.fmt.currentText()),height=0 if best or remote or not self.quality.currentIndex() else int(self.quality.currentText()[:-1]),subs=self.sub.isChecked() and not remote,thumb=self.thumb.isChecked() and not remote,all=bool(not remote and (self.play.isChecked() or items)),items=items,clip=clip)
        if o['fmt'] in ('MP3','WAV','Photos'):o['height']=0
        if o['fmt']=='Photos' and (clip or items or o['all']):
            return self.note(t('ألغِ القص واختيار القائمة عند تحميل الصور','Clear clip and playlist options for photos'))
        added=0
        duplicate=[]
        opt_keys=('fmt','clip','items','all','height','subs','thumb','dir','group','rate','cookies')
        existing={(identity(j['url'],j['opts']['all']),tuple(j['opts'].get(k) for k in opt_keys)) for j in self.jobs.values() if j['state']!=3 or Path(j['file']).is_file()}
        next_id=max(self.jobs,default=0)+1
        for u in lines:
            key=(identity(u,o['all']),tuple(o[k] for k in opt_keys))
            if key in existing:
                duplicate.append(u)
                continue
            existing.add(key)
            i=next_id;next_id+=1
            self.jobs[i]=dict(url=u,opts=dict(o),title=u,state=0,at=self.when.dateTime().toSecsSinceEpoch() if self.scheduled.isChecked() and not remote else time.time(),detail='',file='',files=[],remote=bool(remote),tries=0,error='',partial='',silent=False)
            self.save(i,commit=False)
            added+=1
        if added:self.db.commit()
        self.refresh()
        if not remote:
            if added:
                self.urls.setPlainText('\n'.join(invalid))
                self.page(1)
            message=t('تمت الإضافة','Added')+f' {added}'
            if duplicate:message+=t(' • مكرر ',' • Duplicates ')+str(len(duplicate))
            if invalid:message+=t(' • روابط غير صالحة بقيت في الإدخال ',' • Invalid links left in input ')+str(len(invalid))
            self.note(message)
        return added
    def notifyBot(self,text):
        # Status messages only for bot jobs, and only while Telegram is
        # enabled; a missing/deleted token makes send_message a no-op.
        if not self.bot.isChecked():return
        uid=str(get('uid','') or '')
        def run():
            try:send_message(uid,text)
            except Exception:pass
        background(run)
    def deliverBot(self,j):
        if not self.bot.isChecked():return
        uid=str(get('uid','') or '')
        paths=list(j.get('files') or ([j['file']] if j.get('file') else []))
        title=j.get('title','')
        background(lambda:telegram_result(uid,paths,title))
    def tick(self):
        if self.bot.isChecked() and not self.polling and time.time()>self.nextPoll:
            self.polling=True
            uid,off=str(get('uid','') or ''),safe_int(get('offset',0),0,0)
            background(self.pollBot,uid,off)
        if not self.updating:
            for i in sorted(self.jobs):
                if len(self.active)>=self.limit.value():break
                j=self.jobs[i]
                if j['state']==0 and j['at']<=time.time() and i not in self.active:
                    j.update(state=1,detail=t('جارٍ الاتصال…','Connecting…'),silent=False,error='',partial='')
                    self.save(i)
                    self.runSeq+=1
                    handle=self.active[i]=[None,False,self.runSeq]
                    background(self.download,i,j,handle)
        if self.active:self.refresh('tick')
    def pollBot(self,uid,off):
        try:self.eventData.emit(('bot',messages(uid,off)))
        except Exception as e:self.eventData.emit(('boterr',str(e)))
    def download(self,i,j,handle):
        gen=handle[2]
        def emit(kind,value):
            self.eventData.emit((kind,i,value,gen))
        error=''
        try:
            check_folder(j['opts']['dir'])
            photos=j['opts']['fmt']=='Photos'
            folder=Path(j['opts']['dir'])/'Photos'/str(i) if photos else None
            if photos:folder.mkdir(parents=True,exist_ok=True)
            destination=folder if photos else j['opts']['dir']
            variants=[0] if photos else download_variants(j['url'],j['opts'].get('cookies',''))
            found=False
            emitted=set()
            def accept(path):
                nonlocal found
                found=True
                if path not in emitted:
                    emitted.add(path)
                    emit('file',path)
            def verify(path):
                if photos:
                    from PIL import Image
                    with Image.open(path) as image:image.verify()
                    return True
                return verify_media(path,j['opts']['fmt'])
            # A finished file from an earlier attempt: accept it without
            # re-downloading; a corrupt one is moved aside so the fresh
            # download is not blocked by --no-overwrites forever.
            if not photos and not j['opts']['all']:
                for path in existing_outputs(destination,j['url'],j['opts']):
                    try:
                        if not verify(path):emit('silent',True)
                    except Exception:
                        try:Path(path).replace(Path(path).with_name(Path(path).name+'.bad-'+time.strftime('%H%M%S')))
                        except OSError:pass
                        continue
                    accept(path)
                if found:
                    emit('end','')
                    return
            before=set()
            if photos:
                before={str(x) for x in folder.rglob('*') if x.is_file()}
            for variant in variants:
                if handle[1] or found:break
                logs=deque(maxlen=40)
                bad=[]
                code=1
                restarted=False
                while True:
                    if photos:
                        args=[sys.executable]+([] if getattr(sys,'frozen',False) else [__file__])
                        args+=['--photos',str(folder),j['url']]
                        if j['opts'].get('cookies'):args.append(j['opts']['cookies'])
                    else:args=command(j['url'],j['opts'],variant)
                    if variant:emit('detail',t('جارٍ تجربة طريقة اتصال بديلة…','Trying an alternate connection method…'))
                    proc=handle[0]=launch(args)
                    if handle[1]:stop(proc)
                    import queue as queue_module
                    lines=queue_module.Queue()
                    def reader(proc=proc,lines=lines):
                        try:
                            for line in proc.stdout:lines.put(line)
                        except Exception:pass
                        lines.put(None)
                    background(reader)
                    last_activity=time.time()
                    while True:
                        try:line=lines.get(timeout=5)
                        except queue_module.Empty:
                            if handle[1]:
                                stop(proc)
                                continue
                            # Stall watchdog: no output at all for 3
                            # minutes means a hung connection/ffmpeg,
                            # not a slow download (progress lines flow).
                            if time.time()-last_activity>180 and proc.poll() is None:
                                logs.append('ERROR: Download stalled: no progress output for 180 seconds (timed out)')
                                stop(proc)
                            continue
                        if line is None:break
                        last_activity=time.time()
                        tag,_,v=line.strip().partition(' ')
                        if tag=='PROG':emit('detail',' '.join(v.replace('N/A','').split()))
                        elif tag=='NAME':emit('title',v)
                        elif tag=='FILE':
                            emit('detail',t('جارٍ فحص الملف…','Checking file…'))
                            try:
                                path=checked_output(v,destination,j['opts']['fmt'])
                                if not verify(path):emit('silent',True)
                            except Exception as err:
                                bad.append(str(err))
                                continue
                            accept(path)
                        elif line.strip():logs.append(line.strip())
                    code=proc.wait()
                    # HTTP 416: the .part file no longer matches the
                    # source; discard it and restart this variant once.
                    if not found and not restarted and not handle[1] and re.search(r'http error 416|requested range not satisfiable',error_lines(logs),re.I):
                        restarted=True
                        root=Path(destination)
                        for part in root.rglob('*'+output_key(j['url'],j['opts'])+'*.part'):
                            try:part.unlink()
                            except OSError:pass
                        logs.clear();bad=[]
                        continue
                    break
                if photos:
                    log=folder/'photos.log'
                    if log.is_file():logs.extend(log.read_text(encoding='utf8',errors='replace').splitlines()[-40:])
                    for candidate in folder.rglob('*'):
                        if candidate.is_file() and candidate.suffix.lower() in IMAGE_EXTENSIONS:
                            if code and str(candidate) in before:continue
                            try:
                                path=checked_output(candidate,folder,'Photos')
                                verify(path)
                            except Exception as err:
                                bad.append(str(err))
                                continue
                            accept(path)
                elif not found:
                    for path in existing_outputs(destination,j['url'],j['opts']):
                        try:
                            if not verify(path):emit('silent',True)
                        except Exception as err:
                            bad.append(str(err))
                            continue
                        accept(path)
                if found:
                    partial=error_lines(logs) if code else ''
                    if bad:partial=(partial+'\n' if partial else '')+'\n'.join(bad[-3:])
                    if partial and (code or bad):emit('partial',partial)
                    error=''
                    break
                error=bad[-1] if bad and not logs else (error_lines(logs) or 'No media')
                # Only site-block / network failures are worth another
                # connection method; login, format, disk etc. would repeat.
                if handle[1] or not re.search(r'403|412|blocked|captcha|unexpected response|unable to (?:extract|download)|timed out|timeout|connection|impersonate|fresh cookies|sign in',error,re.I):break
        except Exception as e:error=str(e)
        emit('end',error)
    def resetOrAdd(self,table):
        for w,search,filt in self.views:
            if w is table:
                if search.text() or filt.currentIndex():
                    search.clear()
                    filt.setCurrentIndex(0)
                else:
                    self.page(0)
                    self.urls.setFocus()
    def controls(self,table):
        selected=table.selectionModel().selectedRows()
        j=self.jobs[table.ids[selected[0].row()]] if selected and selected[0].row()<len(table.ids) else None
        for b,enabled in zip(table.controls,[j and j['state'] in (0,1),j and j['state'] in (2,4),j and j['file'],j,j,j and j['state']!=1]):
            b.setEnabled(bool(enabled))
        if hasattr(table,'allControls'):
            table.allControls[0].setEnabled(any(x['state'] in (0,1) for x in self.jobs.values()))
            table.allControls[1].setEnabled(any(x['state'] in (2,4) for x in self.jobs.values()))
    def refresh(self,*args):
        self.count.setText(t('قيد التنفيذ','Running')+f'   {len(self.active)} '+t('من','of')+f' {self.limit.value()}')
        current=self.stack.currentIndex() if hasattr(self,'stack') else 1
        for idx,(table,search,filt) in enumerate(self.views):
            # Queue is page 1, history page 2; a hidden table does not
            # need rebuilding on every progress tick.
            if args and current!=idx+1:continue
            needle=search.text().lower()
            ids=[i for i,j in sorted(self.jobs.items(),reverse=True) if (idx or j['state']!=3 or filt.currentIndex()==4) and (not needle or needle in (j['url']+j['title']).lower()) and filt.currentIndex() in (0,j['state']+1)]
            table.empty.setVisible(not ids)
            if not ids:
                filtered=search.text() or filt.currentIndex()
                table.emptyText.setText(t('لا توجد نتائج مطابقة','No matching downloads') if filtered else (t('السجل فارغ','No history yet') if idx else t('لا توجد تحميلات حاليًا','No downloads in the queue')))
                table.emptyButton.setText(t('مسح الفلاتر','Clear filters') if filtered else t('تحميل جديد','New download'))
            if getattr(table,'ids',None)!=ids:
                selected=table.selectionModel().selectedRows()
                keep=table.ids[selected[0].row()] if selected and getattr(table,'ids',None) and selected[0].row()<len(table.ids) else None
                table.ids=ids
                table.setRowCount(len(ids))
                if keep in ids:table.selectRow(ids.index(keep))
                else:table.clearSelection()
            for r,i in enumerate(ids):
                j=self.jobs[i]
                for c,x in enumerate([j['title'],states[j['state']],j['detail'],time.strftime('%Y-%m-%d %H:%M',time.localtime(j['at']))]):
                    item=table.item(r,c)
                    if item is None:item=QTableWidgetItem();table.setItem(r,c,item)
                    if item.text()!=x:item.setText(x);item.setToolTip(x)
                    if c:item.setTextAlignment(Qt.AlignCenter)
            self.controls(table)
    def pauseJob(self,i,commit=True):
        j=self.jobs[i]
        if j['state'] not in (0,1):return False
        j['state']=2
        if i in self.active:
            handle=self.active[i]
            handle[1]=True
            background(stop,handle[0])
        self.save(i,commit=commit)
        return True
    def pauseAll(self):
        changed=0
        for i in list(self.jobs):
            if self.pauseJob(i,commit=False):changed+=1
        if changed:self.db.commit()
        if changed:self.note(t('تم إيقاف الكل','Paused all')+f' ({changed})')
        self.refresh()
    def resumeAll(self):
        changed=0
        for i,j in list(self.jobs.items()):
            if j['state'] in (2,4) and i not in self.active:
                j.update(state=0,at=time.time(),tries=0)
                self.save(i,commit=False)
                changed+=1
        if changed:self.db.commit()
        if changed:self.note(t('تم استكمال الكل','Resumed all')+f' ({changed})')
        self.refresh()
    def action(self,table,k):
        if not table.selectedItems():return self.note(t('اختر مهمة','Select a job'))
        i=table.ids[table.selectedItems()[0].row()]
        j=self.jobs[i]
        if k==0:
            self.pauseJob(i)
        elif k==1 and i not in self.active and j['state']!=3:j.update(state=0,tries=0,at=time.time())
        elif k in (2,3):
            p=Path(j['file'] or j['opts']['dir'])
            if k==3 and p.is_file():p=p.parent
            if k==2 and (not p.is_file() or p.suffix.lower() not in ('.mkv','.mp4','.webm','.mp3','.wav','.jpg','.jpeg','.png','.webp','.gif','.avif')):return self.note('—')
            if p.exists():QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))
        elif k==5:
            if j['state']==1:return self.note(t('أوقف المهمة الأول','Pause the job first'))
            del self.jobs[i]
            self.db.execute('delete from jobs where id=?',(i,))
            self.db.commit()
            self.refresh()
            return
        elif k==4:
            box=QMessageBox(self)
            box.setTextFormat(Qt.PlainText)
            box.setText('\n'.join([j['url'],j['file'],j['detail'],j.get('error','')]))
            box.exec()
        self.save(i)
        self.refresh()
    def restore(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()
    def quitApp(self):
        self.timer.stop()
        threads=[]
        for p in list(self.active.values()):
            p[1]=True
            thread=threading.Thread(target=stop,args=(p[0],),daemon=True)
            thread.start()
            threads.append(thread)
        for thread in threads:thread.join(timeout=3)
        self.tray.hide()
        prefs.sync()
        app.quit()
    def closeEvent(self,e):
        if self.hideTray.isChecked() and self.tray.isSystemTrayAvailable():e.ignore();self.hide()
        else:self.quitApp()
win=Window()
win.show()
if '--smoke' in sys.argv and os.getenv('ULTRA_DATA'):
    win.dest.setText(str(DATA/'output'))
    def smoke():
        win.urls.setPlainText('bad')
        win.add()
        assert not win.jobs
        win.urls.setPlainText(sys.argv[-1])
        win.add(True)
        def verify():
            j=next(iter(win.jobs.values()))
            if j['state'] in (3,4):
                (DATA/'result.json').write_text(json.dumps(j))
                win.quitApp()
            else:QTimer.singleShot(500,verify)
        verify()
    QTimer.singleShot(300,smoke)
sys.exit(app.exec())
