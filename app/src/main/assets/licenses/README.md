# XGBoost Lab Pro

Android üzerinde **tamamen çevrimdışı** çalışan, tablo verileriyle gerçek XGBoost modelleri eğiten ve Optuna ile hiperparametre araması yapan bir makine öğrenmesi laboratuvarı.

Uygulama; CSV içe aktarma, veri önizleme, regresyon/sınıflandırma eğitimi, öğrenme eğrisi, özellik önemi, deney kayıtları, model içe/dışa aktarma ve tek satır tahmini işlevlerini tek bir Android arayüzünde birleştirir. Temel işlevler için internet bağlantısı gerekmez ve uygulamanın `INTERNET` izni yoktur.

> Sürüm: `1.0.0`  
> Paket: `com.xgboostlab.pro`  
> Minimum Android: 7.0 (API 24)  
> Mimari: yalnız `arm64-v8a`

## Özellikler

- **CSV içe aktarma:** Android dosya seçici (SAF) ile çalışır; `,`, `;`, sekme ve `|` ayırıcılarını otomatik algılar.
- **Türkçe veri desteği:** UTF-8 BOM, noktalı virgüllü CSV'lerde ondalık virgül ve boş değerler desteklenir.
- **Otomatik tip çıkarımı:** Sayısal ve kategorik kolonlar algılanır; kategorik değerler one-hot kodlanır.
- **Gerçek XGBoost:** Python tarafında `ctypes` ile derlenmiş XGBoost C API kullanılır; eğitim cihaz üzerinde yapılır.
- **Regresyon ve sınıflandırma:** İkili ve çok sınıflı sınıflandırma desteklenir.
- **Eğitim kontrolü:** Train/validation/test ayrımı, erken durdurma, öğrenme eğrisi ve özellik önemi.
- **Optuna optimizasyonu:** TPE ile hiperparametre araması; deneme geçmişi ve en iyi parametreler kaydedilir.
- **Deney yönetimi:** SQLite üzerinde deney listesi, detay görüntüleme ve silme.
- **Model taşınabilirliği:** Modeller `.xgblab` JSON formatında saklanır; dışa/içe aktarılabilir.
- **Tahmin:** Kayıtlı modelle tek gözlem veya toplu satır tahmini; sınıflandırmada olasılık gösterimi.
- **Çevrimdışı ve yerel:** Veriler, modeller ve deney kayıtları cihazda kalır; ağ izni yoktur.

## Ekranlar

1. **Veri:** CSV seçimi, veri özeti, kolon tipleri ve hedef kolon seçimi.
2. **Eğitim:** Görev tipi, deney adı, test/validation oranları, ağaç sayısı, erken durdurma ve Optuna ayarları.
3. **Deneyler:** Kayıtlı modeller, metrikler, parametreler ve model dosyası bilgileri.
4. **Tahmin:** Model seçimi, otomatik oluşturulan giriş alanları ve tahmin sonucu.
5. **Sistem:** XGBoost/NumPy/Optuna sürümleri, depolama yolları ve kendi kendini test etme.

## Mimari

```text
WebView (HTML + CSS + JavaScript)
        │  Android.invoke(id, method, argsJson)
        ▼
MainActivity (Java)
        │  Chaquopy Python köprüsü
        ▼
xgb_lab.api.invoke(method, args_json)
        │
        ├── data.py       CSV okuma, tip çıkarımı, one-hot, split
        ├── trainer.py    XGBoost eğitimi, Optuna, model kaydı
        ├── xgb_native.py ctypes ile libxgboost.so C API
        ├── metrics.py    regresyon/sınıflandırma metrikleri
        └── store.py      SQLite deney deposu
```

- **Java/WebView:** Arayüz ve Android dosya seçici/kaydedici köprüsü.
- **Chaquopy 17.2.0:** Python 3.12 çalışma zamanı ve pip bağımlılıkları.
- **XGBoost 2.1.4:** ARM64 için derlenmiş `libxgboost.so`; OpenMP ve CUDA kapalı.
- **NumPy 1.26.2:** Veri hazırlama ve metrik hesapları.
- **Optuna 4.1.0:** Hiperparametre optimizasyonu.
- **SQLite:** Deney meta verileri ve model yolları.

## Derleme

