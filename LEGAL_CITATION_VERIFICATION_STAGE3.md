# Hukuki Asistan — Aşama 3: Kaynak atıf denetimi

Bu aşama, modelin yanıtında yazdığı kanun/madde atıflarını yalnızca modele
sağlanan mevzuat maddeleriyle karşılaştırır. Uzun doğrudan alıntıların kaynak
metninde aynen bulunup bulunmadığını da denetler.

## Eklenenler

- `src/legal/verifier.py`: Kanun/madde kimliği ve uzun alıntı kontrolü.
- `src/ui/pages/assistant.py`: Cevabın altında kaynak atıf denetimi alanı.
- `tests/test_legal_citation_verifier.py`: Doğrulayıcı testleri.

## Durumlar

- `source_ids_verified`: Tespit edilen atıflar verilen kaynak maddelerle eşleşti.
- `needs_review`: En az bir atıf verilen kaynaklarda yok/belirsiz veya uzun alıntı
  metinde aynen bulunamadı.
- `missing_citations`: Yanıtta tanınan açık bir madde atfı bulunamadı.

## Önemli sınırlar

Bu denetim, hukuki yorumun doğru olduğunu, tüm hukuki iddiaların kaynaktan
çıktığını veya mevzuatın yürürlükte olduğunu kanıtlamaz. Yalnızca atıf yapılan
kanun/madde kimliğini ve 18 karakterden uzun tespit edilen doğrudan alıntıları
verilen kaynak kümesiyle karşılaştırır. Serbest anlatımdaki her hukuki iddia
henüz atomik iddialara ayrılıp ayrı ayrı doğrulanmamaktadır. Bu nedenle kullanıcı
arayüzünde sonuç, "hukuki doğrulama" değil "kaynak atıf kontrolü" olarak sunulur.

## GitHub'a eklenecek dosyalar

- Yeni: `src/legal/verifier.py`
- Güncelle: `src/ui/pages/assistant.py`
- Yeni: `tests/test_legal_citation_verifier.py`
- Yeni: `LEGAL_CITATION_VERIFICATION_STAGE3.md`
