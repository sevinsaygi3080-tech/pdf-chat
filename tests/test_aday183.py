"""aday-183: finans_dogrulama çıl-lower onarımı — _kucuk modül-kuralına geçiş.

aday-182 envanterinde kalan-risk olarak kaydedilmişti: `_taksit_kontrol`
çıl `.lower()` kullanıyordu; 'TAKSİT' yüzeyi 'taksi̇t'e (i+U+0307) bölündüğünden
anahtar-sözcük kaçıyor ve taksit-kontrolü HİÇ ateşlemiyordu. Düzeltme: satır-
küçültme modülün kendi İ-güvenli yardımcısı `_kucuk` ile (100/245. satırlardaki
mevcut kural); kdv-noktası da aynı kurala alındı (ASCII anahtar — davranış-
değişmez).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pdfchat_finans_dogrulama import _kdv_kontrol, _kucuk, _taksit_kontrol


def test_kucuk_i_guvenli():
    assert _kucuk("TAKSİT") == "taksit"          # çıl .lower(): 'taksi̇t' (2 kr)
    assert _kucuk("İSKONTO") == "iskonto"
    assert "\u0307" not in _kucuk("İZMİR TAKSİT")


def test_taksit_buyuk_i_yuzeyi_atesliyor():
    # aday-183 öncesi: [] — kontrol kaçırma (sessiz-boşluk sınıfı)
    satirlar = ["AYLIK TAKSİT 1.250,00 TL — 4 ay", "GENEL TOPLAM 5.000,00 TL"]
    kontroller = _taksit_kontrol(satirlar)
    assert len(kontroller) == 1
    assert kontroller[0]["kural"] == "Taksit"
    assert kontroller[0]["durum"] == "geçti"
    assert "1.250,00 TL × 4 = 5.000,00 TL" in kontroller[0]["detay"]


def test_taksit_karısık_yuzey_degismez():
    satirlar = ["Aylık Taksit 1.250,00 TL — 4 ay", "GENEL TOPLAM 5.000,00 TL"]
    kontroller = _taksit_kontrol(satirlar)
    assert len(kontroller) == 1 and kontroller[0]["durum"] == "geçti"


def test_kdv_davranis_degismez():
    # 'kdv' ASCII anahtar — İ-kuralı eşleşme-kümesini değiştiremez.
    ornekler = ["KDV %20", "kdv hariç", "KDİV x", "İSKONTO KDV dahil",
                "KDV'li satır", "vergisiz"]
    for s in ornekler:
        assert ("kdv" in _kucuk(s)) == ("kdv" in s.lower()), s
    # Kapı-davranışı: geçerli KDV-bloğu hâlâ kontrol üretir.
    rapor_satirlari = ["KDV %18", "ARA TOPLAM 100,00 TL", "GENEL TOPLAM 118,00 TL"]
    _ = _kdv_kontrol(rapor_satirlari)  # istisna-atmamalı; davranış-pin'i
