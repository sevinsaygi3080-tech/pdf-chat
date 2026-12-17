"""aday-184: i18n bütünlük tarayıcı — kaynak-geniş sabit-UI-metin dedektörü.

P5 (`_set_status` yasağı, yalnız v44) iki-dar sürümdü; bu tarayıcı
kaynak-genişine çıkarır: ``src/*.py`` içindeki UI-çağrı yüzeyine geçen,
Türkçe-diyakritikli string literal → CI kırmızı. Neden diyakritik: Türkçe
çekimli UI-metninde sesli-düşme/ek alma diakritiği kaçınılmazdır ('Hazır',
'Seçildi', 'Toplamı') — ASCII-yüzeyliler kapsam-dışıdır (P5 _set_status'ta
daha katı kalır).

- Sözlük modülü (pdfchat_ui_text.py) muaf: tr/en/de DEĞERLERİ diyakritikli OLMALI.
- İZINLI: paralel çeviri-zincirinin (Arayuz çevirileri 1-10) henüz sözlüğe
  taşımamış 28 tekil mesajkutu-literal'i. Göç edildiğinde madde etkisizleşir;
  metin-DEĞİŞİKLİĞİ yeni-literal sayılır → kırmızı (her metin-değişimi sözlükten
  geçmeli).
"""
from __future__ import annotations

import ast
import pathlib

_KOK = pathlib.Path(__file__).resolve().parents[1]
_SRC = _KOK / "src"

_DIYAKRITIK = frozenset("çğıöşüÇĞİÖŞÜ")
_UI_METODLAR = frozenset({
    "setText", "setPlainText", "setPlaceholderText", "setTitle", "setToolTip",
    "setStatusTip", "setWhatsThis", "setMessage", "showinfo", "showwarning",
    "showerror", "askyesno", "insertPlainText",
})
_KWARG_ADLARI = frozenset({"text", "message", "title"})

# Paralel çeviri-zincirine ait mevcut mesajkutu-literal'leri (tam-eşleşme).
IZINLI = frozenset({
    "Bağımlılık Eksik",
    "PDF motoru bulunamadı.\n\npip install pypdfium2",
    "PDF motoru bulunamadı.\npip install pypdfium2",
    "Dosya Bulunamadı",
    "PDF Açılamadı",
    "Gizlilik ayarı",
    "Yalnız yerel senaryo ayarı config.toml dosyasına kaydedilemedi."
    " Dosya izinlerini veya boş alanı kontrol edin.",
    "PDF Bulunamadı",
    "PDF HTML Dönüşüm Hatası",
    "İşlem Devam Ediyor",
    "API isteği devam ediyor. Yine de çıkmak istiyor musunuz?",
    "Dış aktarım onayı",
    "PDF Yüklenmemiş",
    "Yüklendi",
    "HTML görüntüleyici için tkinterweb gerekli.\nKurulum: pip install tkinterweb",
    "Seç-Çevir",
    "Önce görüntüleyicide bir metin seçin; sonra '⚡ Seç-Çevir'e basın.",
    "Dosya Çok Büyük",
    "Dosya Büyük",
    "Büyük PDF",
    "Çok Fazla Sayfa",
    "Notları temizle",
    "Çevrimdışı çeviri paketi",
    "Boş PDF",
    "Dönüşüm Hatası",
    "Çeviri paketi indirmesi",
    "Boş Belge",
    "Geçersiz Belge",
})


def _tara_kaynak(kaynak: str) -> list[tuple[str, int, str, str]]:
    """Tek kaynak-metnini tarar: İZİN-LİSTESİ DIŞI diyakritikli UI-literal'ler.

    UI-yöntem çağrılarının str-Constant konumsal-argümanları ile text=/message=/
    title= kwarg'ları taranır; izin-listesindeki literal'ler muaf tutulur.
    Döndürük: (yontem, satır, literal, kaynak) dörtlüleri.
    """
    bulgular: list[tuple[str, int, str, str]] = []
    agac = ast.parse(kaynak)
    for dugum in ast.walk(agac):
        if not (isinstance(dugum, ast.Call) and isinstance(dugum.func, ast.Attribute)
                and dugum.func.attr in _UI_METODLAR):
            continue
        adaylar = [(dugum.func.attr, a.value)
                   for a in dugum.args
                   if isinstance(a, ast.Constant) and isinstance(a.value, str)]
        adaylar += [(dugum.func.attr, k.value.value)
                    for k in dugum.keywords
                    if k.arg in _KWARG_ADLARI and isinstance(k.value, ast.Constant)
                    and isinstance(k.value.value, str)]
        for yontem, deger in adaylar:
            if deger in IZINLI:
                continue  # paralel çeviri-zincirinin kalanı — göç edilince etkisiz
            if any(c in _DIYAKRITIK for c in deger):
                bulgular.append((yontem, dugum.lineno, deger, kaynak))
    return bulgular


def _tara_src() -> list[str]:
    """src/*.py ağacını tarar; izin-listesi dışı ihlalleri raporlar."""
    rapor: list[str] = []
    for yol in sorted(_SRC.glob("*.py")):
        if yol.name == "pdfchat_ui_text.py":  # sözlük: değerler diyakritikli OLMALI
            continue
        try:
            kaynak = yol.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        try:
            for yontem, satir, deger, _k in _tara_kaynak(kaynak):
                rapor.append(f"{yol.name}:{satir} {yontem}({deger[:60]!r})")
        except SyntaxError:
            rapor.append(f"{yol.name}: SÖZDİZİMİ-HATASI (tarayıcı okuyamadı)")
    return rapor


# ── sentetik-snippet pin'leri (tarayıcının kendi davranışı) ─────────

def test_tarayici_diyakritikli_settext_gorur():
    bulgular = _tara_kaynak('w.setText("Hazır")')
    assert len(bulgular) == 1 and bulgular[0][0] == "setText"


def test_tarayici_sozluk_cagrisi_gormez():
    # metin()/METINLER erişimi Constant değil — ihlal yok
    kaynak = ('w.setText(metin(dil, "hazir"))\n'
              'w.setText(METINLER["hazir"]["tr"])\n')
    assert _tara_kaynak(kaynak) == []


def test_tarayici_ascii_turkce_gormez():
    # Kapsam-sınırı: diyakritiksiz yüzeyler bu tarayıcının dışında (P5 dar).
    assert _tara_kaynak('w.setText("Toplam: 4 adet")') == []


def test_tarayici_title_ve_kwargs_gorur():
    kaynak = ('mb.showerror("Başlık", "Mesaj gövdesi")\n'
              'w.configure(text="Etiket")\n')  # configure UI-seti dışı — görmez
    bulgular = _tara_kaynak(kaynak)
    assert [b[0] for b in bulgular] == ["showerror", "showerror"]


def test_izinli_literal_muaf():
    kaynak = 'mb.showerror("PDF Açılamadı", "PDF motoru bulunamadı.\\npip install pypdfium2")'
    assert _tara_kaynak(kaynak) == []  # ikisi de izinli


# ── gerçek-kaynak kapısı ─────────────────────────────────────────────

def test_src_sabit_ui_metni_izin_disinda_yok():
    """Kaynak-geniş kapı: izin-listesi dışı diyakritikli UI-literal → kırmızı."""
    rapor = _tara_src()
    assert not rapor, (
        f"sabit UI-metni sözlüğe taşınmalı (pdfchat_ui_text.METINLER):\n"
        + "\n".join(rapor)
    )
