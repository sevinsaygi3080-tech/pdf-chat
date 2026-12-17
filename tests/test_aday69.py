"""aday-69: HTML-görüntüleyici sayfa-jump düzeltmesi (kullanıcı-bildirimi).

Belirti: vurgu-alıntısı sayfa-23'e atlıyordu ama kaynak-düğmesiyle
sayfa-2 seçiminde görüntüleyici sayfa-23'te kalıyordu.
Kök: dönüştürücü-CSS'teki 'text-transform: uppercase' görünen başlığı
'SAYFA 2 / 61'e çeviriyordu; find_text 'Sayfa 2 / 61' aradığından
bulamıyordu (alıntı-metni normal-case'te olduğu için vurgu-yolu çalışıyordu).
Fix: (1) CSS'ten text-transform kaldırıldı; (2) her-iki-jump-sitesi
çift-desen fallback ('Sayfa N / M' + 'SAYFA N / M' — eski-HTML'ler-dönüşmeden).
"""
import fitz
import pytest

import pdfchat_pdf_html as ph
import pdfchat_ui_text as ui_metin


def _mini_pdf(yol, sayfa_sayisi=3):
    with fitz.open() as doc:
        for i in range(sayfa_sayisi):
            page = doc.new_page()
            page.insert_text((72, 72), f"Sayfa icleri {i + 1}")
        doc.save(str(yol))


def test_donusturucu_basligi_case_duz_ve_anchors(tmp_path):
    pdf = tmp_path / "k.pdf"
    _mini_pdf(pdf, 3)
    html_yol = tmp_path / "out.html"
    ok, hata, adet = ph.convert_pdf_to_html(str(pdf), str(html_yol))
    assert ok and not hata and adet == 3
    icerik = html_yol.read_text(encoding="utf-8")
    # kök-fix: case-değiştiren CSS-deklarasyonu YOK
    # (yorum-metni-sayılmasın: 'text-transform:' biçimi aranır)
    assert "text-transform:" not in icerik
    # find_text'in aradığı birebir başlıklar mevcut
    for n in range(1, 4):
        assert f"Sayfa {n} / 3" in icerik
        assert f"id='sayfa-{n}'" in icerik
    assert "SAYFA" not in icerik  # görünen-metin zaten uppercase-DEĞİL


def test_v44_jump_siteleri_cift_desen_pini():
    v44 = open(__import__("pdf_chat_app_v44").__file__, encoding="utf-8").read()
    # her-iki-sitede fallback-desen-listesi
    assert v44.count('desenler = [re.escape(k) for k in (') == 1  # site-1
    # aday-70: açılış-geri-yükleme üçüncü site olarak aynı çift-deseni kullanır
    assert v44.count('desenler = [_re.escape(k) for k in (') == 2  # site-2 + geri-yükleme
    assert '"SAYFA {sayfa} / {toplam}"' in v44
    assert '"SAYFA {hedef} / {toplam_sayfa}"' in v44
    # status-mesajları artık sessiz-değil (yönlendirme-dahil)
    assert "görüntüleyiciyi yeniden açmayı deneyin" in ui_metin.metin("tr", "sayfa_basligi_yok")
    # aday-194: sabit-metin i18n sözlüğüne taşındı (aday-184 sınıfı); çağrı-yeri pini
    assert '_ui_metin(_ui_dili(), "sayfa_basligi_yok").format(sayfa=sayfa)' in v44
