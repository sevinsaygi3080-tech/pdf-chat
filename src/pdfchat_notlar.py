"""Belge notları ve vurgulama (2026-11-09 E).

Kullanıcı isteği: görüntüleyicide metin seçip vurgulama/not alma; notlar
belge+sayfa bağlı kalıcıdır (taşınabilir veri kuralı: data/user/notlar/).
Sohbet komutları: "notlarımı göster", "3. sayfadaki notlarım",
"not ekle: …", "notlarımı temizle", "notlarımı <dil>e çevir".

Kurallar:
- Depolama tek doğruluk: belge başına tek JSON (kalıcı içerik kimliği;
  eski ad-bazlı dosyalar ilk okumada taşınır). Yazmalar atomiktir
  (tmp + os.replace) ve yalnız ana iş parçacığından yapılır.
- Vurgulama tkinterweb find_text (arama) mekanizmasıyla yapılır: not
  parçacıkları tek birleştirilmiş regex olarak aramaya eklenir; böylece
  kullanıcının kendi araması not vurgularını silmez.
- API anahtarı/kişisel veri dışa aktarılmaz; notlar tamamen yereldir.
"""
from __future__ import annotations

import json
import os
import re
import uuid
from datetime import datetime
from pathlib import Path

NOT_RENK = "#FFE066"          # sarı vurgu (arama vurgusuyla aynı aile)
_PARCA_UZUNLUK = 200          # regex deseninde parçacık başına üst sınır


def notlar_klasoru(data_dir) -> Path:
    return Path(data_dir) / "notlar"


def _guvenli_ad(doc_adi: str) -> str:
    """Belge adı → güvenli dosya gövdesi (belge_cevirileri kuralıyla aynı).

    NOT (aday-61 G4): kural BİLİNÇLİ farklıdır — stem-bazlı, 60-karakter;
    pdfchat_okuma tam-ad-bazlı 80-karakter kullanır. Disk-anahtarları farklı
    depoların; kuralları tekilleştirmek mevcut veri dosyalarını yetim
    bırakır — değiştirmeyin.
    """
    return re.sub(r"[^\w\-]+", "_", Path(doc_adi).stem)[:60] or "belge"


def _guvenli_anahtar(kimlik: str) -> str:
    return re.sub(r"[^\w\-]+", "_", str(kimlik))[:80] or "belge"


def _eski_dosya(data_dir, doc_adi: str) -> Path:
    return notlar_klasoru(data_dir) / f"{_guvenli_ad(doc_adi)}.json"


def not_dosyasi(data_dir, doc_adi: str, *, kimlik: str | None = None) -> Path:
    if kimlik:
        return notlar_klasoru(data_dir) / f"{_guvenli_anahtar(kimlik)}.json"
    return _eski_dosya(data_dir, doc_adi)


def _veri_oku(yol: Path) -> dict | None:
    if not yol.is_file():
        return None
    try:
        veri = json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return veri if isinstance(veri, dict) else None


def _dosyadan_oku(yol: Path) -> list:
    veri = _veri_oku(yol)
    if not veri:
        return []
    notlar = veri.get("notlar", [])
    return notlar if isinstance(notlar, list) else []


def notlari_oku(data_dir, doc_adi: str, *, kimlik: str | None = None) -> list:
    """Belgenin notları; dosya yoksa/bozuksa boş liste (asla patlamaz)."""
    if kimlik:
        yol = not_dosyasi(data_dir, doc_adi, kimlik=kimlik)
        if yol.is_file():
            return _dosyadan_oku(yol)
        eski = _eski_dosya(data_dir, doc_adi)
        if not eski.is_file():
            return []
        notlar = _dosyadan_oku(eski)
        try:
            _yaz(data_dir, doc_adi, notlar, kimlik=kimlik)
            if eski != yol:
                eski.unlink(missing_ok=True)
        except OSError:
            pass  # yazım/silme başarısız olsa da notlar zaten okundu ve dönüyor (göç kaybı yok)
        return notlar
    yol = _eski_dosya(data_dir, doc_adi)
    if yol.is_file():
        return _dosyadan_oku(yol)
    # Eski çağrı uyumluluğu: kimlikli dosyada aynı görünen adı ara.
    for kayit in tum_notlar(data_dir):
        if Path(kayit["doc"]).name == Path(doc_adi).name:
            return kayit["notlar"]
    return []


