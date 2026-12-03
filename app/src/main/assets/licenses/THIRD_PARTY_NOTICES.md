# Üçüncü Taraf Bildirimleri

Bu dosya, XGBoost Lab Pro kaynak deposundaki yapılandırma ve paketlenmiş dosyalar incelenerek hazırlanmıştır. Üçüncü taraf bileşenler kendi lisansları altında kalır; kök dizindeki `LICENSE` yalnızca bu projeye ait özgün kodu kapsar.

> **Dağıtım notu:** Bu envanter kaynak depoda görülebilen bileşenleri ve Optuna 4.1.0'ın zorunlu bağımlılık ailesini kapsar. `app/build.gradle` yalnızca NumPy ve Optuna'yı sabit sürüme bağlar; Optuna'nın geçişli bağımlılıkları sürüm olarak sabitlenmemiştir. Dolayısıyla bunların kesin sürümleri Gradle/PyPI çözümlemesine göre değişebilir. Yayınlanacak APK'nın nihai ve kesin envanteri için `scripts/audit_apk_licenses.py` çalıştırılmalı; APK içindeki gerçek `.dist-info/METADATA` ve lisans dosyaları incelenmelidir.

## 1. Uygulama ve paketlenmiş çalışma zamanı

| Bileşen | Sürüm / kullanım | Lisans | Bildirim |
|---|---|---|---|
| XGBoost Lab Pro kaynak kodu | Uygulamaya ait özgün kod | MIT | [`LICENSE`](LICENSE) |
| XGBoost | 2.1.4; `app/src/main/jniLibs/arm64-v8a/libxgboost.so` | Apache-2.0 | [`XGBOOST_LICENSE`](XGBOOST_LICENSE) |
| NumPy | 1.26.2; Chaquopy pip paketi | BSD-3-Clause; dağıtımda bulunan vendored bileşenler kendi bildirimleriyle | [`NUMPY_LICENSE`](NUMPY_LICENSE) |
| Optuna | 4.1.0; Chaquopy pip paketi | MIT; ayrıca SciPy ve fdlibm kaynak bildirimleri | [`OPTUNA_LICENSE`](OPTUNA_LICENSE), [`OPTUNA_THIRD_PARTY_LICENSE`](OPTUNA_THIRD_PARTY_LICENSE) |
| Chaquopy | 17.2.0; Gradle eklentisi ve Android Python köprüsü/runtime | MIT | [`CHAQUOPY_LICENSE`](CHAQUOPY_LICENSE) |
| CPython | Chaquopy tarafından sağlanan Python 3.12 runtime/standart kütüphane | Python Software Foundation License Version 2 ve CPython'ın kendi incorporated-software bildirimleri | [`CPYTHON_PSF_LICENSE`](CPYTHON_PSF_LICENSE) |

### XGBoost ikili dosyası incelemesi

Depodaki ARM64 `libxgboost.so` dosyasının SHA-256 özeti:

```text
b79865ccbde5d24d33eba2d55586ef6acbbd748820260d6994ef1ca457b53cbd
```

ELF `DT_NEEDED` girdileri incelendiğinde yalnızca Android sistem kitaplıkları `libm.so`, `libdl.so` ve `libc.so` görünmektedir. Bu inceleme, statik olarak bağlanmış kodun tüm kökenini veya XGBoost kaynak sürümünü tek başına ispatlamaz. Dosyanın XGBoost 2.1.4 kaynağından üretildiği iddiası için derleme komutu, kaynak commit'i, NDK sürümü ve tekrar üretilebilir build kaydı ayrıca saklanmalıdır. XGBoost lisans metni Apache-2.0'dır ve `XGBOOST_LICENSE` içinde bulunur.

## 2. Optuna'nın zorunlu geçişli bağımlılıkları

Optuna 4.1.0'ın paket metadata'sında aşağıdaki zorunlu bağımlılık ailesi yer alır. Alt bağımlılıklar da ayrıca lisanslanır:

| Paket | Kullanım / ilişki | Lisans | Tam metin |
|---|---|---|---|
| Alembic | Optuna'nın şema/migration bağımlılığı | MIT | [`ALEMBIC_LICENSE`](ALEMBIC_LICENSE) |
| colorlog | Optuna log renklendirmesi | MIT | [`COLORLOG_LICENSE`](COLORLOG_LICENSE) |
| packaging | Sürüm/metadata karşılaştırma yardımcıları | Apache-2.0 **veya** BSD-2-Clause | [`PACKAGING_LICENSE_APACHE`](PACKAGING_LICENSE_APACHE), [`PACKAGING_LICENSE_BSD`](PACKAGING_LICENSE_BSD) |
| SQLAlchemy | Optuna storage altyapısı | MIT | [`SQLALCHEMY_LICENSE`](SQLALCHEMY_LICENSE) |
| tqdm | İlerleme çubuğu | MPL-2.0 ve MIT; dosyaya göre değişir | [`TQDM_LICENSE`](TQDM_LICENSE) |
| Mako | Alembic'in zorunlu bağımlılığı | MIT | [`MAKO_LICENSE`](MAKO_LICENSE) |
| MarkupSafe | Mako'nun zorunlu bağımlılığı | BSD-3-Clause | [`MARKUPSAFE_LICENSE`](MARKUPSAFE_LICENSE) |
| typing_extensions | Alembic/SQLAlchemy uyumluluk bağımlılığı | PSF-2.0 | [`TYPING_EXTENSIONS_LICENSE`](TYPING_EXTENSIONS_LICENSE) |
| greenlet | SQLAlchemy'nin `aarch64` platform koşulunda istediği bağımlılık | MIT; Stackless Python'dan türetilen bazı dosyalarda PSF şartları | [`GREENLET_LICENSE`](GREENLET_LICENSE), [`GREENLET_PSF_LICENSE`](GREENLET_PSF_LICENSE) |

