# Hukuki Asistan — Mevzuat altyapısı (ilk geliştirme aşaması)

Bu aşamada projedeki mevcut üç mevzuat PDF'i ayrı bir SQLite veri tabanına aktarılır. Ana belge analiz veritabanı değiştirilmez.

## Oluşan bileşenler

- `src/legal/corpus.py`: PDF metni çıkarma, madde bölümlendirme, SQLite şeması, FTS5 araması ve kapsam raporu.
- `scripts/import_mevzuat.py`: mevcut PDF kaynaklarını veri tabanına aktarma komutu.
- `data/mevzuat.db`: ilk içe aktarma çıktısı.
- `tests/test_legal_corpus.py`: şema, madde ayırma ve arama testleri.

## Çalıştırma

Proje kök dizininde:

```bash
python scripts/import_mevzuat.py
```

## Mevcut kapsam

| Kanun | Ayrıştırılan madde kayıtları |
|---|---:|
| 4857 sayılı İş Kanunu | 137 |
| 6098 sayılı Türk Borçlar Kanunu | 653 |
| 6502 sayılı Tüketicinin Korunması Hakkında Kanun | 96 |

Bu sayılar PDF'lerden ayrıştırılan kayıt sayılarıdır; yürürlükteki madde sayısının veya eksiksiz/güncel mevzuat kapsamının kanıtı değildir. PDF kaynaklarının güncelliği ve madde ayrıştırma kalitesi ayrıca doğrulanmalıdır. Mevcut Hukuki Asistan arayüzü bu aşamada henüz yeni FTS5 veri tabanına bağlanmamıştır.

## Bilinçli sınırlar

- Yeni mevzuat eklemek için kaynak/metadata tanımı ve uygun madde ayrıştırma doğrulaması gerekir.
- Mevcut içe aktarma, geçmiş mevzuat sürümlerini arşivlemez; aynı kanun tekrar içe aktarılırsa mevcut kayıt güncellenir.
- Otomatik internetten indirme veya güncelleme yapılmaz.
- Bu veri tabanı tek başına hukuki görüş veya doğrulanmış cevap üretmez.
