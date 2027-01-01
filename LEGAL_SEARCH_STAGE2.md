# Hukuki Asistan — Aşama 2: Arama ilgililiği

Bu aşama, mevcut SQLite/FTS5 mevzuat altyapısını koruyarak arama sonuçlarının
sıralanmasını ve alakasız maddelerin azaltılmasını geliştirir.

## Değişiklikler

- Kullanıcının açıkça yazdığı kanun numarası sonuçları o kanunla sınırlar.
- Korpusta bulunmayan açık kanun numarası için başka kanunlardan sonuç üretmez.
- "Madde 15" gibi açık madde atıflarını doğrudan arar.
- Çok kelimeli sorularda tek bir genel kelimenin sonuçları doldurmasını önlemek
  için eşleşen anlamlı terimleri ve nadir terimleri dikkate alır.
- "En fazla kaç ay/yıl?" gibi sınır sorularında maddenin aynı birim için
  sayısal sınır ve üst sınır ifadesi içermesini denetler.
- `relevance_score` ve `matched_terms` alanlarını arama sonuçlarına ekler.

## Sınırlar

Bu, Türkçe hukuk dilini bütünüyle anlayan bir anlamsal arama modeli değildir.
Kelimelerin ekleri ve eş anlamlıları için kapsamlı dil işleme henüz eklenmemiştir.
Mevzuatın yürürlük durumu veya cevabın hukuki doğruluğu bu aşamada tek başına
kanıtlanmaz. Arama sonucu yalnızca kaynak bulma desteğidir.

## Güncellenen dosyalar

- `src/legal/corpus.py`
- `tests/test_legal_search_quality.py`
