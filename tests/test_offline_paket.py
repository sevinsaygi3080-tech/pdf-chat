"""Çevrimdışı veri paketi arşivleme, bütünlük doğrulama ve güvenli içe aktarma."""
from __future__ import annotations

import importlib.util
import io
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK / "src"))

import pdfchat_offline_pack as mod  # noqa: E402


def _ornek_kok(tmp_path: Path) -> Path:
    kok = tmp_path / "hazir"
    (kok / "system" / "models" / "fastembed-pinned").mkdir(parents=True)
    (kok / "system" / "translate" / "tr_en" / "model").mkdir(parents=True)
    (kok / "system" / "models" / "fastembed-pinned" / "config.json").write_text("{}", encoding="utf-8")
    (kok / "system" / "translate" / "tr_en" / "model" / "model.bin").write_bytes(b"model")
    (kok / "system" / "translate" / "tr_en" / "sentencepiece.model").write_bytes(b"spm")
    (kok / "README.txt").write_text("PDF Chat çevrimdışı veri paketi", encoding="utf-8")
    return kok


def test_arsiv_olustur_ve_iki_bicimi_ice_aktar(tmp_path):
    kok = _ornek_kok(tmp_path)
    üretilen = mod.arsiv_olustur(kok, tmp_path / "cikti", "3.18.0")
    adlar = {yol.name for yol in üretilen}
    assert adlar == {
        "pdf-chat-3.18.0-offline-data.tar.xz",
        "pdf-chat-3.18.0-offline-data.zip",
    }
    assert (kok / "SHA256SUMS").is_file()
    for arşiv in üretilen:
        hedef_sistem = tmp_path / f"hedef-{arşiv.suffix}" / "system"
        sonuç = mod.yukle_arsivi(arşiv, hedef_sistem)
        assert sonuç == hedef_sistem
        assert (hedef_sistem / "models" / "fastembed-pinned" / "config.json").read_text() == "{}"
        assert (hedef_sistem / "translate" / "tr_en" / "model" / "model.bin").read_bytes() == b"model"


def test_tar_yol_gecisi_reddedilir(tmp_path):
    arşiv = tmp_path / "kotu.tar.xz"
    with tarfile.open(arşiv, "w:xz") as tf:
        bilgi = tarfile.TarInfo("../kacis.txt")
        bilgi.size = 1
        tf.addfile(bilgi, io.BytesIO(b"x"))
    with pytest.raises(mod.OfflinePaketHatasi, match="Güvensiz"):
        mod.yukle_arsivi(arşiv, tmp_path / "hedef" / "system")


def test_zip_yol_gecisi_reddedilir(tmp_path):
    arşiv = tmp_path / "kotu.zip"
    with zipfile.ZipFile(arşiv, "w") as zf:
        zf.writestr("../kacis.txt", "x")
    with pytest.raises(mod.OfflinePaketHatasi, match="Güvensiz"):
        mod.yukle_arsivi(arşiv, tmp_path / "hedef" / "system")


def test_tar_kok_nokta_girdisi_reddedilir(tmp_path):
    arşiv = tmp_path / "kok.tar.xz"
    with tarfile.open(arşiv, "w:xz") as tf:
        bilgi = tarfile.TarInfo(".")
        bilgi.type = tarfile.DIRTYPE
        tf.addfile(bilgi)
    with pytest.raises(mod.OfflinePaketHatasi, match="Güvensiz"):
        mod.yukle_arsivi(arşiv, tmp_path / "hedef" / "system")


def test_izin_verilmeyen_sistem_dosyasi_reddedilir(tmp_path):
    kok = _ornek_kok(tmp_path)
    (kok / "system" / "config").mkdir()
    (kok / "system" / "config" / "config.toml").write_text("ayar", encoding="utf-8")
    üretilen = mod.arsiv_olustur(kok, tmp_path / "cikti", "3.18.0", ("zip",))
    with pytest.raises(mod.OfflinePaketHatasi, match="izin verilmeyen"):
        mod.yukle_arsivi(üretilen[0], tmp_path / "hedef" / "system")


def test_ilgisiz_sistem_verisi_korunur(tmp_path):
    kok = _ornek_kok(tmp_path)
    arşiv = mod.arsiv_olustur(kok, tmp_path / "cikti", "3.18.0", ("zip",))[0]
    hedef = tmp_path / "hedef" / "system"
    (hedef / "config").mkdir(parents=True)
    (hedef / "config" / "config.toml").write_text("kullanıcı ayarı", encoding="utf-8")
    mod.yukle_arsivi(arşiv, hedef)
    assert (hedef / "config" / "config.toml").read_text() == "kullanıcı ayarı"
    assert (hedef / "models" / "fastembed-pinned" / "config.json").is_file()


def test_sha256_uyusmazligi_reddedilir(tmp_path):
    arşiv = tmp_path / "bozuk.zip"
    with zipfile.ZipFile(arşiv, "w") as zf:
        zf.writestr("SHA256SUMS", "0" * 64 + "  system/models/fastembed-pinned/config.json\n")
        zf.writestr("system/models/fastembed-pinned/config.json", "veri")
    with pytest.raises(mod.OfflinePaketHatasi, match="SHA-256 uyuşmuyor"):
        mod.yukle_arsivi(arşiv, tmp_path / "hedef" / "system")


