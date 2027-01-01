"""Organizer masaüstü — açılış (2.2.0'dan beri ortak çekirdek fccore ile).

fccore.init: depo (veri klasörü/fccore/fccore.json, atomik), görünüm (Falcon + klasik + diğer şemalar, koyu/açık/otomatik,
yazı boyutu), iletişim kuyruğu, çökme raporu, güncelleme (GitHub Releases latest.json + FCD1 yama; win-app = fcpack zip,
win-setup = NSIS kurulum), "neler yeni", duyurular ve ilk açılış rehberi (Firebase adımıyla).
"""
import json
import os
import sys

from PySide6.QtCore import QLibraryInfo, QLocale, Qt, QTimer, QTranslator
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from . import __version__, i18n, theme
from .cloud import SyncManager
from .db import Database
from .paths import adopt_old_data, asset, data_dir

LOCALES = {
    "tr": QLocale(QLocale.Turkish, QLocale.Turkey),
    "en": QLocale(QLocale.English, QLocale.UnitedStates),
    # Arapçada da rakamlar 0-9 olarak gösterilsin (fiyat, adet ve tarih alanlarında karışmasın)
    "ar": QLocale(QLocale.English, QLocale.UnitedStates),
}

# "Bu sürümde neler yeni" (güncellemeden sonraki ilk açılış; latest.json notları yoksa bunlar gösterilir)
NEWS = {
    "2.3.19": {'tr': 'Android çevirisi izin verilen modeller arasında geçiş yapar.', 'en': 'Android translation retries permitted online and paired local models.', 'ar': 'تنتقل الترجمة بين النماذج المسموح بها على أندرويد.'},
    "2.3.18": {'tr': 'Çeviri menüsünden cihazda saklanan işe ve düzenlemelere devam edilebilir.', 'en': 'Resume a saved job and its edits from the translation menu on this device.', 'ar': 'استأنف العمل وتعديلاته المحفوظة على الجهاز من قائمة الترجمة.'},
    "2.3.17": {'tr': 'Çeviri bölümlerinde kullanılan kaynak ve tamamlanan bölüm sayısı gösterilir.', 'en': 'Translation progress shows the source and completed section counts.', 'ar': 'يعرض تقدم الترجمة المصدر وعدد المقاطع المكتملة.'},
    "2.3.15": {'tr': 'Mevcut yapay zekâ işlevlerinde metin ve görsel için uygun varsayılan model seçilir. Açık cihaz tercihleri korunur.', 'en': 'Existing AI features select the default model for text or images and retain explicit device preferences.', 'ar': 'تختار ميزات الذكاء الاصطناعي الحالية النموذج الافتراضي للنصوص أو الصور وتحفظ تفضيلات الجهاز الصريحة.'},
    "2.3.14": {'tr': 'Windows ayarlarında asistan, çeviri ve fotoğraftan doldurma için ayrı modeller seçilebilir. Fotoğraf listesi görüntü destekli hizmetleri gösterir.', 'en': 'Select independent Windows models for the assistant, translation and inventory photo fill. Photo choices support image input.', 'ar': 'اختر نماذج منفصلة في ويندوز للمساعد والترجمة وملء بيانات الأغراض من الصور.'},
    "2.3.13": {'tr': 'Cihaz içi kutu etiketi okuma kitaplıkları APK’ya dahil edildi. Çevrimdışı fotoğraftan doldurma kayıtlı kutunun yerini bulur.', 'en': 'The APK includes the on-device box label reader. Offline photo fill identifies a saved location from its QR label.', 'ar': 'تتضمن الحزمة قارئ ملصقات الصناديق على الجهاز. يمكن للملء من الصورة تحديد الموقع المحفوظ من رمز QR دون اتصال.'},
    "2.3.12": {'tr': 'Windows ayarlarında mevcut yapay zekâ işlevleri için VS Code modeli ve hesap seçimi eklendi. Anahtarları Windows korur.', 'en': 'Choose a VS Code model and account for existing Windows AI features in Settings. Windows protects saved credentials.', 'ar': 'اختر نموذج VS Code والحساب لميزات الذكاء الاصطناعي الحالية في إعدادات ويندوز. يحمي ويندوز المفاتيح المحفوظة.'},
    "2.3.11": {'tr': 'Telefonda asistan, çeviri ve fotoğraf önerileri için VS Code modeli seçimi ve cihaz içi seçenekler.', 'en': 'Choose a VS Code model for phone assistant, translation and photo suggestions, with on-device assistant and dictionary fallback.', 'ar': 'اختر نموذج VS Code للمساعد والترجمة واقتراحات الصور، مع المساعد والقاموس على الجهاز عند عدم الاتصال.'},
    "2.3.10": {'tr': 'Windows ve Android arasında Wi-Fi eşitlemesi için karşı bilgisayarın TLS sertifikasını Ayarlar bölümünden eşleyin. Firebase eşitlemesini cihaz bazında açabilirsiniz.', 'en': 'Pair the computer’s TLS certificate in Settings for Wi-Fi sync between Windows and Android. Enable Firebase sync separately on each device.', 'ar': 'أدخل شهادة TLS للحاسوب في الإعدادات للمزامنة عبر واي فاي بين ويندوز وأندرويد. يمكنك تفعيل مزامنة Firebase لكل جهاز على حدة.'},
    "2.3.9": {
        "tr": "Ad, not, kategori ve yerden arayın, sonuçtan kutuyu açın. Android'de hızlı eşya ekleyin. Eşitleme ve doğrulanmış yedek durumunu görün, çakışan kayıtları karşılaştırın.",
        "en": "Search by name, notes, category or location and open a box from the results. Add items quickly on Android. See sync and verified backup status and compare conflicting records.",
        "ar": "ابحث بالاسم أو الملاحظات أو الفئة أو الموقع وافتح الصندوق من النتائج. أضف الأغراض بسرعة على أندرويد. اطّلع على حالة المزامنة والنسخ الاحتياطي وقارن السجلات المتعارضة.",
    },
    '2.3.8': {'tr': 'Benzer kayıtları karşılaştırıp birleştirin. Kişisel sunucu rehberi ve eşlenmiş cihazlar arasında canlı eşitleme eklendi.', 'en': 'Compare and merge similar records. Includes a personal server guide and live sync for paired devices.', 'ar': 'قارن السجلات المتشابهة وادمجها. يتضمن دليل الخادم الشخصي والمزامنة بين الأجهزة المقترنة.'},
    '2.3.6': {'tr': 'Windows uygulamasında Ctrl+F ile ekrandaki kelimeleri arayabilirsiniz.', 'en': 'Use Ctrl+F to find words on the current screen in the Windows app.', 'ar': 'يمكنك البحث عن الكلمات في الشاشة الحالية لتطبيق ويندوز باستخدام Ctrl+F.'},
    "2.3.5": {
        "tr": "- Windows güncellemelerinde uyumlu bir yama varsa yalnızca değişen kısımlar indirilir.",
        "en": "- Windows updates download only the changed parts when a compatible patch is available.",
        "ar": "- تُنزّل تحديثات ويندوز الأجزاء المتغيّرة فقط عند توفر رقعة متوافقة.",
    },
    "2.3.4": {
        "tr": "- Windows ve Android'de Güncelle düğmesine bir kez basmak yeterli: yeni sürüm denetlenir ve varsa indirme hemen başlar.",
        "en": "- One press of Update on Windows or Android checks for a new version and starts downloading it when available.",
        "ar": "- تكفي ضغطة واحدة على زر «تحديث» في ويندوز وأندرويد للتحقق من وجود إصدار جديد وبدء تنزيله عند توفره.",
    },
    "2.3.3": {
        "tr": "- Eşya düzenleme penceresi tek ekrana sığar: alanlar iki sütunda, pencere ekran boyuna göre açılır, Kaydet / Vazgeç düğmeleri her zaman altta görünür (Ctrl+S ile de kaydedilir).\n- Masaüstünde program açılınca doğrudan Eşyalarım açılır (Ayarlar → Açılışta gösterilecek sayfa bölümünden değiştirilebilir). Kayıtlar korunur.",
        "en": "- The item edit window now fits on one screen: fields in two columns, the window sizes itself to the screen, and the Save / Cancel buttons are always visible at the bottom (Ctrl+S also saves).\n- On the desktop the app now opens straight to My items (can be changed in Settings → Page to show at start-up). Records are kept.",
        "ar": "- نافذة تعديل الغرض تتّسع الآن في شاشة واحدة: الحقول في عمودين، وتُفتح النافذة بحجم الشاشة، وزرّا «حفظ» و«إلغاء» ظاهران دائماً في الأسفل (ويمكن الحفظ أيضاً بـ Ctrl+S).\n- على الحاسوب يُفتح التطبيق الآن مباشرة على «أغراضي» (يمكن تغيير ذلك من الإعدادات ← الصفحة المعروضة عند بدء التشغيل). تبقى السجلات محفوظة.",
    },
    "2.3.2": {
        "tr": "- Telefonda program açılınca Ana sayfa atlanır, doğrudan Eşyalarım açılır (Ayarlar → Açılışta gösterilecek sayfa bölümünden değiştirilebilir). Kayıtlar korunur.",
        "en": "- On the phone the app now opens straight to My items, skipping the Home page (can be changed in Settings → Page to show at start-up). Records are kept.",
        "ar": "- على الهاتف يُفتح التطبيق الآن مباشرة على «أغراضي» دون الصفحة الرئيسية (يمكن تغيير ذلك من الإعدادات ← الصفحة المعروضة عند بدء التشغيل). تبقى السجلات محفوظة.",
    },
    "2.3.1": {
        "tr": "- Telefonda «Güncelleme denetlenemedi / Failed to fetch» hatası düzeltildi: güncelleme denetimi artık telefonun kendisi tarafından yapılır. Bu sürümü telefona bir kez elle kurun (GitHub sürümler sayfasındaki APK); sonraki güncellemeler yine tek tuşla gelir. Kayıtlar korunur.",
        "en": "- Fixed «Could not check for updates / Failed to fetch» on phones: the update check is now done by the phone itself. Install this version on the phone once by hand (the APK on the GitHub releases page); later updates come with one tap again. Records are kept.",
        "ar": "- تم إصلاح خطأ «تعذّر التحقق من التحديثات / Failed to fetch» على الهاتف: أصبح الهاتف نفسه يتحقق من التحديثات. ثبّت هذا الإصدار على الهاتف مرة واحدة يدوياً (ملف APK في صفحة الإصدارات على GitHub)؛ بعد ذلك تصل التحديثات بنقرة واحدة. تبقى السجلات محفوظة.",
    },
    "2.3.0": {
        "tr": "- Ana sayfa paneli: toplam eşya ve değer ($), azalanlar, ödünçtekiler, garantisi / son kullanması yaklaşanlar, son eklenen ve değişenler\n"
              "- Garanti bitişi ve son kullanma tarihi: yaklaşınca açılışta hatırlatılır\n"
              "- Gelişmiş filtre (fiyat aralığı, tarih, dükkan, durum) ve kayıtlı filtreler\n"
              "- Dışa aktar: Excel (.xlsx), CSV ve fotoğraflı sigorta envanteri (PDF / yazdır)\n"
              "- Otomatik yedek (günlük / haftalık, istediğiniz klasöre — Google Drive klasörü dahil), şifreli yedek ve tek tuşla geri yükleme\n"
              "- Değişiklik geçmişi: her eşyada kim, hangi cihazdan, neyi değiştirdi\n"
              "- Çeviri: eşya adı ve notlar Türkçe · İngilizce · Arapça (internet yoksa çevrim dışı sözlük)\n"
              "- Asistan: „Kışlık montlar nerede?“ gibi sorular; kendi yapay zeka anahtarınızla çevrim içi, yoksa çevrim dışı. Fotoğraftan ad / kategori önerisi",
        "en": "- Dashboard: total items and value ($), running low, on loan, warranties / expiry dates coming up, recently added and changed\n"
              "- Warranty end and expiry date: reminded at start-up when they are near\n"
              "- Advanced filter (price range, date, shop, status) and saved filters\n"
              "- Export: Excel (.xlsx), CSV and an insurance inventory with photos (PDF / print)\n"
              "- Automatic backup (daily / weekly, to any folder — including your Google Drive folder), encrypted backups and one-click restore\n"
              "- Change history: who changed what on each item, from which device\n"
              "- Translation: item names and notes in Turkish · English · Arabic (offline dictionary when there is no internet)\n"
              "- Assistant: questions like “Where are the winter coats?”; online with your own AI key, offline otherwise. Name / category suggestion from a photo",
        "ar": "- لوحة رئيسية: إجمالي الأغراض والقيمة ($)، النواقص، المُعار، الضمانات وتواريخ انتهاء الصلاحية القريبة، آخر ما أُضيف وما تغيّر\n"
              "- تاريخ انتهاء الضمان وتاريخ انتهاء الصلاحية: يُذكَّر بهما عند بدء التشغيل حين يقتربان\n"
              "- تصفية متقدمة (نطاق السعر، التاريخ، المحل، الحالة) وتصفيات محفوظة\n"
              "- تصدير: Excel ‏(.xlsx) وCSV وجرد للتأمين مع الصور (PDF / طباعة)\n"
              "- نسخ احتياطي تلقائي (يومي / أسبوعي، إلى أي مجلد — بما فيه مجلد Google Drive)، نسخ احتياطية مشفّرة واستعادة بنقرة واحدة\n"
              "- سجل التغييرات: من غيّر ماذا في كل غرض ومن أي جهاز\n"
              "- الترجمة: أسماء الأغراض والملاحظات بالتركية · الإنجليزية · العربية (قاموس دون اتصال عند انقطاع الإنترنت)\n"
              "- المساعد: أسئلة مثل «أين المعاطف الشتوية؟»؛ عبر الإنترنت بمفتاح الذكاء الاصطناعي الخاص بك، ودون اتصال بخلاف ذلك. اقتراح الاسم / التصنيف من الصورة",
    },
    "2.2.3": {
        "tr": "- Eski sürümlerden bu sürüme geçiş bir kez tam kurulumla yapılır (eski güncelleyicideki siyah pencere sorunu yaşanmaz). Sonraki güncellemeler yine arka planda, kendiliğinden. Kayıtlar korunur.",
        "en": "- Moving from older versions to this one is done once with a full install (avoids the black-window problem of the old updater). Later updates again run by themselves in the background. Records are kept.",
        "ar": "- يتم الانتقال من الإصدارات القديمة إلى هذا الإصدار مرة واحدة بتثبيت كامل (تجنباً لمشكلة النوافذ السوداء في المحدِّث القديم). التحديثات اللاحقة تتم تلقائياً في الخلفية. تبقى السجلات محفوظة.",
    },
    "2.2.2": {
        "tr": "- Güncellemeler artık tamamen kendiliğinden: yeni sürüm arka planda sessizce indirilir, program kapanınca pencere açmadan kurulur; bir sonraki açılışta yeni sürüm gelir. Hemen kurmak için Güncelle → «Şimdi kur ve yeniden aç». Kurulum gereken güncellemeler de sessiz yapılır. Kayıtlara dokunulmaz.",
        "en": "- Updates are now fully automatic: the new version downloads quietly in the background and installs without any window when the program closes; the next start opens the new version. To install right away: Update → «Install now and reopen». Updates that need the installer also run silently. Records are not touched.",
        "ar": "- أصبحت التحديثات تلقائية بالكامل: يُنزَّل الإصدار الجديد بهدوء في الخلفية ويُثبَّت دون أي نافذة عند إغلاق البرنامج، ويُفتح الإصدار الجديد في المرة التالية. للتثبيت فوراً: تحديث ← «ثبّت الآن وأعد الفتح». التحديثات التي تحتاج إلى برنامج التثبيت تتم بصمت أيضاً. لا تُمَسّ السجلات.",
    },
    "2.2.1": {
        "tr": "- Telefon: dar ekranda (Arapça dahil) üst çubuktaki hiçbir düğme ekran dışında kalmaz\n"
              "- Masaüstü: eşya tablosunda Kategori sütunu varsayılan düzende görünür\n"
              "- Sürüm rozeti tam sürümü gösterir (v2.2.1)\n"
              "- Gizlilik: yönetici e-postası programda düz metin olarak tutulmaz",
        "en": "- Phone: no top bar button goes off-screen on narrow screens (including Arabic)\n"
              "- Desktop: the Category column is visible in the default items table layout\n"
              "- The version badge shows the full version (v2.2.1)\n"
              "- Privacy: the admin e-mail is no longer stored as plain text in the program",
        "ar": "- الهاتف: لا يخرج أي زر في الشريط العلوي عن الشاشة في الشاشات الضيقة (بما فيها العربية)\n"
              "- الحاسوب: يظهر عمود التصنيف في التخطيط الافتراضي لجدول الأغراض\n"
              "- تعرض شارة الإصدار رقم الإصدار كاملاً (v2.2.1)\n"
              "- الخصوصية: لم يعد البريد الإلكتروني للمشرف محفوظاً كنص صريح في البرنامج",
    },
    "2.2.0": {
        "tr": "- Yeni görünüm: Falcon şeması, renk şeması seçici (eski görünüm \"Klasik\" olarak duruyor), koyu/açık/otomatik ve yazı boyutu\n"
              "- Program artık kurulumla gelir; güncellemeler tek tıkla iner ve yalnızca değişen kısımlar indirilir (yüzde, MB, kalan, hız)\n"
              "- Eşitlemede hiçbir kayıt silinmez: başka cihazda silinen kayıt Arşiv'e alınır, çakışmada eski hal yedeklenir\n"
              "- İlk açılış rehberi, otomatik hata raporu, Kullanım Limitleri ve Admin ile iletişim yenilendi",
        "en": "- New look: Falcon scheme, colour scheme picker (the previous look is kept as \"Classic\"), dark/light/auto and font size\n"
              "- The program now comes with an installer; updates download with one click and only the changed parts are downloaded\n"
              "- Sync never deletes records: records deleted on another device are archived, older versions are backed up on conflicts\n"
              "- New setup guide, automatic error reports, Usage limits and Contact the admin",
        "ar": "- مظهر جديد: نظام Falcon، ومنتقي أنظمة الألوان (المظهر السابق باسم «الكلاسيكي»)، والوضع الداكن/الفاتح/التلقائي وحجم الخط\n"
              "- يأتي البرنامج الآن بمثبّت؛ تُنزَّل التحديثات بنقرة واحدة وتُنزَّل الأجزاء المتغيرة فقط\n"
              "- لا تحذف المزامنة أي سجل: السجلات المحذوفة على جهاز آخر تُؤرشف، وتُحفظ النسخة القديمة عند التعارض\n"
              "- دليل الإعداد الأول، وتقارير الأخطاء التلقائية، وحدود الاستخدام، والتواصل مع المشرف",
    },
}


