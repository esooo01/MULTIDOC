# Aşama 4 – Resmî mevzuat kaynak envanteri ve değişiklik izleyicisi

## Amaç

Bu aşama, kapsamlı mevzuat entegrasyonundan önce resmî kaynakların tek bir katalogda
kaydedilmesini ve kaynak sayfalarının erişilebilirlik/içerik değişikliği bakımından
izlenmesini sağlar.

## Eklenen modüller

- `src/legal/source_catalog.py`: Mevzuat Bilgi Sistemi ve Resmî Gazete için resmî kaynak envanteri; kapsanan mevzuat türleri.
- `src/legal/source_monitor.py`: HTTP durum kodu, ETag, Last-Modified ve SHA-256 parmak izi ile kaynak izleme; SQLite kayıtları; MBS kapsam sayılarının opsiyonel ayrıştırılması.
- `scripts/check_mevzuat_sources.py`: Kontrolü komut satırından çalıştırır.
- `tests/test_legal_source_monitor.py`: Ağ kullanmadan sahte yanıtlar üzerinden test eder.

## Çalıştırma

Proje kök dizininde:

```bash
python scripts/check_mevzuat_sources.py
```

Sonuçlar `data/mevzuat.db` içindeki `legal_source_state` ve
`legal_source_check_runs` tablolarına yazılır. Kontrol yalnızca kaynak sayfalarını
izler; mevzuat metnini indirmez veya mevcut maddeleri otomatik olarak değiştirmez.

## Kapsam ve sınırlamalar

- Mevzuat Bilgi Sistemi kendi açıklamasında güncel kodifiye mevzuatı günlük
  güncellediğini belirtir. Sistem, MBS'nin resmî kapsam açıklamasındaki sayısal
  bilgileri yakalamayı dener; sayfa tasarımı değişirse sayı üretmek yerine boş
  sonuç döndürür.
- MBS açıklamasında tebliğlerin 01.01.2004 tarihinden itibaren kapsandığı belirtilir.
- Resmî Gazete arşiv sayfası 07.02.1921 tarihinden itibaren sayı erişimi sağlandığını
  belirtir. Arşivdeki her belgenin tek metin/konsolide mevzuat olduğu varsayılmaz.
- Bir kaynak sayfasının SHA-256 değeri değişirse bu, mevzuatın değiştiğini tek başına
  kanıtlamaz; sayfa tasarımı, sayaç veya duyuru değişmiş olabilir.
- Otomatik tam metin indirme ve veritabanına alma ayrı bir aşamadır. Resmî sitelerin
  kullanım koşulları, erişim yöntemleri, teknik kısıtları ve yeniden kullanım
  hükümleri ayrıca doğrulanmadan toplu kazıma yapılmamalıdır.
- Bu aşama, 3 mevcut PDF kanununa yeni kanun eklemez ve tüm mevzuatın sisteme
  aktarıldığını iddia etmez.

## Güvenlik ve dayanıklılık

- Sadece katalogda tanımlanan HTTPS alan adları izlenir.
- Farklı bir alana yönlendirme reddedilir.
- İstek zaman aşımı uygulanır ve istekler düşük sıklıkla çalıştırılmalıdır.
- Ağ hatası diğer kaynakların kontrolünü durdurmaz.
- Değişim geçmişi SQLite'a kaydedilir.
- Testler ağ erişimi gerektirmez.
