# Mimari

## Bileşenler

```mermaid
flowchart TB
    subgraph ios["iOS uygulaması"]
        V[SwiftUI View] --> VM["ViewModel (@Observable)"]
        VM --> P[ClaridentAPI protokolü]
        P --> AC["APIClient (actor)"]
        AC --> KC[Keychain]
        VM --> Q[ImageQualityAnalyzer]
        V --> CAM[CameraService]
    end
    AC -->|HTTPS + JWT| R
    subgraph api["FastAPI"]
        R[Router] --> S[Servisler]
        S --> VP{VisionProvider}
        VP --> M[Mock]
        VP --> O[OpenAI]
        VP --> G[Gemini]
        S --> T[Tarife tablosu]
        S --> EMB[Embedder]
    end
    S --> DB[(PostgreSQL + pgvector)]
```

## Rapor oluşturma akışı

```mermaid
sequenceDiagram
    participant U as iOS
    participant A as API
    participant V as VisionProvider
    participant D as Postgres
    U->>U: Kalite kontrolü (parlaklık, Laplace varyansı)
    U->>A: POST /reports (JPEG, şikâyet)
    A->>A: Boyut ve biçim doğrulama
    A->>V: validate_image
    V-->>A: is_dental, confidence
    alt ağız içi değil
        A-->>U: 422 not_dental_image
    else
        A->>V: extract (JSON şeması)
        V-->>A: VisualExtraction
        A->>A: Çıktı guardrail'leri
        A->>A: estimate_costs(kategori, karmaşıklık)
        A->>D: Rapor + embedding
        A-->>U: 201 ReportOut
    end
    U->>A: GET /reports/{id}/matches
    A->>D: Kosinüs benzerliğine göre adaylar
    A->>A: Yapısal puanlama + gerekçeler
    A-->>U: Sıralı klinik listesi
```

Fotoğraf yalnızca bellekte işlenir; diske ya da veritabanına yazılmaz. Saklanan şey yapılandırılmış
rapordur.

## Veri modeli

```mermaid
erDiagram
    users ||--o| patient_profiles : has
    users ||--o| clinics : owns
    users ||--o{ reports : creates
    reports ||--o{ consultations : "shared via"
    clinics ||--o{ consultations : receives
    users {
        uuid id PK
        string email UK
        enum role "patient | dentist"
    }
    patient_profiles {
        uuid user_id PK
        int age
        string city
        enum budget_tier
        int anxiety_level
    }
    clinics {
        uuid id PK
        enum primary_specialty
        jsonb procedures
        jsonb equipment
        enum price_tier
        vector embedding
    }
    reports {
        uuid id PK
        jsonb observations
        jsonb estimate
        enum complexity_level
        vector embedding
    }
    consultations {
        uuid id PK
        enum status "new | reviewed | scheduled | archived"
        int match_percent
    }
```

## iOS katmanları

| Katman | Sorumluluk |
| --- | --- |
| `App` | `AppEnvironment` somut bağımlılıkları kurar; `SessionStore` oturum durumunu tutar |
| `Core` | Ağ, Keychain, kamera, görüntü kalitesi, ortak bileşenler. Özellik bilgisi içermez |
| `Domain` | API sözleşmesini yansıtan değer tipleri |
| `Features` | Ekran başına bir View ve bir ViewModel. ViewModel'ler yalnızca `ClaridentAPI` protokolünü görür |

ViewModel'ler protokole bağlı olduğu için testlerde ağ olmadan `MockAPI` ile çalışır. `APIClient` ise
`URLProtocol` taklidiyle ayrıca test edilir: token ekleme, hata zarfı, 401'de tek seferlik yenileme.
