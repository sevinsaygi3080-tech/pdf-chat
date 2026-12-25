#!/usr/bin/env python3
"""Sızdırmış 5 sağlayıcı anahtarı için güvenli yerel rotasyon yardımcısı.

2026-12-16 olayında groq/ollama/cohere/openrouter/nvidia anahtarları repo
köküne döküldü ve sohbete eklendi. Sağlayıcı panellerinde eski anahtarlar
iptal edilip yenileri üretildikten sonra bu betik OS keyring'ini
(`pdfchat` servisi, `{provider}_key`) günceller.

Güvenlik: anahtar değeri argüman olarak alınmaz, dosyaya yazılmaz ve
ekrana basılmaz; yalnızca `getpass` ile görünmeden okunur. Doğrulama
bellek içi SHA-256 karşılaştırmasıyla yapılır.

Kullanım:
    .venv/bin/python scripts/anahtar_rotasyonu.py --durum
    .venv/bin/python scripts/anahtar_rotasyonu.py --guncelle groq
    .venv/bin/python scripts/anahtar_rotasyonu.py --sil groq
"""
from __future__ import annotations

import argparse
import getpass
import hashlib
import sys

SERVIS = "pdfchat"
SAGLAYICILAR = ("groq", "ollama", "cohere", "openrouter", "nvidia")


def _alan(ad: str) -> str:
    return f"{ad}_key"


def _parmak(deger: str) -> str:
    """Yalnız bellek-içi karşılaştırma için; hiçbir yere yazdırılmaz."""
    return hashlib.sha256((deger or "").encode("utf-8")).hexdigest()


def durum(kr) -> int:
    for ad in SAGLAYICILAR:
        deger = kr.get_password(SERVIS, _alan(ad))
        print(f"{ad:<12} {'VAR' if deger else 'YOK'}")
    return 0


def guncelle(kr, ad: str, okuyucu=None) -> int:
    if okuyucu is None:
        okuyucu = getpass.getpass
    eski = kr.get_password(SERVIS, _alan(ad))
    yeni = okuyucu(f"{ad} yeni API anahtarı (görünmez): ").strip()
    if not yeni:
        print("HATA: boş anahtar; değişiklik yapılmadı", file=sys.stderr)
        return 1
    if eski and _parmak(eski) == _parmak(yeni):
        print("HATA: yeni anahtar eskiyle aynı; rotasyon yapılmadı", file=sys.stderr)
        return 1
    kr.set_password(SERVIS, _alan(ad), yeni)
    kayitli = kr.get_password(SERVIS, _alan(ad))
    if not kayitli or _parmak(kayitli) != _parmak(yeni):
        print("HATA: keyring doğrulaması başarısız", file=sys.stderr)
        return 1
    print(f"OK: {ad} anahtarı güncellendi (değer gösterilmedi)")
    return 0


def sil(kr, ad: str) -> int:
    try:
        kr.delete_password(SERVIS, _alan(ad))
    except Exception:  # kayıt yoksa da iptal sayılır
        pass
    if kr.get_password(SERVIS, _alan(ad)):
        print("HATA: keyring silme doğrulanamadı", file=sys.stderr)
        return 1
    print(f"OK: {ad} anahtarı keyring'den silindi")
    return 0


def main(argv: list[str] | None = None) -> int:
    ayar = argparse.ArgumentParser(description=__doc__)
    secenek = ayar.add_mutually_exclusive_group(required=True)
    secenek.add_argument("--durum", action="store_true",
                         help="5 sağlayıcının keyring'de var/yok durumunu yazdır")
    secenek.add_argument("--guncelle", choices=SAGLAYICILAR,
                         help="sağlayıcının yeni anahtarını getpass ile alıp keyring'e yaz")
    secenek.add_argument("--sil", choices=SAGLAYICILAR,
                         help="iptal edilmiş anahtarı keyring'den kaldır")
    args = ayar.parse_args(argv)
    try:
        import keyring
    except ImportError:
        print("HATA: keyring paketi yok — .venv/bin/python ile koşun", file=sys.stderr)
        return 1
    if args.durum:
        return durum(keyring)
    if args.guncelle:
        return guncelle(keyring, args.guncelle)
    return sil(keyring, args.sil)


if __name__ == "__main__":
    raise SystemExit(main())