### Gereksinimler

- JDK 17
- Android SDK 34 ve build-tools 34.0.0
- Python **3.12** (Chaquopy `buildPython` ile aynı sürüm)
- Gradle 8.7 (wrapper dahildir)
- İnternet erişimi (yalnız derleme sırasında Gradle/PyPI bağımlılıkları için)

### Adımlar

```bash
git clone <repo-url>
cd xgboost-lab-pro

export JAVA_HOME=/path/to/jdk17
export ANDROID_HOME=/path/to/Android/Sdk
export CHAQUOPY_PYTHON=/path/to/python3.12

# Android SDK yolunu yerel olarak tanımlayın
printf 'sdk.dir=%s\n' "$ANDROID_HOME" > local.properties

./gradlew assembleDebug
```

APK:

```text
app/build/outputs/apk/debug/app-debug.apk
```

`CHAQUOPY_PYTHON` verilmezse `python3` kullanılır. Chaquopy `version "3.12"` istediği için bu Python yorumlayıcısının 3.12 olması gerekir.

### ARM64 host notu

Android SDK'nın `aapt2` ikilisi x86_64 ise ARM64 Debian/UserLAnd gibi ortamlarda çalışmayabilir. Bu durumda uyumlu bir `aapt2` yolu verilebilir:

```bash
./gradlew assembleDebug \
  -Pandroid.aapt2FromMavenOverride=/path/to/android-sdk/build-tools/34.0.0/aapt2
```

Bu değer makineye özeldir; depoya eklenmemelidir. `local.properties` de depoya eklenmez.

### Önceden derlenmiş XGBoost

Depoda ARM64 için derlenmiş şu dosya bulunur:

```text
app/src/main/jniLibs/arm64-v8a/libxgboost.so
```

Bu kitaplık XGBoost 2.1.4 kaynağından Android NDK ile derlenmiştir; yalnız `libm`, `libdl` ve `libc` bağımlılıkları vardır. Farklı bir ABI hedefliyorsanız kendi XGBoost derlemenizi `jniLibs/<abi>/` altına koymanız ve `abiFilters` ayarını güncellemeniz gerekir. Host makinenin x86_64 `libxgboost.so` dosyasını Android paketine koymayın.

## CSV formatı

- İlk satır başlık olmalıdır.
- En az 5 geçerli veri satırı gerekir.
- Hedef kolon seçilir; varsayılan öneri son kolondur.
- Ayırıcı otomatik algılanır: `,`, `;`, sekme veya `|`.
- `;` ayırıcısında ondalık virgül kabul edilir (`12,5` → `12.5`).
- Sayısal kolonlarda boş değerler `NaN` olarak işlenir.
- Kategorik kolonlarda en sık 20 değer tutulur; kalanlar `__diger__`, boşlar `__eksik__` olur.
- Varsayılan eğitim sınırı 50.000 satır, 300 özellik ve 20 kategoridir.

Örnek:

```csv
yas,gelir,sehir,hedef
34,52000,Istanbul,1
28,41000,Ankara,0
45,78000,Izmir,1
```

## Eğitim ve değerlendirme

Varsayılan bölme:

- Test: `%20`
- Validation: `%15`
- Train: kalan yaklaşık `%65`

Sınıflandırmada bölme, sınıf oranlarını koruyacak şekilde yapılır. Eğitim yalnız train kümesinde ilerler; validation kümesi erken durdurma için kullanılır. Test metrikleri, seçilen en iyi ağaç sayısıyla hesaplanır.

Varsayılan XGBoost parametreleri:

```text
tree_method=hist, nthread=2, max_depth=6, eta=0.1,
subsample=0.9, colsample_bytree=0.9, min_child_weight=1,
gamma=0, reg_alpha=0, reg_lambda=1, seed=42
```

- Regresyon: `reg:squarederror`, `rmse`
- İkili sınıflandırma: `binary:logistic`, `logloss`, `scale_pos_weight`
- Çok sınıflı: `multi:softprob`, `mlogloss`, `num_class`

Metrikler:

- Regresyon: RMSE, MAE, R², MAPE
- Sınıflandırma: accuracy, macro/weighted precision-recall-F1, AUC (ikili), karmaşıklık matrisi, sınıf bazlı metrikler

