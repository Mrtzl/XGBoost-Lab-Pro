# XGBoost Lab Pro

Android cihazlarda makine öğrenmesi modellerini doğrudan telefon üzerinde eğitmek ve farklı deneyler yapmak için geliştirilmiş bir mobil laboratuvar.

## Özellikler

- XGBoost ile regresyon ve sınıflandırma modelleri
- Optuna kullanarak hiperparametre optimizasyonu
- CSV dosyalarını içe aktarma ve işleme
- Model performansını değerlendirme ve özellik önemini analiz etme
- Deneyleri cihaz üzerinde kaydetme
- Modelleri içe ve dışa aktarma
- İnternet bağlantısı olmadan çalışma

## Teknolojiler

- Java
- Python
- XGBoost
- NumPy
- Optuna
- SQLite
- Chaquopy

## Derleme

```bash
git clone https://github.com/Mrtzl/XGBoost-Lab-Pro.git
cd xgboost-lab-pro
./gradlew assembleDebug
```

## Gereksinimler

- Android 7.0 veya üzeri
- ARM64
- JDK 17
- Python 3.12

## Gizlilik

Model eğitimi, veri işleme ve deneylerin yönetimi tamamen cihaz üzerinde yapılır. Uygulamanın çalışması için harici bir API'ye veya bulut hizmetine ihtiyaç yoktur.

## Lisans

Projenin özgün kodu MIT lisansı altında sunulmaktadır. Kullanılan üçüncü taraf kütüphaneler ise kendi lisans koşullarına tabidir.

Daha fazla bilgi için "THIRD_PARTY_NOTICES.md" dosyasını inceleyebilirsiniz.
