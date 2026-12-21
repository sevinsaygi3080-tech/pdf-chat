# aday-201 — Windows EXE güncel kodla yeniden derlendi + duman (2026-12-18)

## Durum

`dist/pdfchat_exe/pdf-chat.exe` 18 Ara 17:27 (aday-200) kalmıştı; aday-201
(BM25 k1/b env-ayarı, tek kaynak `pdfchat_bm25_compat.bm25_ayarlar` ve disk
önbellek imzası `k1`/`b`) EXE'de yoktu.

## Derleme

- `bash ./pdf-chat.sh --exe` → imaj stamp'i uygun (yeniden kurulum yok),
  wine + PyInstaller koşumu `Build complete!`, `══ EXE hazır ══`, rc=0
  (`/tmp/aday201_exe.log`).
- Çıktı: `dist/pdfchat_exe/pdf-chat.exe` 29 MB (2026-12-19 02:27) +
  `_internal/` (89 girdi), elma-sahipli.

## Duman (aday-191/200 standardı)

- Kapsayıcı: `pdf-chat-exe-builder:dev`, xvfb koşum-içinde kuruldu,
  `setpriv --reuid=1000` ile `/tmp/.exe_duman.sh` (wine + `--gui-self-test`,
  `timeout 600`).
- Sonuç: 58 INFO satırı; **"Zeyrek hazır"** ve **"Sistem veri preloader
  tamamlandı"** görüldü; `/tmp/exe_duman.log` (23:30:59) yazıldı. Günlük
  `dist/` dışına yazılır; `dist/` içindeki dosya tazelik kapısını kırar.
- Sınır (önceki kayıtlarla aynı): `--gui-self-test` GUI ana döngüsünde
  beklediği için `DUMAN-RC=124` (600 sn zaman aşımı). Bu, aday-200'deki
  kabul barıyla aynı; Windows-gerçek koşumda self-test doğrulaması kullanıcı
  testine kalır.

## Etki

- Dağıtım EXE'si artık aday-201 kodunu (aday-201 ölçüm/önbellek imzası
  dahil: `b886a18`) taşıyor.
