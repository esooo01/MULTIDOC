# Aşama 6 — Mevzuat güncelleme izleme ve inceleme iş akışı

## Amaç

Aşama 4'te eklenen resmî kaynak erişilebilirliği/parmak izi kontrollerini takvime bağlamak; kaynak sayfasında değişiklik görüldüğünde inceleme uyarısı oluşturmak; uyarıların insan tarafından sonuçlandırılmasını sağlamak.

## Eklenen dosyalar

- `src/legal/legislation_updates.py`: kontrol aralığı, değişiklik uyarıları ve uyarı inceleme API'si.
- `scripts/run_mevzuat_update_check.py`: terminalden zamanlanmış kaynak kontrolünü çalıştırır.
- `tests/test_legal_updates.py`: zamanlama, değişiklik algılama, tekrar uyarı önleme ve inceleme testleri.
- `.github/workflows/mevzuat-update-monitor.yml`: GitHub Actions ile günlük kontrol ve manuel çalıştırma.

## GitHub'a aktarılacak konumlar

- `src/legal/legislation_updates.py` → `src/legal/`
- `scripts/run_mevzuat_update_check.py` → `scripts/`
- `tests/test_legal_updates.py` → `tests/`
- `mevzuat-update-monitor.yml` → `.github/workflows/`
- `LEGAL_UPDATE_MONITOR_STAGE6.md` → depo ana dizini

## Çalıştırma

```bash
python scripts/run_mevzuat_update_check.py
```

Tüm kaynakları kontrol aralığını beklemeden çalıştırmak için:

```bash
python scripts/run_mevzuat_update_check.py --force
```

JSON raporu kaydetmek için:

```bash
python scripts/run_mevzuat_update_check.py --json data/mevzuat-source-report.json
```

## Kontrol aralıkları

- `daily_claimed_by_source`: 24 saatte bir
- `publication_days`: 24 saatte bir
- `on_change`: 7 günde bir
- Tanımsız sıklıklar: 7 günde bir

Bunlar kaynakların resmî güncellenme garantisi değildir; yalnızca bu uygulamanın kontrol takvimidir.

## Uyarı akışı

- İlk başarılı kontrol başlangıç parmak izini kaydeder; değişiklik uyarısı üretmez.
- Sonraki kontrolde kaynak sayfası parmak izi değişirse `source_content_changed` uyarısı oluşturulur.
- Kaynağa erişilemezse veya beklenmeyen alana yönlendirme olursa ayrı uyarı oluşturulur.
- Aynı uyarı tekrar tekrar eklenmez.
- Uyarı `reviewed_no_legal_change`, `update_required` veya `dismissed` olarak insan tarafından, gerekçe notuyla sonuçlandırılabilir.

## Önemli sınırlar

1. Kaynak ana sayfasındaki HTML değişikliği bir kanun maddesinin değiştiğini kanıtlamaz.
2. Bu aşama mevzuatın tam metnini otomatik indirmez, sürüm onayı yapmaz ve Hukuki Asistan aramasına yeni madde eklemez.
3. Bir güncelleme gerektiğine karar verilirse resmî metin izin verilen kanaldan edinilmeli; Aşama 5'teki manifest içe aktarma iş akışıyla `pending_review` durumunda içe alınmalı; yetkili inceleme sonrasında onaylanmalıdır.
4. GitHub Actions ağı, resmî siteler veya GitHub cache davranışı nedeniyle kontrol başarısız olabilir. Workflow raporu bu nedenle bir izleme çıktısıdır; mevzuatın güncel olduğuna dair garanti değildir.
5. Kaynak kullanım koşulları ve otomatik erişim izinleri ayrıca gözetilmelidir. Erişim engelleri aşılmamalıdır.

## SQLite tabloları

- Aşama 4'teki `legal_source_state` ve `legal_source_check_runs` tekrar kullanılır.
- `legal_update_alerts`: değişiklik/erişilememe uyarılarını ve insan inceleme sonucunu tutar.

## Test

```bash
pytest -q tests/test_legal_updates.py
```

Testlerde gerçek ağa çıkılmaz; sahte HTTP yanıtları kullanılır.
