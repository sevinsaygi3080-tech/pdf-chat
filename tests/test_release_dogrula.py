"""Release sonrası API doğrulaması: boyut, SHA-256 ve release durumu."""
import hashlib
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import release_dogrula as mod  # noqa: E402


def _hazirla(tmp_path: Path):
    dizin = tmp_path / "release-dosyalari"
    dizin.mkdir()
    paket = dizin / "paket.bin"
    paket.write_bytes(b"icerik")
    ozet = hashlib.sha256(b"icerik").hexdigest()
    sha = dizin / "paket.bin.sha256"
    sha.write_text(f"{ozet}  paket.bin\n", encoding="utf-8")
    win = dizin / "pdf-chat-1.2.3-windows-x86_64.zip"
    with zipfile.ZipFile(win, "w") as zf:
        zf.writestr("_internal/LICENSE", (ROOT / "LICENSE").read_bytes())
        zf.writestr("_internal/THIRD_PARTY_NOTICES.md",
                    (ROOT / "THIRD_PARTY_NOTICES.md").read_bytes())
    varliklar = [
        {"name": "paket.bin", "size": paket.stat().st_size,
         "state": "uploaded", "digest": f"sha256:{ozet}"},
        {"name": "paket.bin.sha256", "size": sha.stat().st_size,
         "state": "uploaded", "digest": f"sha256:{mod._sha256(sha)}"},
        {"name": win.name, "size": win.stat().st_size,
         "state": "uploaded", "digest": f"sha256:{mod._sha256(win)}"},
    ]
    release = {"tag_name": "v1.2.3", "draft": False, "assets": varliklar}
    return dizin, release, varliklar


def _dogrula(dizin, release, **kwargs):
    return mod.dogrula("v1.2.3", dizin, repo="o/r",
                       api_get=lambda _yol: release, **kwargs)


def test_dogrulama_basarili(tmp_path):
    dizin, release, _ = _hazirla(tmp_path)
    assert _dogrula(dizin, release) == [
        "paket.bin", "paket.bin.sha256",
        "pdf-chat-1.2.3-windows-x86_64.zip"]


def test_eksik_asset_reddedilir(tmp_path):
    dizin, release, varliklar = _hazirla(tmp_path)
    varliklar.pop(0)
    with pytest.raises(mod.DogrulamaHatasi, match="asset eksik"):
        _dogrula(dizin, release)


def test_yarim_yukleme_reddedilir(tmp_path):
    dizin, release, varliklar = _hazirla(tmp_path)
    varliklar[0]["state"] = "starter"
    with pytest.raises(mod.DogrulamaHatasi, match="yüklenmemiş"):
        _dogrula(dizin, release)


def test_boyut_uyusmazligi_reddedilir(tmp_path):
    dizin, release, varliklar = _hazirla(tmp_path)
    varliklar[0]["size"] += 1
    with pytest.raises(mod.DogrulamaHatasi, match="boyutu uyuşmuyor"):
        _dogrula(dizin, release)


def test_api_ozeti_uyusmazligi_reddedilir(tmp_path):
    dizin, release, varliklar = _hazirla(tmp_path)
    varliklar[0]["digest"] = "sha256:" + "0" * 64
    with pytest.raises(mod.DogrulamaHatasi, match="SHA-256 uyuşmuyor"):
        _dogrula(dizin, release)


def test_api_ozeti_yoksa_reddedilir(tmp_path):
    dizin, release, varliklar = _hazirla(tmp_path)
    varliklar[0]["digest"] = None
    with pytest.raises(mod.DogrulamaHatasi, match="SHA-256 özeti API'de yok"):
        _dogrula(dizin, release)


def test_taslak_durumu_uyusmazligi_reddedilir(tmp_path):
    dizin, release, _ = _hazirla(tmp_path)
    release["draft"] = True
    with pytest.raises(mod.DogrulamaHatasi, match="release durumu"):
        _dogrula(dizin, release)


def test_yerel_sha_dosyasi_tutarsizsa_reddedilir(tmp_path):
    dizin, release, _ = _hazirla(tmp_path)
    (dizin / "paket.bin.sha256").write_text("0" * 64 + "  paket.bin\n",
                                             encoding="utf-8")
    with pytest.raises(mod.DogrulamaHatasi, match="yerel sha256 uyuşmuyor"):
        _dogrula(dizin, release)


