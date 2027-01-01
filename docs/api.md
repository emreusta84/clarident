# API sözleşmesi

Taban yol: `/api/v1`. Güncel ve etkileşimli şema: `http://localhost:8000/docs`.

Kimlik doğrulama `Authorization: Bearer <access_token>` başlığıyla yapılır. Erişim token'ı kısa
ömürlüdür; `POST /auth/refresh` yeni bir çift verir.

| Yöntem | Yol | Rol | Açıklama |
| --- | --- | --- | --- |
| POST | `/auth/register` | – | Hasta ya da hekim hesabı açar, token çifti döner |
| POST | `/auth/login` | – | Token çifti döner |
| POST | `/auth/refresh` | – | Refresh token ile yeni çift |
| GET | `/auth/me` | her ikisi | Oturum sahibi |
| GET, PUT | `/patients/me` | hasta | Hasta profili |
| GET | `/catalog` | – | İşlem tarifesi, uzmanlıklar, ekipman, şehirler |
| GET | `/clinics` | her ikisi | Klinik listesi; `city`, `specialty`, `limit`, `offset` |
| GET, PUT | `/clinics/me` | hekim | Hekimin kendi klinik profili |
| GET | `/clinics/{id}` | her ikisi | Klinik detayı |
| POST | `/reports` | hasta | `multipart/form-data`: `image`, `complaint`, `demo_case` |
| GET | `/reports`, `/reports/{id}` | hasta | Hastanın raporları |
| GET | `/reports/{id}/matches` | hasta | Rapora göre sıralı klinikler |
| POST | `/consultations` | hasta | Raporu bir kliniğe gönderir |
| GET | `/consultations` | her ikisi | Hasta: gönderdikleri. Hekim: kliniğine gelenler. `status` filtresi |
| PATCH | `/consultations/{id}` | hekim | Durum günceller |

## Hata biçimi

Uygulama hataları sabit bir kod ve kullanıcıya gösterilebilir Türkçe mesaj taşır:

```json
{
  "detail": {
    "code": "not_dental_image",
    "message": "Bu fotoğrafta ağız içi görünmüyor. Lütfen dişleriniz net görünecek şekilde yeniden çekin."
  }
}
```

| Durum | Kod | Ne zaman |
| --- | --- | --- |
| 401 | `invalid_credentials`, `invalid_token`, `not_authenticated` | Giriş ya da token hatası |
| 403 | `forbidden` | Rol bu işleme yetkili değil |
| 404 | `report_not_found`, `clinic_not_found`, `consultation_not_found` | Kayıt yok ya da başkasına ait |
| 409 | `email_taken`, `already_requested` | Tekrarlanan kayıt |
| 413 | `image_too_large` | 8 MB üstü yükleme |
| 422 | `invalid_image`, `not_dental_image` | Bozuk dosya ya da ağız içi olmayan fotoğraf |
| 502 | sağlayıcı hatası | Görüntü modeli yanıt vermedi ya da şemaya uymadı |

Gövde doğrulama hataları FastAPI'nin standart 422 biçimiyle döner.

## Örnek: rapor

```json
{
  "id": "09b520d8-19ba-450d-a13c-462759c9a813",
  "created_at": "2027-01-01T11:22:05Z",
  "provider": "mock",
  "observations": [
    {
      "code": "anterior_chipping",
      "label": "Ön dişte kırık",
      "description": "Üst orta kesici dişin kesici kenarında küçük bir kırık görülüyor.",
      "confidence": 0.91,
      "regions": ["upper_anterior"]
    }
  ],
  "suggested_categories": ["restorative", "veneers"],
  "complexity_level": "low",
  "confidence_score": 0.84,
  "estimate": {
    "currency": "TRY",
    "tariff_version": "2027.1",
    "items": [
      {
        "procedure_code": "composite_bonding",
        "name": "Kompozit bonding",
        "quantity": 1,
        "min_total": 3000,
        "max_total": 7000
      }
    ]
  }
}
```

Örnek kısaltılmıştır; tam alan listesi için `/docs`.