Optuna 4.1.0 ayrıca kendi dağıtımında SciPy projesinden alınmış kod ve fdlibm kodu bulunduğunu açıkça bildirir. Bu bildirimler `OPTUNA_THIRD_PARTY_LICENSE` içinde korunmuştur. Bu, uygulamanın SciPy Python paketini ayrıca kurduğu anlamına gelmez.

## 3. NumPy içindeki üçüncü taraf kodlar

NumPy 1.26.2'nin upstream lisans bildirimi `NUMPY_LICENSE` dosyasında korunmuştur. Bu dosya NumPy'nin ana BSD-3-Clause lisansına ek olarak upstream kaynak dağıtımında listelenen bazı vendored bileşenleri de açıklar. Kaynak dağıtımındaki her bileşenin Android wheel'inde bulunduğu varsayılmamalıdır. Hangi native kütüphanelerin gerçekten paketlendiği, Chaquopy'nin seçtiği NumPy Android wheel'inin içeriği ve APK içindeki `.so` dosyaları üzerinden doğrulanmalıdır.

## 4. Chaquopy / CPython runtime sınırı

Chaquopy 12.0.1 ve sonrasında açık kaynaklıdır; Chaquopy'nin kendi lisansı MIT'tir. Ancak Chaquopy runtime'ı yalnızca Chaquopy Java köprüsünden ibaret değildir: CPython runtime, standart kütüphane ve hedefe göre ek native bileşenler içerir. Bunların lisansları CPython ve her bir alt bileşenin kendi bildirimlerine tabidir.

Bu ZIP'te Chaquopy'nin MIT lisansı ve CPython 3.12 için PSF-2.0 metni yer alır; **bu iki dosya CPython runtime içindeki tüm üçüncü taraf bildirimlerinin eksiksiz kopyası olarak sunulmamaktadır.** Chaquopy 17.2.0'ın tam Android runtime artifact'ından CPython `LICENSE`/`LICENSES` ve incorporated-software bildirimleri alınarak yayın paketine eklenmelidir. Runtime'a dahil edilen OpenSSL, SQLite, libffi, expat, zlib, bzip2 veya XZ gibi kütüphaneler yalnızca ilgili artifact'ta gerçekten mevcutlarsa ayrıca listelenmelidir. Kaynak proje dosyaları tek başına bu binary içeriği kesinleştirmez.

## 5. Derleme araçları (APK runtime'ına dahil değildir)

| Bileşen | Sürüm | Lisans | Kapsam |
|---|---:|---|---|
| Gradle Wrapper | 8.7 | Apache-2.0 | Wrapper JAR ve build altyapısı |
| Android Gradle Plugin | 8.5.2 | Apache-2.0 | Build-time plugin; APK runtime bileşeni değildir |
| Android SDK / Android platform API | compileSdk 34 | Android SDK lisans koşulları | Geliştirme/build ortamı; SDK'nın kendisi APK içine kopyalanmaz |

Gradle/Android build tooling için Apache-2.0 metni [`APACHE_2.0_LICENSE`](APACHE_2.0_LICENSE) dosyasındadır. Build-time bileşenlerin bu listede yer alması, bunların uygulama kullanıcısına dağıtılan APK içinde bulunduğu anlamına gelmez.

## 6. Yayın öncesi zorunlu kontrol listesi

1. Temiz bir ortamda release APK oluşturun ve tam olarak dağıtacağınız APK'yı inceleyin.
2. `python scripts/audit_apk_licenses.py app/build/outputs/apk/release/app-release.apk` komutunu çalıştırın.
3. APK içindeki her `*.dist-info/METADATA` dosyasından gerçek paket adı, sürümü ve lisans metadata'sını kaydedin.
4. Her paket için APK'da bulunan lisans dosyalarını koruyun; eksikse ilgili sürümün upstream dağıtımından ekleyin.
5. Chaquopy runtime artifact'ının CPython ve incorporated-software bildirimlerini ayrıca ekleyin.
6. XGBoost `.so` için kaynak commit'i, build komutu, NDK/Clang sürümü ve SHA-256 değerini release kayıtlarında saklayın.
7. APK'da yeni `.so`, `.jar`, `.aar` veya Python paketi görürseniz bu envantere ekleyin.

Bu dosya hukuki görüş veya lisans uyumluluğu garantisi değildir. Özellikle nihai APK'da gerçekten bulunan binary/runtime bileşenleri kontrol edilmeden "tüm lisanslar eksiksizdir" sonucu çıkarılmamalıdır.
