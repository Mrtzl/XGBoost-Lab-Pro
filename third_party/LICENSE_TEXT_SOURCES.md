# Lisans metni kaynak sürümleri

Bu dosya, `third_party/` altındaki lisans metinlerinin hangi upstream dağıtımlarından toplandığını belirtir. **Bu tablo APK'nın gerçek paket sürüm kilidi değildir.** Gradle, Optuna'nın geçişli bağımlılıklarını sabitlemediği için release APK'daki sürümler farklı olabilir.

| Paket | Lisans metninin alındığı upstream dağıtım |
|---|---:|
| NumPy | 1.26.2 (projenin sabit sürümü) |
| Optuna | 4.1.0 (projenin sabit sürümü) |
| SQLAlchemy | 2.0.50 |
| Alembic | 1.18.4 |
| Mako | 1.3.12 |
| MarkupSafe | 3.0.3 |
| colorlog | 6.10.1 |
| packaging | 25.0 |
| tqdm | 4.67.3 |
| typing_extensions | 4.16.0 |
| greenlet | 3.5.1 |
| Chaquopy | 17.2.0 |
| CPython PSF lisans metni | CPython 3.12.15 upstream `LICENSE` içindeki PSF License Version 2 bölümü |
| XGBoost | 2.1.4 (projenin sabit sürümü) |
| Gradle / Android Gradle Plugin | Apache License 2.0; build-time bileşenler |

Geçişli bağımlılıkların gerçek sürümlerini `scripts/audit_apk_licenses.py` ile release APK içinden çıkarın. Gerçek sürüm bu tabloda belirtilenden farklıysa, ilgili paketin tam lisans dosyasını o sürümün upstream wheel/sdist paketinden alın ve bu tabloyu güncelleyin.
