# Ultra Downloader 1.2.0 | Windows x64

تظهر خيارات الترجمة والصور المصغرة والقوائم والقص والجدولة تحت «خيارات إضافية». استخدم «إضافة إلى القائمة» لتطبيق الصيغة والجودة المحددتين. يتيح زر «مجلد الحفظ» تغيير الوجهة مباشرة. خط IBM Plex Sans Arabic مضمّن محليًا بموجب ترخيص OFL المرفق في fonts.

![واجهة البرنامج](preview.png)

## الاستخدام

- شغّل الملف التنفيذي داخل مجلد dist أو فك Portable.zip كاملًا. لا تنقل ملف EXE وحده. يثبت Setup.exe نسخة لحسابك في ‎%LOCALAPPDATA%\Programs\Ultra Downloader‎ ويضيف اختصارًا. للإزالة أغلق البرنامج ثم احذف مجلد التثبيت والاختصار. السجل والإعدادات تبقى في ‎%LOCALAPPDATA%\UltraDownloader‎.
- ألصق رابط HTTP أو HTTPS عامًا في كل سطر. «تحليل أول رابط» يعرض الصيغ والأحجام التي يبلغ عنها المصدر. علامة ~ للتقدير والشرطة للمجهول. «أعلى جودة» يطلب أفضل فيديو وصوت ويختار MKV بصرف النظر عن حقلي الصيغة والدقة. للدقة المحددة أو الصوت أو الصور استخدم «إضافة إلى قائمة التحميل». الدقة حد أعلى. يتوقف توفر 8K وHDR ومعدل الإطارات على المصدر. قد ترفض الحاوية بعض الترميزات. اختر MKV عند تعذر MP4 أو WebM.
- حدد «قائمة / قناة» قبل التحليل لعرض الفهرس. اترك الأرقام فارغة للكل أو استخدم 1,3-6. يفتح زر الملف آخر عنصر، وزر المجلد يفتح مكانه. الترجمة تطلب المسارات العربية والإنجليزية المنشورة. استخدم 00:00:10-00:01:30 للمقطع. قد يتأثر القص بمواقع الإطارات المفتاحية.
- Photos يستخدم gallery-dl ويحفظ الصور داخل Photos في مجلد مرقم. لا تنطبق عليه خيارات الفيديو أو تحليل الصيغ أو سرعة yt-dlp. التقدم في هذا النمط يظهر عند الانتهاء. الملفات غير المدعومة أو المحمية قد تفشل. استخدم فقط محتوى لديك إذن بتنزيله.
- منع التكرار يقارن الرابط وخيارات المهمة. اختر المهمة الفاشلة ثم «استكمال / إعادة». قد يبدأ المصدر من البداية عند غياب دعم الاستئناف. يتطلب تنفيذ الجدول تشغيل التطبيق. عند فتحه من جديد يعود إلى المهام المعلقة. لا توجد خدمة تعمل عند إيقاف الجهاز.
- أغلق إلى الخلفية من الإعدادات لإبقاء التطبيق في منطقة الإعلام. للخروج استخدم قائمة الأيقونة. تغيير اللغة يحتاج إلى خروج كامل وإعادة فتح. يطبق حد السرعة على كل مهمة جديدة بصورة منفصلة.
- اسحب رابط Browser.html إلى المفضلة من داخل الصفحة بعد فتحها، وفعّل التقاط الروابط. ينسخ الاختصار الرابط إلى الحافظة ويضيفه إلى حقل الإدخال فقط.

## الحسابات والخصوصية

- كل التكاملات معطلة افتراضيًا. يتطلب Drive ملف OAuth من نوع Desktop بعد تفعيل Drive API في مشروعك. اختر الملف وسجّل الدخول بالمتصفح ثم فعّل الرفع. يرفع الملفات النهائية الجديدة إلى جذر Drive. أبق البرنامج مفتوحًا حتى انتهاء الرفع. لا توجد قائمة استئناف مستقلة للرفع.
- أدخل رمز بوت خاص بك ومعرّف حسابك الرقمي ثم احفظ وفعّل Telegram. أرسل رابطًا عامًا في رسالة نصية خاصة من ذلك الحساب. يحتاج البوت إلى عدم وجود webhook أو مستهلك آخر للتحديثات. قد تصل رسائل سابقة لم تُستهلك بعد. عطّل التكامل عند عدم الاستخدام.
- ملفات bot وdrive مشفرة بواسطة Windows DPAPI. السجل المحلي يحتوي على روابط ومسارات غير مشفرة. تجنب روابط الجلسات الحساسة. لإلغاء الربط عطّل التكاملات وأغلق التطبيق وأزل ملف الاعتماد المعني واسحب التفويض من مزود الحساب. لا تضع المفاتيح في الكود.
- تحديث yt-dlp يدوي من إعدادات البرنامج (أوقف التحميلات الشغالة الأول). لو موقع طلب تسجيل دخول (TikTok/Facebook/Instagram مثلًا)، اختر «كوكيز المتصفح» من الإعدادات وحدد المتصفح اللي انت مسجل دخول فيه؛ البرنامج بيقرأ جلسته بس ومش بيخزن كوكيز. لو فشلت قراءة الكوكيز اقفل المتصفح خالص أو جرّب متصفح تاني. زر «تفاصيل» في القائمة بيعرض خطأ yt-dlp الحقيقي عند أي فشل. فحص إصدار التطبيق يقبل رابط HTTPS لملف JSON مثل {"version":"1.0.1"} ويعرض الإصدارين. لا يوجد خادم إصدارات مفعّل افتراضيًا.

## البناء

Python 3.12 x64, PowerShell, .NET Framework 4.x. From this folder run

    py -3.12 -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    .\build.ps1

Keep bin next to main.py. The build uses yt-dlp.exe, ffmpeg.exe, ffprobe.exe and deno.exe there, and build.ps1 now verifies all four exist and that yt-dlp.exe is the official standalone build with an available Chrome impersonation target (curl_cffi) before building. To update Python dependencies use Update-Dependencies.ps1 and rebuild with the application closed. Check binary releases and hashes at https://github.com/yt-dlp/yt-dlp/releases , https://ffmpeg.org/download.html and https://github.com/denoland/deno/releases before replacing binaries. See https://github.com/mikf/gallery-dl for image support. This local build is unsigned. Review third-party licenses and source distribution obligations before redistribution.

Tests use public samples and a temporary loopback HTTP server. Run verify.py from the project directory after test_engine.py. check_exe.ps1 also creates the requested desktop shortcut if absent.
