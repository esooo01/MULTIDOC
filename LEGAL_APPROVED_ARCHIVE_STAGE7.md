# MULTIDOC AI — Aşama 7: Onaylı Mevzuat Arşivini Hukuki Asistan'a Bağlama

## Amaç

Aşama 5'te `legislation_ingest.py` tarafından alınan ve `pending_review` durumunda tutulan sürümler, incelemeci tarafından gerekçeli olarak onaylanmadan hukuki aramalara katılmaz. Bu aşama, onay ve ret akışını, sürüm/tarih filtresini ve mevcut Hukuki Asistan aramasına entegrasyonu sağlar.

## GitHub'a aktarılacak dosyalar

- `src/legal/approved_legislation.py` — onay/ret geçmişi, bekleyen kayıt listesi ve onaylı sürüm araması.
- `src/legal/assistant.py` — mevcut üç kanun korpusuyla onaylanmış mevzuatı birlikte arar.
- `scripts/review_mevzuat.py` — yerel incelemeci için CLI.
- `tests/test_approved_legislation.py` — onay, ret, tarih ve arama testleri.

## İnceleme akışı

1. Resmî kaynaktan edinilmiş dosya Aşama 5 manifestiyle içe aktarılır.
2. Kayıt `pending_review` olur ve Hukuki Asistan aramasında görünmez.
3. Yetkili proje bakım sorumlusu kaynak, yayıncı, metin, madde kayıtları ve tarih alanlarını inceler.
4. Gerekçeli `approved` veya `rejected` kararı kaydedilir; işlem `legislation_review_history` tablosunda iz bırakır.
5. Yalnızca `approved` kayıtlar aramaya girer. İleri yürürlük tarihli kayıtlar erken gösterilmez; yürürlük sonu geçmiş kayıtlar dışarıda kalır.

Örnek komutlar:

```bash
python scripts/review_mevzuat.py list
python scripts/review_mevzuat.py decide --version-id 1 --decision approved --reviewer "Proje İncelemecisi" --note "Resmî kaynak, belge sürümü ve madde ayrımı kontrol edildi."
```

Bu CLI yalnızca yerel/güvenli bakım ortamında kullanılmalıdır. Genel kullanıcılara açık bir onay arayüzü değildir. Uygulama kodunda tek başına `reviewer` metni kimlik doğrulama yerine geçmez.

## Veri güvenliği ve hukuki sınırlar

- `pending_review` ve `rejected` kayıtlar asla yanıta kaynak olamaz.
- Sadece kaydın `approved` olması içerik yorumunun hukuken doğru olduğunu kanıtlamaz; onay sorumlusu kaynağı ve metni ayrıca incelemelidir.
- `effective_date` gelecekteyse o tarihten önce aramada yer almaz.
- `repeal_date` geçilmişse kayıt güncel aramada yer almaz.
- Önceki sürümler silinmez; arama yalnızca belge başına tarih bakımından uygun en güncel onaylı sürümü seçer.
- Mevcut üç kanunluk PDF korpusu geriye dönük uyumluluk için aramada kalır. Bu eski kayıtlar için yürürlük kontrolü ayrı bir aşamadır.
- Bu entegrasyon Türkiye'deki tüm mevzuatın edinildiği anlamına gelmez. Kapsam yalnızca projeye eklenip doğrulanmış kaynaklarla sınırlıdır.

## Test

```bash
pytest -q tests/test_approved_legislation.py
```

Testler bekleyen ve reddedilmiş kayıtların dışlanmasını, onaylı kaydın aranmasını, inceleme gerekçesini, tekrar inceleme engelini ve yürürlük tarihlerini denetler.
