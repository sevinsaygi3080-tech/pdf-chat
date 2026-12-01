"""Okuma konumu + yer imleri (2026-11-09, aday 6).

Her belge için son okuma sayfası ve kullanıcının yer imleri taşınabilir
veri altında saklanır: data/user/okuma/. Konum dosyası konum-<ad>.json,
yer imleri imler-<ad>.json; yazımlar tmp+os.replace ile atomiktir, bozuk
JSON okumada sessizce boş döner. Kayıt {'sayfa': int≥1, ...} biçimindedir;
belge adı dosya-adı güvenli hale getirilerek anahtarlanır.
"""
import json
import logging
import os
import re
from datetime import datetime
from pathlib import Path

log = logging.getLogger("pdfchat")  # aday-66 (dr9-S1)

_KLASOR = "okuma"
_ETIKET_UZUNLUK = 120
_YER_IMI_LIMIT = 200


def _guvenli_ad(belge_adi: str) -> str:
    """Belge adı → güvenli dosya anahtarı.

    NOT (aday-61 G4): kural BİLİNÇLİ farklıdır — tam-ad-bazlı, 80-karakter
    (nokta/boşluk korunur); pdfchat_notlar stem-bazlı 60 kullanır. Disk-
    anahtarları farklı depoların; kuralları tekilleştirmek mevcut konum/im
    dosyalarını yetim bırakır — değiştirmeyin.
    """
    ad = re.sub(r"[^\w\-. ]+", "_", str(belge_adi or "").strip())[:80]
    return ad or "belge"


def _klasor(data_dir) -> Path:
    yol = Path(data_dir) / _KLASOR
    yol.mkdir(parents=True, exist_ok=True)
    return yol


def _klasor_oku(data_dir) -> Path:
    """aday-60 (O9): okuma-yolu — mkdir YOK; salt-okunur veri dizininde
    okuma PermissionError ile çökmez (eksik dizin → okumalar boş-döner)."""
    return Path(data_dir) / _KLASOR


def _yaz_atomik(yol: Path, veri) -> None:
    tmp = yol.with_name(yol.name + ".tmp")
    tmp.write_text(json.dumps(veri, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    os.replace(tmp, yol)


def _oku_json(yol: Path):
    try:
        return json.loads(yol.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None  # kayıt-olmayabilir (normal); sessiz
    except (OSError, ValueError) as exc:
        # aday-66 (dr9-S1): bozuk-JSON ile dosya-yok ayırt edilir.
        log.warning("Okuma-kayıt dosyası okunamadı (%s): %s", yol.name, exc)
        return None


def konum_yaz(data_dir, belge_adi: str, sayfa: int) -> dict:
    """Son okuma sayfasını yazar; kaydı döndürür (sayfa ≥ 1'e sabitlenir)."""
    kayit = {"sayfa": max(1, int(sayfa or 1)),
             "ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    _yaz_atomik(_klasor(data_dir) / f"konum-{_guvenli_ad(belge_adi)}.json",
                kayit)
    return kayit


def konum_oku(data_dir, belge_adi: str):
    veri = _oku_json(_klasor_oku(data_dir) / f"konum-{_guvenli_ad(belge_adi)}.json")
    if isinstance(veri, dict) and isinstance(veri.get("sayfa"), int):
        return veri
    return None


def konum_sil(data_dir, belge_adi: str) -> bool:
    yol = _klasor_oku(data_dir) / f"konum-{_guvenli_ad(belge_adi)}.json"
    try:
        yol.unlink()
        return True
    except OSError:
        return False


def tum_konumlar(data_dir) -> dict:
    """{belge_adi: kayıt} — dosya adından geri çözümleme '_' kaybı içerir;
    kayıt içine 'belge' alanını yazmadığımız için bu fonksiyon yalnız
    güvenli-ad anahtarıyla döner (liste amaçlı)."""
    sonuc = {}
    try:
        for p in sorted(_klasor_oku(data_dir).glob("konum-*.json")):
            veri = _oku_json(p)
            if isinstance(veri, dict):
                sonuc[p.name[len("konum-"):-len(".json")]] = veri
    except OSError as exc:
        # aday-66 (dr9-S1): eksik-liste ile okuma-başarısızlığı karışmasın.
        log.warning("Okuma-konum listesi okunamadı: %s", exc)
    return sonuc


def yer_imi_ekle(data_dir, belge_adi: str, sayfa: int, etiket: str = "") -> dict:
    """Yer imi ekler (en eski silinerek limit korunur); kaydı döndürür."""
    etiket = " ".join(str(etiket or "").split())[:_ETIKET_UZUNLUK]
    sayfa = max(1, int(sayfa or 1))
    imler = yer_imleri_oku(data_dir, belge_adi)
    kayit = {
        "id": f"im{datetime.now().strftime('%Y%m%d%H%M%S%f')[-10:]}",
        "sayfa": sayfa,
        "etiket": etiket or f"s.{sayfa}",
        "ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    imler.append(kayit)
    if len(imler) > _YER_IMI_LIMIT:
        imler = imler[-_YER_IMI_LIMIT:]
    _yaz_atomik(_klasor(data_dir) / f"imler-{_guvenli_ad(belge_adi)}.json",
                imler)
    return kayit


def yer_imleri_oku(data_dir, belge_adi: str) -> list:
    veri = _oku_json(_klasor_oku(data_dir) / f"imler-{_guvenli_ad(belge_adi)}.json")
    if isinstance(veri, list):
        return [im for im in veri
                if isinstance(im, dict) and isinstance(im.get("sayfa"), int)]
    return []


def yer_imi_sil(data_dir, belge_adi: str, im_id: str) -> bool:
    imler = yer_imleri_oku(data_dir, belge_adi)
    kalan = [im for im in imler if im.get("id") != im_id]
    if len(kalan) == len(imler):
        return False
    _yaz_atomik(_klasor(data_dir) / f"imler-{_guvenli_ad(belge_adi)}.json",
                kalan)
    return True


def yer_imi_duzenle(data_dir, belge_adi: str, im_id: str,
                    yeni_sayfa: int) -> dict | None:
    """aday-70: yer iminin sayfasını düzeltir; kaydı döndürür (yoksa None).

    İm yanlış sayfaya atlanmışsa (aday-70 öncesi kayıtlar) kullanıcı listede
    sayfayı düzeltip 'Git' ile kaydedebilsin diye eklendi; etiket/ts korunur.
    """
    imler = yer_imleri_oku(data_dir, belge_adi)
    for im in imler:
        if im.get("id") == im_id:
            im["sayfa"] = max(1, int(yeni_sayfa or 1))
            _yaz_atomik(_klasor(data_dir) / f"imler-{_guvenli_ad(belge_adi)}.json",
                        imler)
            return dict(im)
    return None


def yer_imleri_temizle(data_dir, belge_adi: str) -> int:
    imler = yer_imleri_oku(data_dir, belge_adi)
    _yaz_atomik(_klasor(data_dir) / f"imler-{_guvenli_ad(belge_adi)}.json", [])
    return len(imler)


def im_listesi_metni(belge_adi: str, imler: list) -> str:
    """Sohbet bildirisi için satır satır okunur liste."""
    satirlar = [f"❖ {belge_adi} — {len(imler)} yer imi:"]
    for im in imler:
        satirlar.append(f"  • s.{im.get('sayfa')} — {im.get('etiket') or ''}".rstrip())
    return "\n".join(satirlar)