class Controller:
    """Uygulama durumu: veritabanı, bulut, yerel ağ, çekirdek (güncelleme/duyurular) ve ana pencere."""

    def __init__(self, app, db, core):
        self.app, self.db, self.core = app, db, core
        self.translator = None
        self.win = None
        self._pending_fb = None
        self.sync = SyncManager(db)
        from .lan import LanServer
        self.lan = LanServer(db)
        # yerel ağ eşitlemesi: telefon bu bilgisayara bağlanıp kayıt gönderince listeler yenilensin
        self.lan.data_changed.connect(lambda: self.win and self.win._remote_data())
        self.sync.state_changed.connect(self._usage_project)
        self._usage_project()

    def _usage_project(self, *_):
        from fccore import usage
        try:
            usage.set_project((self.sync.config() or {}).get("projectId", "") if self.sync.is_connected() else "")
        except Exception:
            pass

    # ---- dil
    def apply_language(self, lang):
        i18n.set_language(lang)
        QLocale.setDefault(LOCALES[i18n.LANG])
        if self.translator:
            self.app.removeTranslator(self.translator)
        self.translator = QTranslator(self.app)
        if self.translator.load(f"qtbase_{i18n.LANG}", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
            self.app.installTranslator(self.translator)
        self.app.setApplicationDisplayName(i18n.t("Organizer"))

    def change_language(self, lang):
        old = i18n.LANG
        if lang == old:
            return
        self.db.set_setting("language", lang)
        self.db.translate_defaults(old, lang)
        self.apply_language(lang)
        if self.win is not None:
            self.win.rebuild_pages()

    def labels_changed(self):
        from . import labels
        labels.load(self.db)
        if self.win is not None:
            self.win.rebuild_pages()

    # ---- görünüm
    def apply_style(self, *_):
        from fccore import style
        theme.sync_dark()
        self.app.setStyleSheet(style.qss() + theme.compat_qss())
        if self.win is not None:
            for p in self.win.pages:
                try:
                    p.refresh()
                except Exception:
                    pass

    # ---- ilk açılış rehberi (Firebase adımı: kendi Firebase'iniz → ardından hesaba giriş)
    def onboarding_opts(self):
        return {"ai": False, "firebase": not self.sync.is_connected(), "on_firebase": self._on_firebase,
                "on_close": self._onboarding_closed}

    def _on_firebase(self, cfg, code):
        self._pending_fb = cfg

    def _onboarding_closed(self):
        cfg, self._pending_fb = self._pending_fb, None
        if not cfg or self.sync.is_connected():
            return
        self.db.set_setting("fb_config", json.dumps(cfg, indent=2))
        if self.win is not None:
            self.win.show_page(2)
            QTimer.singleShot(300, self.win.settings_page.open_account)

    # ---- 2.3.0: hatırlatmalar ve otomatik yedek
    def reminders(self):
        """Garantisi / son kullanması yaklaşanlar: günde bir kez açılışta kısa bildirim."""
        from datetime import date
        from . import filtre
        from fccore.widgets import toast
        today = date.today().isoformat()
        if self.db.get_setting("reminder_day") == today:
            return
        try:
            days = max(1, int(self.db.get_setting("warn_days", "30") or 30))
        except ValueError:
            days = 30
        rem = filtre.reminders(self.db.list_items(), days=days)
        self.db.set_setting("reminder_day", today)
        if not rem:
            return
        names = ", ".join(d["name"] for d, _k, _n in rem[:3]) + (" …" if len(rem) > 3 else "")
        toast(i18n.t("⏳ {n} eşyanın garantisi / son kullanma tarihi yaklaştı ya da geçti: {x}", n=len(rem), x=names),
              "warn", 9000)

    def auto_backup(self):
        from datetime import datetime
        from . import yedek
        from .ek_arayuz import run_async
        if getattr(self, "_ab_busy", False) or not yedek.due(self.db):
            return
        self._ab_busy = True
        st = yedek.settings(self.db)

        def done(path):
            self._ab_busy = False
            stamp = datetime.now().isoformat(timespec="seconds")
            self.db.set_setting("auto_backup_last", stamp)
            self.db.set_setting("verified_backup_last", stamp)
            if self.win:
                self.win.settings_page.refresh_data_status()

        def failed(e):
            self._ab_busy = False
            try:
                from fccore.widgets import toast
                toast(i18n.t("Otomatik yedek alınamadı: {m}", m=e), "warn", 8000)
            except Exception:
                pass
        run_async(yedek.run, done, failed, self.db, None, st)

    # ---- pencere
    def build_window(self):
        from .main_window import MainWindow
        self.win = MainWindow(self)
        self.win.start()
        from . import ajan
        ajan.pencere(self.app, self.win, True)


def _seed_core_storage(db):
    """2.1'den gelen kullanıcı: dil ve koyu/açık seçimi çekirdeğe taşınır; rehber yerine "neler yeni" gösterilir."""
    from fccore import storage
    if storage.get("lang") is None:
        storage.set("lang", db.get_setting("language", "tr") or "tr")
    old_user = bool(db.get_setting("sync_last") or db.get_setting("fb_refresh") or db.count_items())
    if storage.get("theme") is None:
        old = db.get_setting("theme", "")
        if old in ("light", "dark", "auto"):
            storage.set("theme", old)
        elif old_user:
            storage.set("theme", "light")        # 2.1'in varsayılanı açıktı
    if old_user:
        if storage.get("onboarding.done") is None:
            storage.set("onboarding.done", True)
        if storage.get("whatsnew.seen") is None:
            storage.set("whatsnew.seen", "2.1.0")
    if storage.get("firebase.config") is None and db.get_setting("fb_config"):
        try:
            storage.set("firebase.config", json.loads(db.get_setting("fb_config")))
        except Exception:
            pass


def run():
    if sys.platform == "win32":
        try:  # görev çubuğunda kendi logosunu göstermesi için
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Organizer.App")
        except Exception:
            pass
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("Organizer")
    app.setWindowIcon(QIcon(asset("logo.png")))
    app.setStyle("Fusion")

    folder = data_dir()
    adopt_old_data(folder)
    db = Database(folder)
    try:
        db.purge_old_trash()   # çöp kutusunda 30 günü dolanlar arşive alınıp listeden kalkar
    except Exception:
        pass

    import fccore
    from fccore import i18n as fci, storage, style, whatsnew
    core_dir = str(folder / "fccore")
    os.makedirs(core_dir, exist_ok=True)
    storage.use(core_dir, app="organizer")
    _seed_core_storage(db)
    theme.register_klasik()
    whatsnew.cfg["notes"] = lambda v: NEWS.get(str(v))
    core = fccore.init(app, app_id="organizer", repo="organizer", version=__version__, data_dir=core_dir,
                       announcements=True, onboarding=None, agent=False)   # kendi Asistan Agent bağlantısı: organizer/ajan.py

    from . import ajan
    ajan.kur(app)
    ctl = Controller(app, db, core)
    from . import common
    common.PRICES_HIDDEN = db.get_setting("prices_hidden", "0") == "1"
    from . import labels
    labels.load(db)
    ctl.apply_language(fci.lang())
    fci.on_change(ctl.change_language)
    style.on_change(ctl.apply_style)
    ctl.apply_style()
    ctl.build_window()
    os.environ["ORGANIZER_BASLADI"] = "1"
    core.after_show()
    if not core.whatsnew_shown:
        from fccore import onboarding
        QTimer.singleShot(700, lambda: onboarding.maybe_start(**ctl.onboarding_opts()))
    QTimer.singleShot(1500, ctl.sync.sync_now)  # açılışta buluttan son hali al
    QTimer.singleShot(2500, ctl.lan.start)      # yerel ağ eşitlemesi (internetsiz) için bekle
    QTimer.singleShot(4000, ctl.reminders)      # 2.3.0: garanti / son kullanma hatırlatması (günde bir)
    QTimer.singleShot(90_000, ctl.auto_backup)  # 2.3.0: otomatik yedek (zamanı geldiyse, arka planda)
    ab_timer = QTimer(app, interval=30 * 60 * 1000)
    ab_timer.timeout.connect(ctl.auto_backup)
    ab_timer.start()
    # 2.1'den kalan, gönderilemeyen eski iletişim mesajları (varsa) bir kez daha denenir
    from .extras import outbox_flush
    QTimer.singleShot(20000, lambda: outbox_flush(db))
    return app.exec()

