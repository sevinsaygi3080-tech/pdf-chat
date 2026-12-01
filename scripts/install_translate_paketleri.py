#!/usr/bin/env python3
"""Pinlenmiş Argos çeviri paketlerini data/system/translate altına kurar.

Docker yolu (2026-11-09 kullanıcı kararı): ``./pdf-chat.sh --run`` ve
``--models`` bu betiği UYGULAMA İMAJI içinde çalıştırır; paketler bağlanan
``/data`` (host: ``<proje>/data/system/translate/<cift>/``) altına SHA-256
pinli iner. Uygulama diskte paketi görünce ilk çeviri isteğinde indirme
onayı SORMAZ; tek doğrulama disktir. İndirme düşerse betik hata bildirir
ama GUI yine açılır — eksik pakette uygulamanın tek-onay zinciri devrede
kalır (otomatik indirme yok politikası değişmedi; buradaki indirme
kullanıcının ``--run``/``--models`` çağrısının açık sonucudur).

Kullanım:
    python install_translate_paketleri.py [cift ...]   # varsayılan: tümü
"""
from __future__ import annotations

import sys


def _ilerleme(yslenen: int, toplam: int) -> None:
    yuzde = min(100, int(yslenen * 100 / max(1, toplam)))
    print(f"\r  indiriliyor: %{yuzde} ({yslenen // (1024 * 1024)}/{toplam // (1024 * 1024)} MB)",
          end="", flush=True)


# Varsayılan küme (2026-11-09 kullanıcı kararı): tr↔en + it→tr köprüsü.
# Argos'ta doğrudan it_tr paketi YOK (endekste Türkçe yalnız en↔tr); it→tr
# çevirisi it_en + en_tr pivotuyla çalışır — bu yüzden it_en varsayılandır.
# en_it yalnız en→it isteği için gereklidir: varsayılan küme DIŞINDA; o yönde
# ilk istekte uygulama tek onay penceresiyle indirir.
VARSAYILAN_PAKETLER = ("tr_en", "en_tr", "it_en")


def main(argv: list[str]) -> int:
    # Docker mount'u (/app/src) önceliklidir; yerel koşumda PYTHONPATH=src.
    sys.path.insert(0, "/app/src")
    from pdfchat_translate import CeviriPaketiHata, PAKETLER, paket_durumu, paket_indir

    ciftler = list(argv) or list(VARSAYILAN_PAKETLER)
    bilinmeyen = [c for c in ciftler if c not in PAKETLER]
    if bilinmeyen:
        print(f"Bilinmeyen paket çifti: {', '.join(bilinmeyen)} "
              f"(bilinen: {', '.join(PAKETLER)})", file=sys.stderr)
        return 2

    hatalar: list[str] = []
    for cift in ciftler:
        if paket_durumu(cift) == "yüklü":
            print(f"{cift}: yüklü (atlandı, ağ kullanılmadı)")
            continue
        print(f"{cift}: indiriliyor (SHA-256 pinli: birincil + Drive aynası)...")
        try:
            sonuc = paket_indir(cift, progress=_ilerleme)
        except CeviriPaketiHata as exc:
            hatalar.append(cift)
            print(f"\n{cift}: HATA — {exc}", file=sys.stderr)
            continue
        if paket_durumu(cift) != "yüklü":
            hatalar.append(cift)
            print(f"\n{cift}: indirme döndü ama disk doğrulaması geçmedi", file=sys.stderr)
            continue
        print(f"\n{cift}: {sonuc} → data/system/translate/{cift}")
    if hatalar:
        print(f"Tamamlanamayan paketler: {', '.join(hatalar)}", file=sys.stderr)
        return 1
    print("İstenen çeviri paketlerinin tamamı data/system/translate altında hazır.")
    print("Not: en_it (en→it) varsayılan kümede değildir; gerekirse "
          "bu betiğe argüman olarak verin veya ilk en→it isteğinde uygulama tek onayla indirsin.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
