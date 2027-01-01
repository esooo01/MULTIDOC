# Aşama 5 — Kapsamlı mevzuat içe aktarma altyapısı

## Bu aşamanın amacı

Mevcut üç kanunluk PDF aktarımına bağlı kalmadan farklı türde mevzuat belgelerini
tek bir sürüm kontrollü yapıda içe aktarabilmek. Bu aşama, tüm mevzuatın otomatik
indirildiğini veya hukuken doğrulandığını iddia etmez.

## Eklenen dosyalar

- `src/legal/legislation_ingest.py`: PDF, HTML, TXT ve DOCX dosyalarını okur; madde metinlerine ayırır; sürüm ve kaynak bilgisini SQLite'a kaydeder.
- `scripts/import_official_legislation.py`: Manifest üzerinden toplu aktarımı başlatır.
- `tests/test_legislation_ingestion.py`: Madde ayrıştırma, manifest, sürüm, tekrar içe aktarma ve güvenlik testleri.
- `mevzuat/manifest.example.json`: Manifest biçimi örneği.

## Dosyaları hazırlama

1. Resmî kaynaktan veya kullanımına izin verilen bir kaynaktan edinilmiş mevzuat dosyasını `mevzuat/inbox/` içine koy.
2. Proje kökündeki `manifest.example.json` dosyasını `mevzuat/manifest.json` olarak kopyala.
3. Belgenin gerçek başlığını, türünü, numarasını, kaynak URL'sini ve tarihlerini doğrulayarak düzenle.
4. `local_path` alanını proje köküne göre yaz.

## Çalıştırma

```bash
python scripts/import_official_legislation.py --manifest mevzuat/manifest.json
```

## Veri güvenliği ve doğruluk

- İnternet üzerinden otomatik indirme yapmaz; yalnızca yerel dosyaları işler.
- Yalnızca HTTPS kaynak URL'si kabul eder; bu kontrol tek başına kaynağın resmî olduğunu kanıtlamaz.
- Proje klasörü dışındaki dosya yollarını reddeder.
- Desteklenen biçimler PDF, HTML, TXT ve DOCX'tir.
- Aynı belge ve aynı SHA-256 içeriği ikinci kez eklenmez.
- Her farklı içerik yeni bir sürüm kaydı olur; önceki sürüm silinmez.
- Yeni sürümler `pending_review` durumunda kaydedilir. Doğrulama yapılmadan mevcut Hukuki Asistan aramasına dahil edilmemelidir.
- PDF metninde madde başlığı bulunamazsa belge sessizce atlanmaz; hata verir.
- Bu aşama mevcut üç kanunun eski `laws/law_articles` kayıtlarını değiştirmez.

## Veritabanı tabloları

- `legislation_documents`: Düzenlemenin kimliği ve temel bilgileri.
- `legislation_versions`: Her dosya sürümünün SHA-256 değeri, kaynak URL'si, tarihler ve inceleme durumu.
- `legislation_articles`: Sürüme bağlı madde metinleri.
- `legislation_articles_fts`: Tam metin arama için FTS5 indeksi.

## Kapsam sınırı

Bu aşama, kapsamlı mevzuatı sisteme alabilecek içe aktarma mekanizmasını kurar.
Resmî sitelerden toplu otomatik çekim, erişim koşulları ve yeniden kullanım hükümleri
ayrıca incelenmeden etkinleştirilmez. Bir dosyanın sisteme alınması yürürlükte olduğu
veya güncel konsolide metin olduğu anlamına gelmez.
