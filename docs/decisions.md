# Tasarım kararları

## Fiyatı model değil tarife tablosu üretir

Görüntü modeli yalnızca tedavi kategorisi ve karmaşıklık düzeyi döndürür. Fiyat, seans ve süre
`backend/app/data/dental_tariffs.json` dosyasından deterministik olarak hesaplanır. Böylece aynı bulgu
her zaman aynı aralığı verir, model bir rakam uyduramaz ve tarife tek dosyadan güncellenir. Tarifedeki
rakamlar örnek değerlerdir; güncel piyasa fiyatı olarak doğrulanmamıştır.

## Teşhis değil ön değerlendirme

Fotoğraftan arayüz çürüğü, kök ve kemik durumu görülemez. Bu yüzden her rapor görülemeyenleri
(`limitations`) ve bir uyarı metnini taşır, bulgular güven puanıyla gösterilir ve düşük güvenli
bulgular çıktı guardrail'inde elenir.

## İki aşamalı guardrail

Önce görüntünün ağız içi olup olmadığı sorulur, ancak ondan sonra çıkarım yapılır. İlgisiz bir
fotoğraf için uydurma bulgu üretilmesini engeller ve hatalı yüklemede ikinci, daha pahalı çağrıyı
atlar. Model çıktısı `extra="forbid"` Pydantic şemalarıyla doğrulanır; geçersiz JSON bir kez yeniden
denenir, sonra 502 döner.

## Hibrit eşleştirme

Yalnızca vektör benzerliği, iyi yazılmış bir tanıtım metnini gerçek yetkinliğin önüne geçirebilir.
Yalnızca kural tabanlı puan ise serbest metindeki şikâyeti kaçırır. Bu yüzden pgvector aday getirir,
yapısal sinyaller (uzmanlık, işlem listesi, ekipman, bütçe, mesafe) sıralamayı düzeltir. Ağırlıklar
(%45 / %30 / %15 / %10) ürün tercihidir, veriyle ayarlanmamıştır; gerçek kullanımda dönüşüm verisiyle
kalibre edilmesi gerekir.

Her sonucun gerekçesi puanı üreten aynı koddan çıkar; açıklama sonradan uydurulmaz.

## Anahtarsız demo modu

`MOCK_AI=true` iken görüntü modeli yerine sabit senaryolar, OpenAI embedding'i yerine hash tabanlı
deterministik bir embedder kullanılır. Depoyu klonlayan kişi hiçbir hesap açmadan tüm akışı
çalıştırabilir ve testler ağ erişimi olmadan tekrarlanabilir kalır. Mock guardrail basit bir renk
oranı sezgiseline dayanır; gerçek bir sınıflandırıcı değildir.

## Fotoğraf saklanmaz

Ağız içi fotoğrafı sağlık verisidir. API görüntüyü bellekte işler ve yalnızca yapılandırılmış raporu
saklar. Gerçek bir üründe buna ek olarak açık rıza, saklama süresi ve silme akışı gerekir; bunlar demo
kapsamında değildir.

## Cihaz üstü kalite kontrolü

Bulanık ya da karanlık kare sunucuya gitmeden telefonda elenir: görüntü 256 piksele indirgenir,
ortalama parlaklık ve Laplace varyansı Accelerate ile hesaplanır. Kullanıcı anında geri bildirim alır
ve boşa model çağrısı yapılmaz. Eşikler sentetik görüntülerle test edilmiştir, gerçek ağız içi
fotoğraflarıyla kalibre edilmemiştir.

## iOS durumu: Observation + protokol sınırı

ViewModel'ler `@Observable` sınıflardır ve ağ katmanını yalnızca `ClaridentAPI` protokolü üzerinden
görür. `APIClient` bir `actor`'dür; eşzamanlı 401'ler tek bir token yenileme çağrısını paylaşır.
Token'lar Keychain'de `WhenUnlockedThisDeviceOnly` erişimiyle tutulur.

## Gelir modeli (uygulanmadı)

Düşünülen model hekimden aylık aboneliktir. Hasta başına komisyon, sağlık alanındaki hasta yönlendirme
ve reklam kısıtları nedeniyle riskli görünmektedir; bu konu hukuki olarak doğrulanmamıştır. Depoda
ödeme kodu yoktur.