def _yaz(data_dir, doc_adi: str, notlar: list, *, kimlik: str | None = None) -> None:
    klasor = notlar_klasoru(data_dir)
    klasor.mkdir(parents=True, exist_ok=True)
    yol = not_dosyasi(data_dir, doc_adi, kimlik=kimlik)
    veri = {
        "doc": Path(doc_adi).name,
        "guncelleme": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "notlar": notlar,
    }
    if kimlik:
        veri["kimlik"] = kimlik
    tmp = yol.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(veri, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    os.replace(tmp, yol)


def not_ekle(data_dir, doc_adi: str, sayfa: int, metin: str,
             not_metni: str = "", renk: str = NOT_RENK, *,
             kimlik: str | None = None) -> dict:
    """Yeni not; metin/not boşaltılır-budanır, sayfa en az 1'e çekilir."""
    kayit = {
        "id": uuid.uuid4().hex[:8],
        "sayfa": max(1, int(sayfa or 1)),
        "metin": " ".join((metin or "").split())[:500],
        "not": " ".join((not_metni or "").split())[:500],
        "renk": renk or NOT_RENK,
        "ts": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    notlar = notlari_oku(data_dir, doc_adi, kimlik=kimlik)
    notlar.append(kayit)
    _yaz(data_dir, doc_adi, notlar, kimlik=kimlik)
    return kayit


def not_sil(data_dir, doc_adi: str, not_id: str, *, kimlik: str | None = None) -> bool:
    notlar = notlari_oku(data_dir, doc_adi, kimlik=kimlik)
    kalan = [n for n in notlar if n.get("id") != not_id]
    if len(kalan) == len(notlar):
        return False
    _yaz(data_dir, doc_adi, kalan, kimlik=kimlik)
    return True


def notlari_geri_yukle(data_dir, doc_adi: str, kayitlar: list, *,
                       kimlik: str | None = None) -> int:
    """Silinen not kayıtlarını geri ekler; aynı kimlik zaten varsa atlar."""
    notlar = notlari_oku(data_dir, doc_adi, kimlik=kimlik)
    var = {str(n.get("id")) for n in notlar if isinstance(n, dict)}
    eklenen = []
    for kayit in kayitlar or ():
        if not isinstance(kayit, dict):
            continue
        not_id = str(kayit.get("id") or "")
        if not not_id or not_id in var:
            continue
        kopya = dict(kayit)
        kopya["sayfa"] = max(1, int(kopya.get("sayfa") or 1))
        notlar.append(kopya)
        var.add(not_id)
        eklenen.append(kopya)
    if eklenen:
        _yaz(data_dir, doc_adi, notlar, kimlik=kimlik)
    return len(eklenen)


def not_guncelle(data_dir, doc_adi: str, not_id: str, *, sayfa: int | None = None,
                 metin: str | None = None, not_metni: str | None = None,
                 kimlik: str | None = None) -> bool:
    """Var olan notu düzenler; not bulunamazsa False döner."""
    notlar = notlari_oku(data_dir, doc_adi, kimlik=kimlik)
    bulundu = False
    for n in notlar:
        if n.get("id") != not_id:
            continue
        if sayfa is not None:
            n["sayfa"] = max(1, int(sayfa or 1))
        if metin is not None:
            n["metin"] = " ".join((metin or "").split())[:500]
        if not_metni is not None:
            n["not"] = " ".join((not_metni or "").split())[:500]
        n["ts"] = datetime.now().strftime("%Y-%m-%d %H:%M")
        bulundu = True
        break
    if not bulundu:
        return False
    _yaz(data_dir, doc_adi, notlar, kimlik=kimlik)
    return True


def notlari_temizle(data_dir, doc_adi: str, *, kimlik: str | None = None) -> int:
    """Belgenin tüm notlarını siler; silinen adedi döndürür."""
    notlar = notlari_oku(data_dir, doc_adi, kimlik=kimlik)
    if notlar:
        _yaz(data_dir, doc_adi, [], kimlik=kimlik)
    return len(notlar)


def tum_notlar(data_dir) -> list[dict]:
    """data/user/notlar altındaki TÜM belgelerin notları.

    Her kayıt: {"kimlik": ..., "doc": ..., "notlar": [...]}. Aynı adlı
    farklı belgeler kimlikleriyle ayrı kayıt olarak döner; biri diğerinin
    üzerine yazılmaz.
    """
    klasor = notlar_klasoru(data_dir)
    sonuc: list[dict] = []
    if not klasor.is_dir():
        return sonuc
    for yol in sorted(klasor.glob("*.json")):
        veri = _veri_oku(yol)
        if not veri:
            continue
        doc = str(veri.get("doc") or yol.stem)
        notlar = veri.get("notlar", [])
        if isinstance(notlar, list) and notlar:
            sonuc.append({
                "kimlik": str(veri.get("kimlik") or ""),
                "doc": doc,
                "notlar": notlar,
            })
    return sonuc


def not_vurgu_kalibi(notlar: list) -> str | None:
    """Not parçacıklarından tek birleşik find_text regex'i (| ile).

    Boş/çok kısa (2 krakter altı) parçacıklar atlanır; parçacık başına
    üst sınır _PARCA_UZUNLUK. Not yoksa None — aramaya eklenmez.
    """
    parcalar = []
    for n in notlar or ():
        metin = str(n.get("metin") or "").strip()
        if len(metin) < 2:
            continue
        parcalar.append(re.escape(metin[:_PARCA_UZUNLUK]))
    return "|".join(parcalar) if parcalar else None


def not_ozeti(n: dict, uzunluk: int = 70) -> str:
    """Sohbet listesi için tek satır: [s.N] parçacık… (— not)"""
    metin = str(n.get("metin") or "")
    ozet = metin if len(metin) <= uzunluk else metin[:uzunluk - 1] + "…"
    ek = str(n.get("not") or "").strip()
    donen = f"[s.{n.get('sayfa', '?')}] {ozet}" if ozet else f"[s.{n.get('sayfa', '?')}]"
    if ek:
        donen += f" — {ek if len(ek) <= 60 else ek[:59] + '…'}"
    return donen


def not_listesi_metni(doc_adi: str, notlar: list) -> str:
    satirlar = [f"▣ {doc_adi} — {len(notlar)} not:"]
    satirlar += [f"  {i}. {not_ozeti(n)}" for i, n in enumerate(notlar, 1)]
    return "\n".join(satirlar)
