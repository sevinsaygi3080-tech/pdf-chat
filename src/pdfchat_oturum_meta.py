"""Oturum başlığı ve etiket yardımcıları.

Başlık ve etiketler PDF oturum dosyasının `_meta` bölümünde
`session_titles` ve `session_tags` eşlemeleriyle saklanır. Ağ kullanılmaz;
girdiler normalize edilir ve aynı etiket tekrarı ayıklanır.
"""
from __future__ import annotations

import re
from typing import Any

try:
    from merged_auxiliary_modules import tr_lower
except ImportError:  # pragma: no cover - tek başına import
    def tr_lower(deger: str) -> str:
        return (deger or "").replace("\u0130", "i").replace("I", "\u0131").lower()


BASLIK_UZUNLUGU = 120
ETIKET_UZUNLUGU = 32
ETIKET_SINIRI = 12


def baslik_normalize(deger: Any) -> str:
    if not isinstance(deger, str):
        return ""
    return " ".join(deger.split())[:BASLIK_UZUNLUGU]


def etiketleri_ayristir(ham: Any) -> list[str]:
    if isinstance(ham, str):
        parcalar = re.split(r"[,;\n]+", ham)
    elif isinstance(ham, (list, tuple)):
        parcalar = list(ham)
    else:
        return []
    sonuc: list[str] = []
    gorulen: set[str] = set()
    for parca in parcalar:
        if not isinstance(parca, str):
            continue
        etiket = baslik_normalize(parca)[:ETIKET_UZUNLUGU]
        if not etiket:
            continue
        anahtar = tr_lower(etiket)
        if anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        sonuc.append(etiket)
        if len(sonuc) >= ETIKET_SINIRI:
            break
    return sonuc


def _meta(data: dict[str, Any], olustur: bool = False) -> dict[str, Any] | None:
    meta = data.get("_meta")
    if isinstance(meta, dict):
        return meta
    if olustur:
        meta = {}
        data["_meta"] = meta
        return meta
    return None


def oturum_basligi_oku(data: dict[str, Any], session_key: str) -> str:
    meta = _meta(data)
    basliklar = meta.get("session_titles") if meta else None
    if not isinstance(basliklar, dict):
        return ""
    return baslik_normalize(basliklar.get(session_key))


def oturum_etiketleri_oku(data: dict[str, Any], session_key: str) -> list[str]:
    meta = _meta(data)
    etiketler = meta.get("session_tags") if meta else None
    if not isinstance(etiketler, dict):
        return []
    return etiketleri_ayristir(etiketler.get(session_key))


def oturum_meta_guncelle(data: dict[str, Any], session_key: str, *,
                         baslik: Any = None, etiketler: Any = None) -> None:
    meta = _meta(data, olustur=True)
    if baslik is not None:
        basliklar = meta.get("session_titles")
        if not isinstance(basliklar, dict):
            basliklar = {}
        basliklar[session_key] = baslik_normalize(baslik)
        meta["session_titles"] = basliklar
    if etiketler is not None:
        etiketler_haritasi = meta.get("session_tags")
        if not isinstance(etiketler_haritasi, dict):
            etiketler_haritasi = {}
        etiketler_haritasi[session_key] = etiketleri_ayristir(etiketler)
        meta["session_tags"] = etiketler_haritasi


def oturum_meta_sil(data: dict[str, Any], session_key: str) -> None:
    meta = _meta(data)
    if meta is None:
        return
    for alan in ("session_titles", "session_tags"):
        harita = meta.get(alan)
        if isinstance(harita, dict):
            harita.pop(session_key, None)
            if not harita:
                meta.pop(alan, None)


def _meta_haritasi(meta: Any, alan: str) -> dict[str, Any]:
    ham = meta.get(alan) if isinstance(meta, dict) else None
    if not isinstance(ham, dict):
        return {}
    return {k: v for k, v in ham.items() if isinstance(k, str)}


def oturum_meta_birlestir(
    disk_meta: Any, gelen_meta: Any,
    gecerli_anahtarlar: set[str] | None = None,
) -> tuple[dict[str, str], dict[str, list[str]]]:
    disk_bas = _meta_haritasi(disk_meta, "session_titles")
    gelen_bas = _meta_haritasi(gelen_meta, "session_titles")
    disk_tag = _meta_haritasi(disk_meta, "session_tags")
    gelen_tag = _meta_haritasi(gelen_meta, "session_tags")
    basliklar: dict[str, str] = {}
    for anahtar in disk_bas.keys() | gelen_bas.keys():
        if gecerli_anahtarlar is not None and anahtar not in gecerli_anahtarlar:
            continue
        deger = disk_bas[anahtar] if anahtar in disk_bas else gelen_bas[anahtar]
        if isinstance(deger, str):
            basliklar[anahtar] = baslik_normalize(deger)
    etiketler: dict[str, list[str]] = {}
    for anahtar in disk_tag.keys() | gelen_tag.keys():
        if gecerli_anahtarlar is not None and anahtar not in gecerli_anahtarlar:
            continue
        if anahtar in disk_tag:
            mevcut = etiketleri_ayristir(disk_tag[anahtar])
            # Boş liste açıkça temizlendi demektir; yedekten geri doldurulmaz.
            if mevcut:
                for etiket in etiketleri_ayristir(gelen_tag.get(anahtar)):
                    if (tr_lower(etiket)
                            not in {tr_lower(e) for e in mevcut}):
                        mevcut.append(etiket)
        else:
            mevcut = etiketleri_ayristir(gelen_tag[anahtar])
        etiketler[anahtar] = mevcut[:ETIKET_SINIRI]
    return basliklar, etiketler