def test_uretim_betigi_arsiv_uretir(tmp_path, monkeypatch):
    betik = KOK / "scripts" / "offline_paket_uret.py"
    spec = importlib.util.spec_from_file_location("offline_paket_uret", betik)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)

    def sahte_fastembed(hedef: Path, kaynak: Path | None) -> None:
        hedef.mkdir(parents=True, exist_ok=True)
        (hedef / "config.json").write_text("{}", encoding="utf-8")

    def sahte_ceviri(sistem: Path, ciftler: list[str],
                     onbellek: Path | None = None) -> None:
        dizin = sistem / "translate" / "tr_en" / "model"
        dizin.mkdir(parents=True, exist_ok=True)
        (dizin / "model.bin").write_bytes(b"model")
        (sistem / "translate" / "tr_en" / "sentencepiece.model").write_bytes(b"spm")

    monkeypatch.setattr(modul, "_fastembed_hazirla", sahte_fastembed)
    monkeypatch.setattr(modul, "_ceviri_hazirla", sahte_ceviri)
    assert modul.main(["--cikti-dizini", str(tmp_path / "cikti"),
                       "--surum", "3.18.0", "--bicim", "zip",
                       "--ceviri-paketleri", "tr_en"]) == 0
    arşiv = tmp_path / "cikti" / "pdf-chat-3.18.0-offline-data.zip"
    hedef = tmp_path / "hedef" / "system"
    mod.yukle_arsivi(arşiv, hedef)
    assert (hedef / "models" / "fastembed-pinned" / "config.json").is_file()
    assert (hedef / "translate" / "tr_en" / "model" / "model.bin").is_file()


def _sahte_arsiv_ve_pin(monkeypatch, tmp_path):
    import hashlib
    import pdfchat_translate

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("translate-tr_en-1_5/model/model.bin", b"model")
        zf.writestr("translate-tr_en-1_5/sentencepiece.model", b"spm")
    veri = buf.getvalue()
    monkeypatch.setitem(pdfchat_translate.PAKETLER, "tr_en", {
        "url": "https://example.invalid/tr_en.argosmodel", "ayna": None,
        "boyut": len(veri), "sha256": hashlib.sha256(veri).hexdigest(),
        "kaynak": "tr", "hedef": "en",
    })
    return veri


def test_ceviri_paketi_dogrulanmis_onbellek_arsivinden_kullanilir(tmp_path, monkeypatch):
    betik = KOK / "scripts" / "offline_paket_uret.py"
    spec = importlib.util.spec_from_file_location("offline_paket_uret_onbellek", betik)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    import requests

    veri = _sahte_arsiv_ve_pin(monkeypatch, tmp_path)
    onbellek = tmp_path / "onbellek"
    onbellek.mkdir()
    (onbellek / "tr_en.argosmodel").write_bytes(veri)
    sistem = tmp_path / "sistem"
    sistem.mkdir()

    def ag_yasak(*args, **kwargs):
        raise AssertionError("doğrulanmış önbellek arşivi için ağ çağrılmamalı")

    monkeypatch.setattr(requests, "get", ag_yasak)
    modul._ceviri_hazirla(sistem, ["tr_en"], onbellek)
    assert (sistem / "translate" / "tr_en" / "model" / "model.bin").read_bytes() == b"model"
    assert (sistem / "translate" / "tr_en" / "sentencepiece.model").is_file()


def test_bozuk_onbellek_arsivi_kabul_edilmez(tmp_path, monkeypatch):
    betik = KOK / "scripts" / "offline_paket_uret.py"
    spec = importlib.util.spec_from_file_location("offline_paket_uret_bozuk", betik)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    import requests

    _sahte_arsiv_ve_pin(monkeypatch, tmp_path)
    onbellek = tmp_path / "onbellek"
    onbellek.mkdir()
    (onbellek / "tr_en.argosmodel").write_bytes(b"kesik veri")
    sistem = tmp_path / "sistem"
    sistem.mkdir()

    cagrildi = []

    class Ag(RuntimeError):
        pass

    def ag_hata(*args, **kwargs):
        cagrildi.append(args)
        raise Ag("ağ kapalı")

    monkeypatch.setattr(requests, "get", ag_hata)
    with pytest.raises(Exception):
        modul._ceviri_hazirla(sistem, ["tr_en"], onbellek)
    assert cagrildi, "bozuk önbellek girdisi yeniden indirme yoluna düşmeli"
    assert not (sistem / "translate" / "tr_en" / "model" / "model.bin").exists()


def test_appimage_betikleri_cevrimdisi_komutlari_tasir():
    betik = (KOK / "scripts" / "appdir_builder.sh").read_text(encoding="utf-8")
    assert "--offline-data-yukle" in betik
    assert "--offline-data-durum" in betik
    assert "pdfchat_offline_pack.py" in betik
    assert "CALLER_PWD" in betik and "$CALLER_PWD/$ARSIV" in betik


def test_release_akisi_cevrimdisi_paketi_uretir_ve_yukler():
    akış = (KOK / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert "offline_pack:" in akış
    assert "scripts/offline_paket_uret.py" in akış
    assert "--ceviri-kaynak" in akış
    assert "--bicim tar.xz,zip" in akış
    assert "offline_paket" in akış