def test_indirme_kontrolu_tum_assetleri_dener(tmp_path):
    dizin, release, _ = _hazirla(tmp_path)
    kontrol = []
    _dogrula(dizin, release, indirme_kontrol=kontrol.append)
    assert len(kontrol) == 3
    assert {a["name"] for a in kontrol} == {
        "paket.bin", "paket.bin.sha256", "pdf-chat-1.2.3-windows-x86_64.zip"}


def test_indirme_kontrolu_hatasi_dogrulamayi_duser(tmp_path):
    dizin, release, _ = _hazirla(tmp_path)

    def hata(_asset):
        raise mod.DogrulamaHatasi("asset indirilemedi")

    with pytest.raises(mod.DogrulamaHatasi, match="indirilemedi"):
        _dogrula(dizin, release, indirme_kontrol=hata)


def test_appimage_smoke_cagrilir(tmp_path):
    dizin, release, varliklar = _hazirla(tmp_path)
    appimage = dizin / "pdf-chat-1.2.3-x86_64.AppImage"
    appimage.write_bytes(b"smoke")
    ozet = mod._sha256(appimage)
    varliklar.append({
        "name": appimage.name, "size": appimage.stat().st_size,
        "state": "uploaded", "digest": f"sha256:{ozet}",
    })
    cagrilan = []
    _dogrula(dizin, release, appimage_smoke=cagrilan.append)
    assert cagrilan == [appimage]


def test_taslak_release_etiket_ucu_bulunamazsa_listeden_bulunur(tmp_path):
    dizin, release, _ = _hazirla(tmp_path)
    release["draft"] = True

    def api_get(yol):
        if "/releases/tags/" in yol:
            return None
        assert "/releases?" in yol
        return [{"tag_name": "baska", "draft": True}, release]

    assert mod.dogrula("v1.2.3", dizin, repo="o/r", taslak=True,
                       api_get=api_get) == [
        "paket.bin", "paket.bin.sha256",
        "pdf-chat-1.2.3-windows-x86_64.zip"]


def test_windows_zip_lisanslari_dogrulanir(tmp_path, monkeypatch):
    kaynak = tmp_path / "kaynak"
    kaynak.mkdir()
    (kaynak / "LICENSE").write_text("MIT License\n", encoding="utf-8")
    (kaynak / "THIRD_PARTY_NOTICES.md").write_text(
        "# NOTICES\n", encoding="utf-8")
    monkeypatch.setattr(mod, "KOK", kaynak)
    zip_yolu = tmp_path / "win.zip"
    with zipfile.ZipFile(zip_yolu, "w") as zf:
        zf.writestr("_internal/LICENSE", "MIT License\n")
        zf.writestr("_internal/THIRD_PARTY_NOTICES.md", "# NOTICES\n")
    mod._exe_zip_lisans_dogrula(zip_yolu)
    with zipfile.ZipFile(zip_yolu, "w") as zf:
        zf.writestr("_internal/LICENSE", "yanlis\n")
        zf.writestr("_internal/THIRD_PARTY_NOTICES.md", "# NOTICES\n")
    with pytest.raises(mod.DogrulamaHatasi, match="eşleşmiyor"):
        mod._exe_zip_lisans_dogrula(zip_yolu)


def test_appimage_smoke_lisanslari_dogrular(tmp_path, monkeypatch):
    kaynak = tmp_path / "kaynak"
    kaynak.mkdir()
    (kaynak / "LICENSE").write_text("MIT License\n", encoding="utf-8")
    (kaynak / "THIRD_PARTY_NOTICES.md").write_text(
        "# NOTICES\n", encoding="utf-8")
    monkeypatch.setattr(mod, "KOK", kaynak)
    appimage = tmp_path / "fake.AppImage"
    appimage.write_text(
        "#!/bin/bash\n"
        "if [ \"$1\" = \"--appimage-extract\" ]; then\n"
        "  mkdir -p squashfs-root/usr/share/doc/pdf-chat\n"
        f"  cp '{kaynak}/LICENSE' squashfs-root/usr/share/doc/pdf-chat/LICENSE\n"
        f"  cp '{kaynak}/THIRD_PARTY_NOTICES.md' squashfs-root/usr/share/doc/pdf-chat/THIRD_PARTY_NOTICES.md\n"
        "  exit 0\n"
        "fi\n"
        "exit 0\n",
        encoding="utf-8")
    appimage.chmod(0o755)
    monkeypatch.chdir(tmp_path)
    mod._appimage_smoke(Path("fake.AppImage"))


