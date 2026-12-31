"""İlk kurulum ve sağlık tanılama özeti.

Sağlayıcı/model durumunu, yalnız-yerel modunu ve mevcut sistem sağlığı
satırlarını tek raporda toplar. Rapor diskten üretilir; ağ isteği yapmaz.
"""
from __future__ import annotations

from dataclasses import dataclass

from pdfchat_saglik import DURUM_SIMGELERI, SaglikSatiri


@dataclass(frozen=True)
class IlkKurulumRaporu:
    satirlar: list[SaglikSatiri]
    ozet_durum: str
    neden_kodlari: list[str]
    yalniz_yerel_kaynak: str


_NEDEN_METINLERI = {
    "anahtar_yok": "Seçili sağlayıcının API anahtarı tanımlı değil; bulut yanıtı kullanılamaz.",
    "yalniz_yerel": "Yalnız-yerel modu etkin ({kaynak}); belge içeriği ağa gönderilmez.",
}


def ilk_kurulum_raporu(
    saglik_satirlari: list[SaglikSatiri],
    *,
    saglayici_etiketi: str,
    model: str,
    anahtar_var: bool,
    anahtarli_saglayici: int,
    toplam_saglayici: int,
    yalniz_yerel: bool,
    yalniz_yerel_kaynak: str,
) -> IlkKurulumRaporu:
    """Meclis sağlık satırlarını kurulum bağlamıyla birleştirir."""
    anahtar_durum = "ok" if anahtar_var else "uyari"
    if anahtar_var:
        anahtar_ayrinti = (
            f"{saglayici_etiketi} · anahtar tanımlı "
            f"({anahtarli_saglayici}/{toplam_saglayici} sağlayıcı hazır)")
    else:
        anahtar_ayrinti = (
            f"{saglayici_etiketi} · anahtar tanımlı değil "
            f"({anahtarli_saglayici}/{toplam_saglayici} sağlayıcı hazır)")
    model_ayrinti = (
        f"{model or 'seçili değil'} · "
        + ("sağlayıcı anahtarı hazır" if anahtar_var
           else "anahtar yok: yerel/çevrimdışı yanıta düşer"))
    yalniz_ayrinti = (
        f"etkin ({yalniz_yerel_kaynak}) · belge içeriği ağa gönderilmez"
        if yalniz_yerel else "kapalı · sağlayıcı anahtarı varsa bulut kullanılabilir")

    saglik_satirlari = [s for s in saglik_satirlari if s.ad != "Groq API anahtarı"]
    satirlar = [
        SaglikSatiri("Sağlayıcı anahtarı", anahtar_durum, anahtar_ayrinti),
        SaglikSatiri("Model erişimi", anahtar_durum, model_ayrinti),
        SaglikSatiri("Yalnız-yerel modu", "ok", yalniz_ayrinti),
        *saglik_satirlari,
    ]
    durumlar = {s.durum for s in satirlar}
    ozet_durum = "hata" if "hata" in durumlar else ("uyari" if "uyari" in durumlar else "ok")

    neden_kodlari: list[str] = []
    if not anahtar_var:
        neden_kodlari.append("anahtar_yok")
    if yalniz_yerel:
        neden_kodlari.append("yalniz_yerel")
    return IlkKurulumRaporu(
        satirlar=satirlar,
        ozet_durum=ozet_durum,
        neden_kodlari=neden_kodlari,
        yalniz_yerel_kaynak=yalniz_yerel_kaynak,
    )


def metin_raporu(rapor: IlkKurulumRaporu) -> str:
    """CLI için düz metin özeti."""
    satirlar = [
        "İlk kurulum tanılaması",
        {
            "ok": "Özet: Kurulum hazır.",
            "uyari": "Özet: Kurulum hazır; isteğe bağlı bileşenlerden bazıları eksik.",
            "hata": "Özet: Kurulumda düzeltilmesi gereken sorunlar var.",
        }.get(rapor.ozet_durum, "Özet: Durum bilinmiyor."),
    ]
    if rapor.neden_kodlari:
        satirlar.append("Çevrimdışı/yerel mod nedenleri:")
        for kod in rapor.neden_kodlari:
            metin = _NEDEN_METINLERI.get(kod, kod)
            satirlar.append("- " + metin.format(kaynak=rapor.yalniz_yerel_kaynak))
    satirlar.append("Bileşenler:")
    for satir in rapor.satirlar:
        simge = DURUM_SIMGELERI.get(satir.durum, "?")
        satirlar.append(f"{simge} {satir.ad}: {satir.ayrinti}")
    return "\n".join(satirlar)
