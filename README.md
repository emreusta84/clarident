# Clarident

Yapay zekâ destekli diş ön değerlendirme, maliyet tahmini ve uzman eşleştirme platformu.
Hasta ağız içi fotoğrafını çeker, yapılandırılmış bir ön değerlendirme raporu ve tarifeye dayalı
maliyet aralığı alır, vakasına en uygun kliniklerle gerekçeli olarak eşleşir ve tek dokunuşla
görüşme talep eder. Diş hekimi klinik profilini girer ve gelen talepleri yönetir.

> Bu depo bir portföy/demo projesidir. Tıbbi cihaz değildir, teşhis koymaz ve gerçek hasta verisiyle
> kullanılmak üzere tasarlanmamıştır. Klinikler, hastalar ve fiyatlar örnek veridir.

| Katman | Teknoloji |
| --- | --- |
| iOS | Swift 5.9, SwiftUI, iOS 17+, Observation, async/await, AVFoundation, Accelerate, XcodeGen |
| API | Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2 (async), Alembic |
| Veri | PostgreSQL 16 + pgvector (HNSW, kosinüs benzerliği) |
| Yapay zekâ | OpenAI veya Gemini görüntü modeli; anahtarsız çalışan deterministik `MOCK_AI` modu |
| Test | pytest (93 test), XCTest |

## Nasıl çalışır

```mermaid
flowchart LR
    subgraph iOS["iOS (SwiftUI)"]
        A[Kamera / galeri / demo vaka] --> B[Cihaz üstü kalite kontrolü<br/>parlaklık + netlik]
    end
    B -->|multipart JPEG| C
    subgraph API["FastAPI"]
        C[1. Görüntü guardrail'i<br/>ağız içi mi?] -->|hayır| X[422 not_dental_image]
        C -->|evet| D[2. Yapılandırılmış çıkarım<br/>bulgu, bölge, kategori, karmaşıklık]
        D --> E[Çıktı guardrail'leri<br/>şema + güven eşiği]
        E --> F[3. Maliyet motoru<br/>tarife tablosu, model fiyat üretmez]
        F --> G[(Rapor + embedding)]
        G --> H[Eşleştirme motoru<br/>pgvector + yapısal puan]
    end
    H --> I[Gerekçeli klinik sıralaması]
    I --> J[Görüşme talebi] --> K[Hekim paneli]
```

### Eşleştirme puanı

Her klinik için dört bileşen 0–1 aralığında hesaplanır ve ağırlıklı toplanır:

| Bileşen | Ağırlık | Kaynak |
| --- | --- | --- |
| Anlam benzerliği | %45 | Rapor metni ile klinik profili embedding'lerinin kosinüs benzerliği (pgvector) |
| Uzmanlık ve işlem | %30 | Önerilen tedavi kategorileri ↔ uzmanlık, önerilen işlemler ↔ kliniğin işlem listesi |
| Deneyim ve ekipman | %15 | Deneyim yılı, vakayla ilgili ekipman (ör. ortodonti için ağız içi tarayıcı) |
| Bütçe ve konum | %10 | Bütçe bandı uyumu, hastanın şehrine uzaklık (Haversine) |

Her sonuç, puanı oluşturan gerekçelerle birlikte döner: `Uzmanlık: Ortodonti`,
`Önerilen 4 işlemin 3 tanesini yapıyor`, `İstanbul içinde, yaklaşık 5 km`.

## Hızlı başlangıç

Gereksinim: Docker. API anahtarı gerekmez.

```bash
cp .env.example .env
make up          # Postgres + API; migration ve örnek veri otomatik yüklenir
make test        # backend testleri
```

API `http://localhost:8000` adresinde, etkileşimli doküman `http://localhost:8000/docs` adresinde açılır.

### iOS

Gereksinim: macOS, Xcode 15+, [XcodeGen](https://github.com/yonaskolb/XcodeGen).

```bash
make ios-gen
open ios/Clarident.xcodeproj
```

Testleri komut satırından çalıştırmak için (cihaz adını `xcrun simctl list devices available`
çıktısındaki bir Simulator ile değiştirin):

```bash
cd ios
xcodebuild test -project Clarident.xcodeproj -scheme Clarident \
  -destination 'platform=iOS Simulator,name=iPhone 17'
```

Simulator'da çalıştırın; uygulama `http://localhost:8000` adresindeki API'ye bağlanır
(`ios/project.yml` içindeki `APIBaseURL`). Simulator'da kamera olmadığı için giriş ekranındaki demo
hesaplarını ve değerlendirme ekranındaki demo vakaları kullanın. Kamera izni uyarısı ve fotoğraf
seçici gibi sistem ekranları uygulamanın değil cihazın dilinde görünür.

### Demo hesapları

Şifre hepsi için `Demo1234!`.

| Rol | E-posta |
| --- | --- |
| Hasta | `hasta@clarident.app`, `hasta2@clarident.app`, `hasta3@clarident.app` |
| Diş hekimi | `klinik01@clarident.app` … `klinik25@clarident.app` |

### Gerçek görüntü modeliyle çalıştırma

`.env` içinde `MOCK_AI=false` yapın, `VISION_PROVIDER` değerini `openai` ya da `gemini` olarak seçin ve
ilgili API anahtarını girin. Mock modda bulgular, seçilen demo vakaya (ya da görüntünün özetine) göre
sabit senaryolardan gelir; görüntü gerçekten yorumlanmaz.

## Depo yapısı

```
backend/
  app/api/routes/      auth, patients, clinics, reports, matches, consultations
  app/services/        ai_pipeline, cost_estimator, matching_engine, embeddings
  app/data/            dental_tariffs.json, seed_clinics.json, cities.json
  alembic/             şema migration'ları
  tests/               pytest
ios/
  Clarident/App/       composition root, oturum durumu
  Clarident/Core/      APIClient, Keychain, kamera, görüntü kalitesi, tasarım bileşenleri
  Clarident/Domain/    modeller
  Clarident/Features/  Auth, Capture, Report, Matches, Patient, Dentist
  ClaridentTests/      XCTest
docs/                  mimari, API ve tasarım kararları
```

## Dokümanlar

- [Mimari](docs/architecture.md)
- [API sözleşmesi](docs/api.md)
- [Tasarım kararları](docs/decisions.md)

## Kapsam dışı bırakılanlar

Ödeme ve abonelik, gerçek hekim sicil doğrulaması, bildirimler, mesajlaşma ve randevu takvimi yoktur.
Gelir modeli (hekimden abonelik) [tasarım kararları](docs/decisions.md) içinde yalnızca not olarak yer alır.
