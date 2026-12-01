"""Kullanıcı terim sözlüğü (aday 8, 2026-11-09).

Çeviride kullanıcı kararlarının korunması: "terim ekle: Gestell = konumlandırma"
gibi kayıtlar `data/user/terimler.json` altında saklanır (☁ Yedek kapsamı,
taşınabilir data kuralı). Çeviri işçileri çıktı tarafında uygular: kaynak
metinde terim geçiyorsa ve çeviri çıktısında da (genellikle çevrilmemiş
olarak) geçiyorsa, çıktıdaki geçişler kullanıcının karşılığıyla değiştirilir.
Kaynakta terim yoksa dokunulmaz — yanlış pozitif korunur.

Eşleme Türkçe büyük/küçük harf duyarsızdır (İ/i, I/ı tr_lower kuralıyla) ve
sözcük sınırıyla çalışır. Değiştirme `re.subn` yerine lambda ile yapılır;
karşılıktaki ters bölü dizileri desen-geri-başvurusu sanılmaz.

Kurallar: terim/karşılık ≤60 karakter (girintiler tek boşluğa iner),
sözlük ≤500 kayıt (fazlasında en eski silinir), yazım `.tmp` + `os.replace`
ile atomiktir, bozuk JSON sessizce boş sözlük sayılır.
"""
from __future__ import annotations

import functools
import json
import logging
import os
import re
from datetime import datetime
from pathlib import Path

log = logging.getLogger("pdfchat")

_DOSYA_ADI = "terimler.json"
_DEGER_UST_SINIR = 60
_SOZLUK_UST_SINIR = 500


def _dosya(data_dir) -> Path:
    return Path(data_dir) / _DOSYA_ADI


def tr_kucult(metin: str) -> str:
    """Türkçe-safe küçültme (İ→i, I→ı); çıktı tr_lower ile birebir aynıdır."""
    return (metin or "").replace("İ", "i").replace("I", "ı").lower().replace(
        "i\u0307", "i")


def _guvenli_deger(deger, limit: int = _DEGER_UST_SINIR) -> str:
    """Girintileri tek boşluğa indirir ve sınırı aşan kısmı keser."""
    return " ".join(str(deger or "").split())[:limit]


def _atomik_yaz(yol: Path, metin: str) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    tmp = yol.with_name(yol.name + ".tmp")
    tmp.write_text(metin, encoding="utf-8")
    os.replace(tmp, yol)


def _ham_oku(data_dir) -> dict:
    try:
        veri = json.loads(_dosya(data_dir).read_text(encoding="utf-8"))
        if isinstance(veri, dict):
            return veri
    except (OSError, ValueError):
        log.debug("Terim sözlüğü okunamadı", exc_info=True)
    return {}


def terimler_oku(data_dir) -> dict[str, str]:
    """Sözlüğü döndürür: {terim(tr-küçük) → karşılık}. Bozuk/eksik → {}."""
    sonuc = {}
    for k, v in _ham_oku(data_dir).items():
        karsilik = v[1] if isinstance(v, (list, tuple)) and len(v) == 2 else v
        if str(k).strip() and str(karsilik).strip():
            sonuc[str(k)] = str(karsilik)
    return sonuc


def terimler_oku_cift(data_dir) -> dict[str, tuple[str, str]]:
    """{anahtar → (orijinal terim, karşılık)} — gösterim orijinal büyüklükle."""
    sonuc = {}
    for k, v in _ham_oku(data_dir).items():
        if isinstance(v, (list, tuple)) and len(v) == 2:
            if str(k).strip() and str(v[0]).strip() and str(v[1]).strip():
                sonuc[str(k)] = (str(v[0]), str(v[1]))
        elif str(k).strip() and str(v).strip():
            sonuc[str(k)] = (str(k), str(v))
    return sonuc


def terim_ekle(data_dir, terim: str, karsilik: str) -> dict:
    """Terim ekler/günceller; kayıt döner. Boş değer ValueError."""
    terim = _guvenli_deger(terim)
    karsilik = _guvenli_deger(karsilik)
    if not terim or not karsilik:
        raise ValueError("Terim ve karşılık boş olamaz")
    sozluk = _ham_oku(data_dir)
    anahtar = tr_kucult(terim)
    sozluk.pop(anahtar, None)
    while len(sozluk) >= _SOZLUK_UST_SINIR:
        sozluk.pop(next(iter(sozluk)))
    # değer çifttir: [orijinal terim (gösterim), karşılık]
    sozluk[anahtar] = [terim, karsilik]
    _atomik_yaz(_dosya(data_dir),
                json.dumps(sozluk, ensure_ascii=False, indent=1))
    return {"terim": terim, "karsilik": karsilik, "adet": len(sozluk),
            "ts": datetime.now().strftime("%Y-%m-%d %H:%M")}


