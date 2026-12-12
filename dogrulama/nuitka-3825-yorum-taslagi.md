# Nuitka #3825 — bağımsız doğrulama yorumu (FİNAL v2; gönderim kullanıcıya ait) — 2026-12-12'de durum teyidi yapıldı: taslak hâlâ hazır, gönderim bekliyor

Hedef: https://github.com/Nuitka/Nuitka/issues/3825 (başlık evrilmiş:
"Locale issues with paths containing surrogates")
Aşağıdaki İngilizce metin kopyala-yapıştır-hazır. Kural: hiçbir hesap-adı /
anahtar / özel-yol kullanılmaz; yalnız ölçüm-kanıtı.

---

**Independent confirmation** — standalone binary aborts (SIGABRT, core dumped,
pre-Python) when the install path contains non-ASCII characters, matching the
reports above. Reproduced with **Nuitka 2.8.10**, Python 3.12, x86_64.

Environment matrix (single binary, unchanged):

| Context | Result |
|---|---|
| Host Debian 13 (trixie), glibc 2.41-12+deb13u4, path contains `İ` (Turkish) | **SIGABRT before Python init** (gdb: no libpython frames; strace: abort right after locale-archive/gconv-cache mapping, no stderr output) |
| Same host, ASCII path (`/tmp/nkdist`) | init completes normally, app reaches Python-level startup |
| `env -i` (empty environment) | still SIGABRT |
| `LC_ALL=C` with non-ASCII path | still SIGABRT |
| `GLIBC_TUNABLES=glibc.pthread.rseq=0` | still SIGABRT |
| `python:3.12-slim-bookworm` container (same binary, mounted) | **survives init** (only expected app-level data-file error) |
| `debian:trixie` container (glibc **identical**: 2.41-12+deb13u4) | **survives init** |

Data points beyond the original reports:
- The abort is not explained by glibc major version or patch level: the trixie
  container with a byte-identical glibc runs the same binary fine, so the
  difference is in the host runtime context, consistent with the
  locale/surrogate theory in the issue title.
- `LC_ALL=C` does **not** rescue the non-ASCII path (prior reports may want to
  re-check whether locale-forcing is an effective workaround; for us it is not).
- rseq tunable has no effect (rules out one earlier hypothesis).
- We did not test `--onefile`; the issue's finding that onefile is unaffected
  (ASCII temp extraction) is consistent with our standalone results.
- Workaround confirmed: moving the dist tree to an ASCII-only path is fully
  effective for end users (Turkish `İndirilenler`/"Downloads"-equivalent
  directories are a natural trap for non-ASCII paths).

Happy to provide the gdb/strace excerpts or test the fix on request.

---

## Gönderim-protokolü (Türkçe; kullanıcı-için — yorum-aşağıdaki-gövde-değil)

1. **Nereye:** yukarıdaki İngilizce-gövdeyi #3825'e **yorum**-olarak-ekle
   (yeni-rapor-AÇMA — başlık-ve-rapor-zaten-evrilmiş; kural: mevcut-işe-katıl).
2. **Ne-eklenmez:** şirket/kişi-adı, dosya-yolları (~/pdf-chat vb. — yalnız
   `/tmp/nkdist`-gibi-nötr-örnek), ekran-görüntüsü-gereksiz (metin-yeterli).
3. **İsteğe-bağlı-güçlendirme (derleme-sonrası):** sen-makinede
   `./pdf-chat.sh --nuitka` koştuktan-sonra 3-satır-bağımsız-teyit-ekleyebilirsin:
   ```bash
   cp -r dist/nuitka/pdf-chat-nuitka.dist /tmp/nk-dist-ascii && /tmp/nk-dist-ascii/pdf-chat-nuitka --help   # beklenen: açılır
   mv /tmp/nk-dist-ascii /tmp/nk-dist-İ   && /tmp/nk-dist-İ/pdf-chat-nuitka --help                          # beklenen: SIGABRT
   ```
   Sonuç-yorumuna-tek-satır-olarak: "Reconfirmed with the final packaging
   toolchain (same Nuitka version): ASCII path OK, non-ASCII path SIGABRT."
4. **Sıra-önerisi:** yorumu-şimdi-gönder (kanıt-bağımsız-ve-tam); 3.-adım-
   ek-teyidi-sonra-ayrı-kısa-yorum-olarak-da-geçerli.

## Kanıt-zinciri (bizim-taraf; yorum-metnine-GİRMEZ)
- Bulgu-A-matrisi: P5-ASCII-ALIVE vs `İndirilenler`-abort; env-i/LC_ALL/rseq-
  abort; trixie-container-ALIVE; glibc-byte-identical → dis-rapor-8-(aday-118
  bölümleri).
- Zincir-bağlamı: kanonik-paket-aday-122 (K-3-kullanıcı-yeşili 2026-11-25);
  Nuitka-binary-senin-makinede-ilk-derleme-BEKLEMEDE (reçete:
  nuitka-binary-recete-122.md) — yorum-bu-derlemeye-BAĞLI-DEĞİL (kanıt-118-
  turunun-Docker-build'inden).
