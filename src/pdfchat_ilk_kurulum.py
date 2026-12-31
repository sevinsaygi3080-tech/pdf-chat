"""İlk kurulum ve sağlık tanılama özeti.

Sağlayıcı/model durumunu, yalnız-yerel modunu ve mevcut sistem sağlığı
satırlarını tek raporda toplar. Rapor diskten üretilir; ağ isteği yapmaz.
"""
from __future__ import annotations

from dataclasses import dataclass

from pdfchat_saglik import DURUM_SIMGELERI, SaglikSatiri
from pdfchat_ui_text import metin


@dataclass(frozen=True)
class IlkKurulumRaporu:
    satirlar: list[SaglikSatiri]
    ozet_durum: str
    ozet_kodu: str
    neden_kodlari: list[str]
    yalniz_yerel_kaynak: str


_NEDEN_METINLERI = {
    "anahtar_yok": "Seçili sağlayıcının API anahtarı tanımlı değil; bulut yanıtı kullanılamaz.",
    "yalniz_yerel": "Yalnız-yerel modu etkin ({kaynak}); belge içeriği varsayılan olarak ağa gönderilmez (onaylı gönderim istisnaları olabilir).",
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
    dil: str = "tr",
) -> IlkKurulumRaporu:
    """Meclis sağlık satırlarını kurulum bağlamıyla birleştirir."""
    anahtar_durum = "ok" if anahtar_var else "uyari"
    anahtar_ayrinti = metin(dil, "ilk_kurulum_saglayici_anahtarli" if anahtar_var
                           else "ilk_kurulum_saglayici_anahtarsiz").format(
        etiket=saglayici_etiketi, hazir=anahtarli_saglayici, toplam=toplam_saglayici)
    model_ayrinti = metin(
        dil, "ilk_kurulum_model_anahtarli" if anahtar_var
        else "ilk_kurulum_model_anahtarsiz").format(model=model or metin(dil, "secili_degil"))
    yalniz_ayrinti = metin(
        dil, "ilk_kurulum_yalniz_acik" if yalniz_yerel
        else "ilk_kurulum_yalniz_kapali").format(kaynak=yalniz_yerel_kaynak)

    saglik_satirlari = [s for s in saglik_satirlari if s.ad != "Groq API anahtarı"]
    satirlar = [
        SaglikSatiri(metin(dil, "ilk_kurulum_satir_saglayici"), anahtar_durum, anahtar_ayrinti),
        SaglikSatiri(metin(dil, "ilk_kurulum_satir_model"), anahtar_durum, model_ayrinti),
        SaglikSatiri(metin(dil, "ilk_kurulum_satir_yalniz"), "ok", yalniz_ayrinti),
        *saglik_satirlari,
    ]
    durumlar = {s.durum for s in satirlar}
    ozet_durum = "hata" if "hata" in durumlar else ("uyari" if "uyari" in durumlar else "ok")
    if ozet_durum == "hata":
        ozet_kodu = "hata"
    elif not anahtar_var:
        ozet_kodu = "anahtar_yok"
    elif "uyari" in durumlar:
        ozet_kodu = "eksik"
    else:
        ozet_kodu = "ok"

    neden_kodlari: list[str] = []
    if not anahtar_var:
        neden_kodlari.append("anahtar_yok")
    if yalniz_yerel:
        neden_kodlari.append("yalniz_yerel")
    return IlkKurulumRaporu(
        satirlar=satirlar,
        ozet_durum=ozet_durum,
        ozet_kodu=ozet_kodu,
        neden_kodlari=neden_kodlari,
        yalniz_yerel_kaynak=yalniz_yerel_kaynak,
    )


def _temizle(deger) -> str:
    return "".join(ch if ch.isprintable() or ch in "\t" else " " for ch in str(deger))


def metin_raporu(rapor: IlkKurulumRaporu) -> str:
    """CLI için düz metin özeti."""
    satirlar = [
        "İlk kurulum tanılaması",
        {
            "ok": "Özet: Kurulum hazır.",
            "eksik": "Özet: Kurulum hazır; isteğe bağlı bileşenlerden bazıları eksik.",
            "anahtar_yok": "Özet: Bulut yanıtları için seçili sağlayıcı anahtarı gerekli.",
            "hata": "Özet: Kurulumda düzeltilmesi gereken sorunlar var.",
        }.get(rapor.ozet_kodu, "Özet: Durum bilinmiyor."),
    ]
    if rapor.neden_kodlari:
        satirlar.append("Çevrimdışı/yerel mod nedenleri:")
        for kod in rapor.neden_kodlari:
            metin = _NEDEN_METINLERI.get(kod, kod)
            satirlar.append("- " + metin.format(kaynak=rapor.yalniz_yerel_kaynak))
    satirlar.append("Bileşenler:")
    for satir in rapor.satirlar:
        simge = DURUM_SIMGELERI.get(satir.durum, "?")
        satirlar.append(f"{simge} {_temizle(satir.ad)}: {_temizle(satir.ayrinti)}")
    return "\n".join(satirlar)
