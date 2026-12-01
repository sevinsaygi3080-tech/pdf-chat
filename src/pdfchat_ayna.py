"""Pinli ikinci kaynak (Drive aynası) indirme katmanı.

2026-11-09 koşum/sandbox ölçümleri bu katmanın davranışını belirler:
- Küçük ve orta dosyalar (≈120 MB'a kadar) Drive'ın doğrudan indirme
  adresinden (drive.usercontent.google.com/download?id=…&export=download
  &confirm=t) tek akışta iner; 235 MB'lık ONNX sandbox çıkışında tam
  220 MiB'de kesilebildi ve ardışık istekler geçici kısıtlandı.
- Bu yüzden indirme: akış → kesilirse HTTP Range (206) ile kaldığı yerden
  → SHA-256 doğrulaması. Onay/oturum HTML sayfası gelirse kaynak atlanır.
- Kaynak sırası: [birincil, ayna]; her kaynağa eşit deneme hakkı.
- Her kullanım SHA-256 pinli: hangi kaynaktan inerse insin içerik
  değişemez; bozuk/kesik dosya asla kurulum geçmez.

Ağ erişimi yalnız bu modülün indirme işlevindedir; doğrulama ve kurulum
tamamen yereldir.
"""
from __future__ import annotations

import hashlib
import logging
import os
import time
from pathlib import Path

import requests
from requests.exceptions import RequestException  # yamalanamaz: testlerde requests değiştirilir

log = logging.getLogger(__name__)

_OK_BLOK = 512 * 1024
_AKIS_ZAMAN_ASIMI = (15, 120)


class AynaHata(RuntimeError):
    """Tüm kaynaklarda doğrulanmış indirme başarısız — kullanıcıya mesaj."""


def _sha_dosya(yol: Path) -> str:
    sha = hashlib.sha256()
    with open(yol, "rb") as fh:
        for blok in iter(lambda: fh.read(1024 * 1024), b""):
            sha.update(blok)
    return sha.hexdigest()


def _html_onay_sayfasi(veri: bytes) -> bool:
    """Drive bazı durumlarda ikili dosya yerine HTML onay/oturum sayfası döndürür."""
    bas = veri[:512].lstrip().lower()
    return bas.startswith(b"<") or b"<!doctype html" in bas[:64]


def pinli_indir(hedef, sha256: str, boyut: int, kaynaklar,
                progress=None, kaynak_denemesi: int = 2) -> str:
    """Doğrulanmış indirme: kaynak sırasıyla akış + Range devam + SHA-256.

    hedef: nihai dosya yolu (yanına '.part' yazılır, doğrulanınca taşınır).
    kaynaklar: [(url, …)] — ilk başarılı kaynak kazanır (örn. birincil, ayna).
    progress: opsiyonel callback(yslenen, toplam).
    Dönüş: 'yüklü' (hedef zaten doğruysa, ağa çıkmadan) / 'indirildi'.
    Hata: AynaHata (tüm kaynaklar tükendi).
    """
    hedef = Path(hedef)
    if hedef.is_file() and hedef.stat().st_size == boyut and _sha_dosya(hedef) == sha256:
        return "yüklü"
    hedef.parent.mkdir(parents=True, exist_ok=True)
    parca = hedef.with_name(hedef.name + ".part")

    son_hata = ""
    for kaynak in kaynaklar:
        if not kaynak:
            continue
        for deneme in range(1, kaynak_denemesi + 1):
            ofset = parca.stat().st_size if parca.exists() else 0
            if ofset > boyut:
                parca.unlink()
                ofset = 0
            if ofset == boyut and _sha_dosya(parca) == sha256:
                os.replace(parca, hedef)
                return "indirildi"
            try:
                basliklar = {"Range": f"bytes={ofset}-"} if ofset else {}
                with requests.get(kaynak, stream=True, timeout=_AKIS_ZAMAN_ASIMI,
                                  headers=basliklar, allow_redirects=True) as yanit:
                    yanit.raise_for_status()
                    ilk = yanit.raw.read(512, decode_content=True) if ofset == 0 else b""
                    if ilk and _html_onay_sayfasi(ilk):
                        log.info("pinli_indir: kaynak HTML onay sayfası döndürdü, atlanıyor")
                        parca.unlink(missing_ok=True)
                        raise IOError("HTML onay sayfası (ikili akış değil)")
                    durum = yanit.status_code
                    if ofset and durum == 206:
                        cr = yanit.headers.get("Content-Range", "")
                        if not cr.startswith(f"bytes {ofset}-"):
                            parca.unlink()
                            ofset = 0
                            raise IOError("beklenmeyen Content-Range; baştan")
                        mod = "ab"
                    elif durum == 200:
                        mod = "wb"  # Range yok sayıldı: güvenli baştan
                        ofset = 0
                    else:
                        raise IOError(f"HTTP {durum}")
                    yslenen = ofset
                    with open(parca, mod) as cikti:
                        if ilk:
                            cikti.write(ilk)
                            yslenen += len(ilk)
                            if progress is not None:
                                progress(yslenen, boyut)
                        while True:
                            blok = yanit.raw.read(_OK_BLOK, decode_content=True)
                            if not blok:
                                break
                            cikti.write(blok)
                            yslenen += len(blok)
                            if progress is not None:
                                progress(yslenen, boyut)
                        cikti.flush()
                        os.fsync(cikti.fileno())
                if parca.stat().st_size == boyut and _sha_dosya(parca) == sha256:
                    os.replace(parca, hedef)
                    return "indirildi"
                if parca.stat().st_size >= boyut:
                    parca.unlink()  # boyut/özet uyuşmadı: temiz başla
                son_hata = f"{parca.stat().st_size if parca.exists() else 0} bayt/kararsız akış"  # aday 20 (#3)
            except RequestException as exc:
                son_hata = type(exc).__name__
                log.debug("pinli_indir ağ hatası (%s): %s", kaynak[:60], son_hata)
            except (OSError, IOError, ValueError) as exc:
                son_hata = str(exc) or type(exc).__name__
                log.debug("pinli_indir akış hatası (%s): %s", kaynak[:60], son_hata)
            if deneme < kaynak_denemesi:
                time.sleep(min(2 * deneme, 6))
    if parca.exists() and parca.stat().st_size == 0:
        parca.unlink()
    raise AynaHata(
        f"Doğrulanmış indirme hiçbir kaynaktan tamamlanamadı (son hata: {son_hata}). "
        f"Birincil kaynak ve yedek ayna denendi; bağlantı daha sonra yeniden denenebilir."
    )