def terim_sil(data_dir, terim: str) -> bool:
    """Tek terimi siler; varsa True."""
    sozluk = _ham_oku(data_dir)
    anahtar = tr_kucult(_guvenli_deger(terim))
    if anahtar not in sozluk:
        return False
    del sozluk[anahtar]
    _atomik_yaz(_dosya(data_dir),
                json.dumps(sozluk, ensure_ascii=False, indent=1))
    return True


def terimleri_temizle(data_dir) -> int:
    """Tüm sözlüğü siler; silinen kayıt sayısını döndürür."""
    sozluk = _ham_oku(data_dir)
    if sozluk:
        _atomik_yaz(_dosya(data_dir), "{}")
    return len(sozluk)


@functools.lru_cache(maxsize=4096)
def _tr_duyarsiz_parca(karakter: str) -> str:
    """Tek karakterin büyük/küçük-harf-duyarsız regex parçası (tr kuralıyla).

    'ı'→[ıI], 'i'→[iİ] (Python'un 'i'.upper()='I' karışıklığına düşmeden),
    diğer harfler [cC], harf dışı düz kaçış.
    """
    if karakter == "ı":
        return "[ıI]"
    if karakter == "i":
        return "[iİ]"
    if karakter.isalpha():
        buyuk = karakter.upper()
        if len(buyuk) == 1 and tr_kucult(buyuk) == karakter:
            return "[" + re.escape(karakter) + re.escape(buyuk) + "]"
        return re.escape(karakter)
    return re.escape(karakter)


def _tr_duyarsiz_desen(terim: str) -> str:
    return "".join(_tr_duyarsiz_parca(ch) for ch in terim)


def terim_uygula(kaynak_metin: str, hedef_metin: str,
                 sozluk: dict[str, str]) -> tuple[str, int]:
    """Çıktı metnindeki terim geçişlerini karşılıkla değiştirir.

    Koşul: terim kaynak metinde de (Türkçe duyarsız, sözcük sınırıyla)
    geçmeli. Dönüş:
    (yeni_metin, değiştirilen geçiş sayısı). Kaynak-koşulu sözlüğü boşsa
    (0, "") yolu hızlıdır.
    """
    if not hedef_metin or not sozluk:
        return hedef_metin or "", 0
    kaynak_t = tr_kucult(kaynak_metin or "")
    sonuc = hedef_metin
    toplam = 0
    for anahtar, karsilik in sozluk.items():
        # aday-48: kaynak-tarafı da sözcük-sınırlı — terim kaynatta yalnız
        # daha uzun bir sözcüğün parçasıysa ('Gestellen' ⊃ 'Gestell')
        # hedefteki bağımsız geçiş değişmez. kaynak_t tr_kucult'lanmış
        # olduğundan düz re.escape yeterli; \w Unicode-aware → Türkçe harf
        # sınırları da sözcük-sayılır (hedef-tarafıyla aynı kural).
        kaynak_desen = re.compile(rf"(?<!\w){re.escape(anahtar)}(?!\w)")
        if not kaynak_desen.search(kaynak_t):
            continue
        desen = re.compile(rf"(?<!\w){_tr_duyarsiz_desen(anahtar)}(?!\w)")
        sonuc, adet = desen.subn(lambda _m: karsilik, sonuc)
        toplam += adet
    return sonuc, toplam


def terim_listesi_metni(sozluk, en_fazla: int = 50) -> str:
    """Sohbette gösterim: başlık + '• terim = karşılık' satırları.

    sozluk ya {anahtar: karşılık} ya {anahtar: (orijinal, karşılık)}
    olabilir; orijinal varsa gösterim onunla yapılır.
    """
    if not sozluk:
        return ("❖ Terim sözlüğü boş. Eklemek için şunu yazın:\n"
                "terim ekle: <terim> = <karşılık>")
    ciftler = []
    for anahtar, deger in sozluk.items():
        if isinstance(deger, (list, tuple)) and len(deger) == 2:
            ciftler.append((str(deger[0]), str(deger[1])))
        else:
            ciftler.append((str(anahtar), str(deger)))
    satirlar = [f"❖ Terim sözlüğü ({len(ciftler)} terim):"]
    for i, (terim, karsilik) in enumerate(ciftler):
        if i >= en_fazla:
            satirlar.append(f"… ve {len(ciftler) - en_fazla} terim daha")
            break
        satirlar.append(f"• {terim} = {karsilik}")
    return "\n".join(satirlar)