def test_appimage_smoke_lisans_eksikse_reddedilir(tmp_path, monkeypatch):
    kaynak = tmp_path / "kaynak"
    kaynak.mkdir()
    (kaynak / "LICENSE").write_text("MIT License\n", encoding="utf-8")
    (kaynak / "THIRD_PARTY_NOTICES.md").write_text(
        "# NOTICES\n", encoding="utf-8")
    monkeypatch.setattr(mod, "KOK", kaynak)
    appimage = tmp_path / "fake.AppImage"
    appimage.write_text(
        "#!/bin/bash\n"
        "if [ \"$1\" = \"--appimage-extract\" ]; then\n"
        "  mkdir -p squashfs-root/usr/share/doc/pdf-chat\n"
        f"  cp '{kaynak}/LICENSE' squashfs-root/usr/share/doc/pdf-chat/LICENSE\n"
        "  exit 0\n"
        "fi\n"
        "exit 0\n",
        encoding="utf-8")
    appimage.chmod(0o755)
    with pytest.raises(mod.DogrulamaHatasi, match="lisans dosyası yok"):
        mod._appimage_smoke(appimage)


def test_windows_zip_eksikse_reddedilir(tmp_path):
    dizin, release, varliklar = _hazirla(tmp_path)
    hedef = "pdf-chat-1.2.3-windows-x86_64.zip"
    (dizin / hedef).unlink()
    varliklar[:] = [v for v in varliklar if v["name"] != hedef]
    with pytest.raises(mod.DogrulamaHatasi, match="Windows EXE zip eksik"):
        _dogrula(dizin, release)


def test_zip_lisans_boyut_siniri(tmp_path, monkeypatch):
    kaynak = tmp_path / "kaynak"
    kaynak.mkdir()
    (kaynak / "LICENSE").write_text("MIT\n", encoding="utf-8")
    (kaynak / "THIRD_PARTY_NOTICES.md").write_text(
        "# NOTICES\n", encoding="utf-8")
    monkeypatch.setattr(mod, "KOK", kaynak)
    zip_yolu = tmp_path / "buyuk.zip"
    with zipfile.ZipFile(zip_yolu, "w") as zf:
        zf.writestr("_internal/LICENSE", b"x" * (mod._ZIP_LISANS_SINIRI + 1))
        zf.writestr("_internal/THIRD_PARTY_NOTICES.md", "# NOTICES\n")
    with pytest.raises(mod.DogrulamaHatasi, match="çok büyük"):
        mod._exe_zip_lisans_dogrula(zip_yolu)


def test_appimage_lisans_symlinki_reddedilir(tmp_path, monkeypatch):
    kaynak = tmp_path / "kaynak"
    kaynak.mkdir()
    (kaynak / "LICENSE").write_text("MIT\n", encoding="utf-8")
    (kaynak / "THIRD_PARTY_NOTICES.md").write_text(
        "# NOTICES\n", encoding="utf-8")
    kok = tmp_path / "squashfs-root"
    hedef = kok / "usr" / "share" / "doc" / "pdf-chat"
    hedef.mkdir(parents=True)
    (hedef / "THIRD_PARTY_NOTICES.md").write_text(
        "# NOTICES\n", encoding="utf-8")
    (hedef / "LICENSE").symlink_to(kaynak / "LICENSE")
    monkeypatch.setattr(mod, "KOK", kaynak)
    with pytest.raises(mod.DogrulamaHatasi, match="sembolik bağlantı"):
        mod._lisanslari_dogrula(kok, {
            "usr/share/doc/pdf-chat/LICENSE": "LICENSE",
            "usr/share/doc/pdf-chat/THIRD_PARTY_NOTICES.md": "THIRD_PARTY_NOTICES.md",
        })
