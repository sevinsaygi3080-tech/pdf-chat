"""aday-190: kalıcı e5-önbellek — disk-katmanı, model-invalidation, kapama pinleri.

Sözleşme: gömmeler npz'de düz-metin anahtarıyla saklanır (model kasasının
yanı; env PDFCHAT_E5_ONBELLEK yol/kapama). 'model' alanı uyuşmazsa önbellek
yok sayılır. Her hatada sessiz-yok-sayar — önbellek rerank'ı asla bozamaz.
Kapı PDFCHAT_HAVUZ_RERANK varsayılan KAPALI'dır (aday-188 pinleri korur).
"""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pdfchat_yerel_anlam as ya  # noqa: E402


class _SahteMotor:
    """Deterministik sahte e5 motoru: metin-baytlarından vektör türetir."""

    def __init__(self, boyut: int = 8):
        self.boyut = boyut
        self.query_cagri = 0
        self.passage_cagri = 0

    def query_embed(self, metinler):
        self.query_cagri += len(metinler)
        return [self._vec(m) for m in metinler]

    def passage_embed(self, metinler):
        self.passage_cagri += len(metinler)
        return [self._vec(m) for m in metinler]

    def _vec(self, m):
        tohum = np.frombuffer(m.encode("utf-8"), dtype=np.uint8).astype(np.float64)
        return np.resize(tohum, self.boyut)


def _taze_katman(monkeypatch, motor, onbellek_yolu):
    monkeypatch.setenv("PDFCHAT_E5_ONBELLEK", str(onbellek_yolu))
    monkeypatch.setattr(ya, "_E5_RERANK_KUTUSU", [motor, "hazır"])
    monkeypatch.setattr(ya, "_E5_OZBELLEK", {})
    monkeypatch.setattr(ya, "_E5_DISK_INDEKS", {})
    monkeypatch.setattr(ya, "_E5_DISK_KUTUSU", [False, False])
    monkeypatch.setattr(ya, "_E5_DISK_V", None)


def test_kapi_varsayilan_acik_ve_kapama(monkeypatch):
    monkeypatch.delenv("PDFCHAT_E5_ONBELLEK", raising=False)
    assert ya._e5_onbellek_istek() is True
    for ham in ("0", "false", "off", "no", "hayır"):
        monkeypatch.setenv("PDFCHAT_E5_ONBELLEK", ham)
        assert ya._e5_onbellek_istek() is False, ham


def test_onbellek_yolu_env_ve_varsayilan(monkeypatch, tmp_path):
    monkeypatch.setenv("PDFCHAT_E5_KASA", str(tmp_path / "kasa"))
    monkeypatch.setenv("PDFCHAT_E5_ONBELLEK", str(tmp_path / "ob.npz"))
    assert ya._e5_onbellek_yolu() == tmp_path / "ob.npz"
    monkeypatch.setenv("PDFCHAT_E5_ONBELLEK", "1")
    assert ya._e5_onbellek_yolu() == tmp_path / "kasa" / "goromme-onbellek-e5.npz"


def test_disk_katman_yuvarla(monkeypatch, tmp_path):
    yol = tmp_path / "ob.npz"
    motor = _SahteMotor(boyut=8)
    _taze_katman(monkeypatch, motor, yol)
    cumleler = ["a cümlesi", "b cümlesi"]
    r1 = ya._e5_benzerlikler("test sorusu", cumleler)
    assert r1 is not None and len(r1) == 2
    assert yol.is_file()
    # sıcak: aynı süreçte motor çağrılmaz
    r2 = ya._e5_benzerlikler("test sorusu", cumleler)
    assert r1 == pytest.approx(r2, abs=1e-6)
    assert motor.passage_cagri == 2 and motor.query_cagri == 1

    # yeni süreç simülasyonu: süreç-içi dict ve kutu sıfır, taze motor —
    # embed çağrısı OLMADAN aynı sonuç diskten gelmeli
    motor2 = _SahteMotor(boyut=8)
    monkeypatch.setattr(ya, "_E5_OZBELLEK", {})
    monkeypatch.setattr(ya, "_E5_DISK_KUTUSU", [False, False])
    monkeypatch.setattr(ya, "_E5_DISK_V", None)
    monkeypatch.setattr(ya, "_E5_DISK_INDEKS", {})
    monkeypatch.setattr(ya, "_E5_RERANK_KUTUSU", [motor2, "hazır"])
    r3 = ya._e5_benzerlikler("test sorusu", cumleler)
    assert motor2.query_cagri == 0 and motor2.passage_cagri == 0
    assert r1 == pytest.approx(r3, abs=1e-5)


def test_model_degisimi_onbellek_yoksayar(monkeypatch, tmp_path):
    yol = tmp_path / "ob.npz"
    yol.parent.mkdir(parents=True, exist_ok=True)
    with open(yol, "wb") as akis:
        np.savez(akis, model=np.array("baska/model"), 
                 anahtarlar=np.array(["x"], dtype="U512"),
                 vektorler=np.zeros((1, 8), dtype=np.float32))
    _taze_katman(monkeypatch, _SahteMotor(boyut=8), yol)
    ya._e5_onbellek_yukle()
    assert ya._E5_DISK_INDEKS == {}
    assert ya._E5_DISK_V is None


def test_onbellek_kapaliyken_dosya_yazilmaz(monkeypatch, tmp_path):
    yol = tmp_path / "ob.npz"
    monkeypatch.setenv("PDFCHAT_E5_ONBELLEK", "0")
    motor = _SahteMotor(boyut=8)
    _taze_katman(monkeypatch, motor, yol)
    monkeypatch.setenv("PDFCHAT_E5_ONBELLEK", "0")
    r = ya._e5_benzerlikler("soru", ["cümle"])
    assert r is not None
    assert not yol.exists()
    assert motor.passage_cagri == 1   # önbelleksiz: motor çağrıldı


def test_kirli_bayragi_olmayan_kayit_yazmaz(monkeypatch, tmp_path):
    yol = tmp_path / "ob.npz"
    _taze_katman(monkeypatch, _SahteMotor(boyut=8), yol)
    monkeypatch.setattr(ya, "_E5_DISK_KUTUSU", [True, False])
    monkeypatch.setattr(ya, "_E5_DISK_V", np.zeros((1, 8), dtype=np.float32))
    ya._e5_onbellek_kaydet()
    assert not yol.exists()
