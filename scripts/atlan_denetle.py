#!/usr/bin/env python3
"""Atlanan testleri nedenine göre grupla; ana modül eksikse kapıyı kırmızı yap.

Kullanım:
    atlan_denetle.py rapor.xml [--beklenen fastembed,bm25s,...] [--buyuk SAYER]
    atlan_denetle.py --kendini-dene

Çıktı: her atlama nedeni için sayı + örnek test adı. Ana modül adlarından
biri JUnit'taki atlama mesajlarında geçiyorsa çıkış kodu 1 olur.
Büyük grup (SAYER üstü) da uyarı olarak basılır ama kapıyı kırmaz.
"""
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict

ANAHTAR_VARSAYILAN = ("fastembed", "bm25s", "rank_bm25", "pypdfium2", "pymupdf")

_IMPORT_IADE = re.compile(r"(?:could not import|no module named) ['\"]([^'\"]+)['\"]", re.I)


def _ana_modul_eslesmesi(neden, anahtarlar):
    """Mesaj gerçek bir modül import eksikliği mi?

    Yalnız ``could not import 'x'`` / ``No module named 'x'`` kalıbı sayılır;
    modül adı tam ad ya da ``x.`` alt modülü olmalı. Böylece
    ``pymupdf4llm`` sürüm uyumsuzluğu (``pymupdf`` alt dizesi geçse de)
    ve FastEmbed model-yolu atlamaları yanlış kırmızı yapmaz.
    """
    anahtarlar = {a.lower() for a in anahtarlar}
    for modul in _IMPORT_IADE.findall(neden or ""):
        modul_k = modul.lower()
        if any(modul_k == a or modul_k.startswith(a + ".") for a in anahtarlar):
            return True
    return False


def _atlamalari_oku(yol):
    """JUnit XML'den (neden, test_adı) çiftlerini oku."""
    agac = ET.parse(yol)
    liste = []
    for tc in agac.iter("testcase"):
        sk = tc.find("skipped")
        if sk is None:
            continue
        ad = f"{tc.get('classname', '')}::{tc.get('name', '')}"
        liste.append(((sk.get("message") or "").strip(), ad))
    return liste


def grupla(atlamalar):
    """Neden → (sayı, ilk örnekler) sözlüğü."""
    sayac = Counter(neden for neden, _ in atlamalar)
    ornekler = defaultdict(list)
    for neden, ad in atlamalar:
        if len(ornekler[neden]) < 3:
            ornekler[neden].append(ad)
    return sayac, ornekler


def raporla(sayac, ornekler, anahtarlar, buyuk_esik=200):
    """Metni üretir ve (kırmızı_mı, satırlar) döndürür."""
    satirlar = [f"ATLAMALAR: toplam {sum(sayac.values())} test, {len(sayac)} neden grubu"]
    kirmizi = False
    for neden, sayi in sayac.most_common():
        satirlar.append(f"  {sayi:5d}  {neden or '(neden yok)'}")
        for ad in ornekler[neden]:
            satirlar.append(f"         örn: {ad}")
        if sayi > buyuk_esik:
            satirlar.append("         NOT: büyük grup — atlanan testler koşu kapsamını küçültür")
        if _ana_modul_eslesmesi(neden, anahtarlar):
            satirlar.append(f"         KIRMIZI: ana modül atlaması ({neden})")
            kirmizi = True
    return kirmizi, satirlar


def kendimi_dene():
    """Kendi kendini küçük sahte veriyle sınar."""
    sahte = [
        ("could not import 'fastembed': No module named 'fastembed'", "t::a"),
        ("could not import 'fastembed': No module named 'fastembed'", "t::b"),
        ("X11 gerekli", "t::c"),
        ("X11 gerekli", "t::d"),
        ("X11 gerekli", "t::e"),
    ]
    sayac, ornekler = grupla(sahte)
    kirmizi, satirlar = raporla(sayac, ornekler, ANAHTAR_VARSAYILAN)
    assert kirmizi, "fastembed grubu kırmızıyı tetiklemeliydi"
    assert any("toplam 5" in s for s in satirlar)
    assert any("KIRMIZI" in s for s in satirlar)
    # Anahtar grup yoksa yeşil olmalı.
    kirmizi2, _ = raporla(sayac, ornekler, ("yok_boyle_modul",))
    assert not kirmizi2
    # Alt dize eşleşmesi kırmızı yapmaz: pymupdf4llm uyumsuzluğu ve
    # FastEmbed model-yolu atlamaları modül eksikliği değildir.
    yanlis = [
        ("could not import 'pymupdf4llm': Requires PyMuPDF VERSION='2.1'", "t::f"),
        ("FastEmbed modeli bu ortamda çevrimdışı açılamadı", "t::g"),
        ("Gömülü model yolu yok (PDFCHAT_TEST_FASTEMBED)", "t::h"),
    ]
    sayac3, ornekler3 = grupla(yanlis)
    kirmizi3, satirlar3 = raporla(sayac3, ornekler3, ANAHTAR_VARSAYILAN)
    assert not kirmizi3, "model/sürüm atlamaları kırmızıyı tetiklememeliydi"
    assert not any("KIRMIZI" in s for s in satirlar3)
    print("kendini-dene OK")
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--kendini-dene" in argv:
        return kendimi_dene()
    if not argv:
        print("kullanım: atlan_denetle.py rapor.xml [--beklenen m1,m2]", file=sys.stderr)
        return 2
    yol = argv[0]
    anahtarlar = ANAHTAR_VARSAYILAN
    buyuk_esik = 200
    i = 1
    while i < len(argv):
        if argv[i] == "--beklenen" and i + 1 < len(argv):
            anahtarlar = tuple(x.strip() for x in argv[i + 1].split(",") if x.strip())
            i += 2
        elif argv[i] == "--buyuk" and i + 1 < len(argv):
            buyuk_esik = int(argv[i + 1])
            i += 2
        else:
            i += 1
    try:
        atlamalar = _atlamalari_oku(yol)
    except (OSError, ET.ParseError) as e:
        print(f"ATLAMALAR: rapor okunamadı ({yol}): {e}", file=sys.stderr)
        return 2
    sayac, ornekler = grupla(atlamalar)
    kirmizi, satirlar = raporla(sayac, ornekler, anahtarlar, buyuk_esik)
    for s in satirlar:
        print(s)
    return 1 if kirmizi else 0


if __name__ == "__main__":
    sys.exit(main())
