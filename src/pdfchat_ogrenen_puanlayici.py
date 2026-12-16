"""Öğrenen cümle puanlayıcı — küçük lojistik model, tamamen yerel.

Girdi: soru + aday cümle. Çıktı: uygunluk puanı (0..1).
Model yeni cümle kurmaz; aday cümleleri sıralar. Cevap belgeden gelir.

Ölçek: öz nitelikler (kök puanı, örtüşme, tip bonusları, uzunluk,
ön sayfa). Ağırlıklar eğitim verisinden öğrenilir. Çalışma
zamanında ağ erişimi yoktur; model dosyası yerel okunur.

Eğitim çevrimdışı yapılır (scripts/egit_puanlayici.py). Model
dosyası yoksa puanlayıcı kullanılmaz; kurallı motor aynen kalır.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np

try:
    # aday-182: küçültme tek kaynaktan — çıl .lower() 'İ'yi 'i̇'ye (U+0307)
    # bölüyor, 'NEDENİYLE' yüzeyinde neden_isareti desenini kırıyordu.
    from merged_auxiliary_modules import tr_lower
except ImportError:  # tek başına çalıştırma yedeği (aday 9 formülü)
    def tr_lower(t: str) -> str:
        return (t or '').replace('İ', 'i').replace('I', 'ı').lower().replace('i̇', 'i')

# Özellik adları ağırlık dosyasıyla aynı sırada kalmalıdır.
OZELLIK_ADLARI = (
    "sapma",          # kurallı skor (pdfchat_yerel_anlam._cumle_skoru)
    "ortusme",        # kök örtüşme adedi
    "ortusme_orani",  # örtüşme / soru kök sayısı
    "tip_neden",      # soru tipi neden?
    "tip_zaman",      # tip zaman + tarih/yıl var mı?
    "tip_kac",        # tip kaç + sayı/yüzde var mı?
    "tip_kim",        # tip kim + unvan var mı?
    "tip_nedir",      # tip nedir + "bir ... dir" var mı?
    "neden_isareti",  # çünkü/bu yüzden vb. var mı?
    "uzunluk",        # cümle kelime sayısı (ölçekli)
    "erken_sayfa",    # 1/(sayfa) — ön sayfalar
)


def ozellikler(cumle: str, anlam, skor: float, ortusme: float,
               tarih_var: bool = False) -> list[float]:
    """Tek aday cümleden sabit sıra özellik vektörü kurar."""
    dusuk = tr_lower(cumle)  # aday-182: .lower() değil — İ/I Türkçe kuralıyla
    kelime_sayisi = len(re.findall(r"\w+", cumle))
    tip = getattr(anlam, "tip", None)
    tip_adi = getattr(tip, "name", str(tip))
    kok_sayisi = max(1, len(getattr(anlam, "kokler", []) or []))
    neden_isareti = 1.0 if re.search(
        r"\b(bu\s+yüzden|bu\s+nedenle|çünkü|nedeniyle|sebebiyle|dolayı|kaynaklı|yüzünden)\b",
        dusuk) else 0.0
    return [
        float(skor),
        float(ortusme),
        float(ortusme) / kok_sayisi,
        1.0 if tip_adi == "NEDEN" else 0.0,
        1.0 if (tip_adi == "NE_ZAMAN" and tarih_var) else 0.0,
        1.0 if tip_adi == "KAC" else 0.0,
        1.0 if tip_adi == "KIM" else 0.0,
        1.0 if tip_adi == "NEDIR" else 0.0,
        neden_isareti,
        float(kelime_sayisi) / 40.0,
        0.0,  # erken_sayfa: çağıran sayfa no ile doldurur
    ]


def erken_sayfa_ozelligi(vektor: list[float], sayfa_no: int) -> list[float]:
    """Son öz niteliği sayfa numarasıyla doldurur."""
    v = list(vektor)
    if len(v) == len(OZELLIK_ADLARI):
        v[-1] = 1.0 / max(1, int(sayfa_no))
    return v


class Puanlayici:
    """Küçük lojistik puanlayıcı. Ağırlıklar JSON dosyasından gelir."""

    def __init__(self, agirliklar: list[float], sapma: float = 0.0):
        if len(agirliklar) != len(OZELLIK_ADLARI):
            raise ValueError("ağırlık sayısı özellik sayısına uymuyor")
        self.agirliklar = [float(a) for a in agirliklar]
        self.sapma = float(sapma)

    def puan(self, vektor: list[float]) -> float:
        """Özellik vektöründen 0..1 uygunluk puanı döner."""
        z = self.sapma + sum(a * float(x) for a, x in zip(self.agirliklar, vektor, strict=True))
        if z >= 0:
            return 1.0 / (1.0 + math.exp(-z))
        e = math.exp(z)
        return e / (1.0 + e)

    def kaydet(self, yol: str | Path) -> None:
        """Modeli JSON olarak yazar."""
        veri = {
            "ozellikler": list(OZELLIK_ADLARI),
            "agirliklar": self.agirliklar,
            "sapma": self.sapma,
        }
        Path(yol).write_text(json.dumps(veri, ensure_ascii=False, indent=1),
                             encoding="utf-8")

    @classmethod
    def yukle(cls, yol: str | Path) -> "Puanlayici | None":
        """Yerel model dosyasını okur; yoksa/bozuksa None döner."""
        try:
            p = Path(yol)
            if not p.is_file():
                return None
            veri = json.loads(p.read_text(encoding="utf-8"))
            if list(veri.get("ozellikler", [])) != list(OZELLIK_ADLARI):
                return None
            return cls(list(veri["agirliklar"]), float(veri.get("sapma", 0.0)))
        except Exception:
            return None


def egit(X: list[list[float]], y: list[int], *,
         ogretme_orani: float = 0.3, tur: int = 300,
         duzenlilik: float = 0.01) -> Puanlayici:
    """Küçük lojistik regresyonu eğitir. Tamamen yerel ve deterministiktir."""
    Xv = np.asarray(X, dtype=np.float64)
    yv = np.asarray(y, dtype=np.float64)
    if Xv.ndim != 2 or Xv.shape[1] != len(OZELLIK_ADLARI) or len(yv) != Xv.shape[0]:
        raise ValueError("eğitim verisi boyutları uymuyor")
    n, d = Xv.shape
    w = np.zeros(d, dtype=np.float64)
    b = 0.0
    for _ in range(int(tur)):
        z = Xv @ w + b
        p = 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))
        hata = p - yv
        grad_w = Xv.T @ hata / n + duzenlilik * w
        grad_b = float(hata.mean())
        w -= ogretme_orani * grad_w
        b -= ogretme_orani * grad_b
    return Puanlayici(w.tolist(), b)