## Model formatı

`.xgblab` dosyası UTF-8 JSON'dur:

```json
{
  "format": "xgblab-1",
  "task": "regression",
  "target": "hedef",
  "feature_names": ["yas", "gelir", "sehir=Istanbul"],
  "input_schema": [
    {"name": "yas", "type": "numeric"},
    {"name": "gelir", "type": "numeric"},
    {"name": "sehir", "type": "categorical", "categories": ["Istanbul", "Ankara"]}
  ],
  "classes": [],
  "params": {"objective": "reg:squarederror"},
  "metrics": {"rmse": 0.42},
  "best_iteration": 87,
  "trees": 88,
  "model_json": "... XGBoost JSON modeli ..."
}
```

`model_json` alanı XGBoost'un kendi JSON modelini string olarak taşır. Yükleme sırasında `XGBoosterLoadModelFromBuffer` kullanılır. Model dosyaları güvenilmeyen kaynaklardan içe aktarılmamalıdır.

## Sınırlamalar

- Yalnız `arm64-v8a`; x86/x86_64 emülatörde çalışmaz.
- Tek hedef kolonlu, tablo biçimli CSV verileri hedeflenir.
- Eğitim verisi belleğe alınır; varsayılan 50.000 satır sınırı vardır.
- GPU, dağıtık eğitim ve OpenMP desteği yoktur.
- Optuna araması uygulamadaki sabit aralıklarla sınırlıdır.
- Model dosyaları JSON'dur; çok büyük modellerde dosya boyutu artabilir.
- Android cihaz üzerinde uçtan uca test, kurulum sonrası `Sistem > Kendi kendini test et` ile yapılmalıdır.

## Gizlilik

- `INTERNET` izni yoktur.
- CSV dosyaları, modeller ve deney veritabanı cihazda kalır.
- Derleme sırasında Gradle ve Chaquopy pip bağımlılıkları indirebilir; bu yalnız geliştirme makinesini ilgilendirir.
- Uygulama çalışırken dışarıya telemetri veya veri gönderimi yapılmaz.

## Proje yapısı

```text
app/
  src/main/
    AndroidManifest.xml
    java/com/xgboostlab/pro/MainActivity.java
    assets/ui/                  HTML, CSS, JavaScript arayüzü
    jniLibs/arm64-v8a/          libxgboost.so
    python/xgb_lab/             Python çekirdeği
    res/                        Android kaynakları
  build.gradle                  Chaquopy, ABI ve paketleme ayarları
gradle/wrapper/                 Gradle 8.7 wrapper
third_party/                    Üçüncü taraf lisans metinleri
LICENSE                         MIT lisansı
THIRD_PARTY_NOTICES.md          Üçüncü taraf bildirimleri
```

## Lisanslar ve üçüncü taraf bildirimleri

Bu projenin özgün kaynak kodu **MIT License** ile lisanslanmıştır. Üçüncü taraf paketler, runtime ve native kütüphaneler kendi lisansları altında kalır; kök `LICENSE` dosyası bunların lisansını değiştirmez.

- Kaynak envanteri ve kapsam notları: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)
- Tam lisans metinleri: [`third_party/`](third_party/); metinlerin alındığı upstream sürümleri: [`LICENSE_TEXT_SOURCES.md`](third_party/LICENSE_TEXT_SOURCES.md)
- Uygulama içi görünüm: **Sistem → Açık kaynak lisansları**
- Yayın APK'sını taramak için: `python scripts/audit_apk_licenses.py path/to/app-release.apk`

Önemli: NumPy 1.26.2 ve Optuna 4.1.0 sabitlenmiştir; Optuna'nın geçişli bağımlılıkları Gradle yapılandırmasında ayrı ayrı sürüm olarak sabitlenmemiştir. Bu yüzden son APK'nın kesin paket sürümleri ve lisans dosyaları build sonrasında audit script'i ile doğrulanmalıdır. Chaquopy runtime içindeki CPython ve incorporated-software bildirimleri de kullanılan 17.2.0 runtime artifact'ından ayrıca doğrulanmalıdır. `THIRD_PARTY_NOTICES.md` bu sınırı açıkça belirtir; bu dosyalar tek başına hukuki uygunluk garantisi değildir.
