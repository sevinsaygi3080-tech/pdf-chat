"""Öğrenen puanlayıcı (pdfchat_ogrenen_puanlayici) — birim testleri.

Ağ erişimi YOKTUR. Model dosyası yoksa kurallı yol korunur.
"""
from __future__ import annotations

import hashlib
import json
import pathlib

import pdfchat_ogrenen_puanlayici as op


def test_ozellik_sirasi_sabit():
    assert len(op.OZELLIK_ADLARI) == 11
    anlam = type("A", (), {"tip": type("T", (), {"name": "NEDEN"})(),
                           "kokler": ["yazar", "nefret"]})()
    v = op.ozellikler("Bu yüzden nefret ediyorum.", anlam, 4.0, 2.0)
    assert len(v) == len(op.OZELLIK_ADLARI)
    assert v[op.OZELLIK_ADLARI.index("neden_isareti")] == 1.0
    assert v[op.OZELLIK_ADLARI.index("tip_neden")] == 1.0


def test_erken_sayfa_ozelligi():
    v = [0.0] * len(op.OZELLIK_ADLARI)
    assert op.erken_sayfa_ozelligi(v, 1)[-1] == 1.0
    assert op.erken_sayfa_ozelligi(v, 4)[-1] == 0.25


def test_egit_ve_puan():
    # İki sınıf: yüksek skor + neden işareti => 1; düşük => 0.
    X, y = [], []
    for _ in range(20):
        X.append([4.0, 2.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.3, 0.5])
        y.append(1)
        X.append([0.6, 0.6, 0.2, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.2, 0.1])
        y.append(0)
    model = op.egit(X, y, tur=200)
    iyi = model.puan([4.0, 2.0, 1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.3, 0.5])
    kotu = model.puan([0.6, 0.6, 0.2, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.2, 0.1])
    assert iyi > 0.5 > kotu


def test_kaydet_ve_yukle(tmp_path):
    model = op.Puanlayici([0.1] * len(op.OZELLIK_ADLARI), 0.2)
    yol = tmp_path / "model.json"
    model.kaydet(yol)
    yuklu = op.Puanlayici.yukle(yol)
    assert yuklu is not None
    assert yuklu.agirliklar == model.agirliklar
    assert yuklu.sapma == model.sapma
    # Bozuk dosya None döner; çökmez.
    yol.write_text(json.dumps({"ozellikler": []}), encoding="utf-8")
    assert op.Puanlayici.yukle(yol) is None
    assert op.Puanlayici.yukle(tmp_path / "yok.json") is None


def test_motoru_model_oldurmadan_kullanimi():
    # Model dosyası yokken anlama motoru kurallı çalışır.
    import pdfchat_yerel_anlam as ya
    metin = ("Araştırma ekibi 2018'de kuruldu.\f"
             "Deney 12.03.2020'de tamamlanmıştır. Dr. Yılmaz deneyi yönetmiştir.")
    yanit = ya.cevapla("deney ne zaman tamamlanmış?", metin, 2)
    assert yanit is not None
    assert "12.03.2020" in yanit.split("\n\n")[1]


# ── sürüm kilidi (dogrulama/ogrenen-puanlayici-20261215.md) ─────────

_MODEL_YOLU = pathlib.Path(__file__).resolve().parents[1] / "src" / "pdfchat_puanlayici.json"


def test_sevkedilen_model_kimligi():
    """Dağıtılan model dosyası sürüme kilitli: kimlik sessizce değişemez.

    Model yeniden eğitilirse bu test BİLİNÇLİ bozulur; yeni ölçüm
    dogrulama/ altına kaydedilip kilit güncellenmelidir.
    """
    sha = hashlib.sha256(_MODEL_YOLU.read_bytes()).hexdigest()
    assert sha == "0795c43cb504c30c71ae194485e4c1d30af849b161e3ad74fadb24dbb00e148e"


def test_sevkedilen_model_yuklenir_ve_duzgun():
    """Sevk edilen model 11 özellik sırasıyla yüklenir; puan [0,1] aralığında."""
    yuklu = op.Puanlayici.yukle(_MODEL_YOLU)
    assert yuklu is not None, "sevk edilen model yüklenemedi"
    assert len(yuklu.agirliklar) == len(op.OZELLIK_ADLARI)
    v = [1.0] * len(op.OZELLIK_ADLARI)
    puan = yuklu.puan(v)
    assert 0.0 <= puan <= 1.0
