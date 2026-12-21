"""derleme_meta_guncelle.py: paket gömülü BUILD-COMMIT'lerini meta'ya eşler."""
from __future__ import annotations

import importlib.util
import subprocess
import tomllib
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
BETIK = KOK / "scripts" / "artefakt_tazelik.py"
META_GUNCELLEME_BETIK = KOK / "scripts" / "derleme_meta_guncelle.py"


@pytest.fixture(scope="module")
def mod():
    spec = importlib.util.spec_from_file_location("artefakt_tazelik", BETIK)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _git(kok, *args):
    return subprocess.run(
        ["git", "-C", str(kok), *args],
        capture_output=True, text=True, check=True,
    )


@pytest.fixture()
def depo(tmp_path):
    """Temiz git deposu: src/app.py + meta (commit=HEAD)."""
    kok = tmp_path / "repo"
    kok.mkdir()
    _git(kok, "init", "-q")
    _git(kok, "config", "user.email", "test@example.com")
    _git(kok, "config", "user.name", "Test")
    (kok / "src").mkdir()
    (kok / "src" / "app.py").write_text("x = 1\n", encoding="utf-8")
    (kok / "src" / "pdf_chat_app_v44.py").write_text(
        'APP_VERSION = "3.12.0"\n', encoding="utf-8")
    (kok / "README.md").write_text("doc\n", encoding="utf-8")
    _git(kok, "add", ".")
    _git(kok, "commit", "-q", "-m", "ilk")
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    meta_yolu = kok / "dogrulama" / "derleme-meta.toml"
    meta_yolu.parent.mkdir()
    meta_yolu.write_text(
        "[appimage]\n"
        f'commit = "{commit}"\n'
        'kaynak = ["src"]\n'
        "[exe]\n"
        f'commit = "{commit}"\n'
        'kaynak = ["src"]\n',
        encoding="utf-8",
    )
    return kok, meta_yolu


def _commit_hepsi(kok, mesaj):
    _git(kok, "add", "-A")
    _git(kok, "commit", "-q", "-m", mesaj)


def _guncelle_mod():
    spec = importlib.util.spec_from_file_location(
        "derleme_meta_guncelle", META_GUNCELLEME_BETIK
    )
    guncelle_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guncelle_mod)
    return guncelle_mod


def _meta_oku(meta):
    """Meta dosyasını ham TOML sözlüğü olarak okur."""
    return tomllib.loads(meta.read_text(encoding="utf-8"))


_FAKE_APPIMAGE_SCRIPT = '''#!/usr/bin/env python3
import os, sys
if len(sys.argv) >= 3 and sys.argv[1] == "--appimage-extract":
    rel = sys.argv[2]
    target = os.path.join(os.getcwd(), "squashfs-root", *rel.split("/"))
    os.makedirs(os.path.dirname(target), exist_ok=True)
    sidecar = sys.argv[0] + ".commit"
    if os.path.isfile(sidecar):
        with open(sidecar, encoding="utf-8") as fh:
            data = fh.read()
        with open(target, "w", encoding="utf-8") as fh:
            fh.write(data)
sys.exit(0)
'''


def _appimage_paketi(kok, icerik, ad="pdf-chat-test-x86_64.AppImage"):
    dist = kok / "dist"
    dist.mkdir(exist_ok=True)
    appimage = dist / ad
    appimage.write_text(_FAKE_APPIMAGE_SCRIPT, encoding="utf-8")
    appimage.chmod(0o755)
    sidecar = dist / (ad + ".commit")
    if icerik is None:
        sidecar.unlink(missing_ok=True)
    else:
        sidecar.write_text(icerik, encoding="utf-8")
    return appimage


def _exe_paketi(kok, icerik):
    exe = kok / "dist" / "pdfchat_exe"
    (exe / "_internal").mkdir(parents=True, exist_ok=True)
    (exe / "pdf-chat.exe").write_bytes(b"")
    if icerik is None:
        (exe / "_internal" / "BUILD-COMMIT").unlink(missing_ok=True)
    else:
        (exe / "_internal" / "BUILD-COMMIT").write_text(icerik, encoding="utf-8")
    return exe


def test_meta_guncelle_mantigi(mod, depo):
    """Derleme_meta_guncelle.py: paket BUILD-COMMIT'leri meta'ya esler."""
    kok, meta = depo
    guncelle_mod = _guncelle_mod()

    # Yeni commit: paketlerde bu commit var, meta hala eski commit'te.
    (kok / "README.md").write_text("ikinci\n", encoding="utf-8")
    _commit_hepsi(kok, "ikinci")
    ikinci = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, ikinci + "\n")
    _exe_paketi(kok, ikinci + "\n")

    sonuc = guncelle_mod.guncelle(kok, meta)
    assert len(sonuc) == 1 and ikinci in sonuc[0], sonuc
    veri = _meta_oku(meta)
    assert veri["appimage"]["commit"] == ikinci
    assert veri["exe"]["commit"] == ikinci
    assert mod.main(["--repo", str(kok)]) == 0

    # Tekrar çağrı: değişiklik yok.
    sonuc2 = guncelle_mod.guncelle(kok, meta)
    assert len(sonuc2) == 1 and "zaten güncel" in sonuc2[0], sonuc2
    assert guncelle_mod.main(["--repo", str(kok)]) == 0


def test_meta_guncelle_kuru_calisma_dosyayi_degistirmez(depo, capsys):
    """--dry-run: değişecek commit'leri yazar, meta dosyasına dokunmaz."""
    kok, meta = depo
    ilk = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    (kok / "README.md").write_text("yeni\n", encoding="utf-8")
    _commit_hepsi(kok, "ikinci")
    ikinci = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, ikinci + "\n")
    _exe_paketi(kok, ikinci + "\n")
    once = meta.read_text(encoding="utf-8")
    guncelle_mod = _guncelle_mod()

    assert guncelle_mod.main(["--repo", str(kok), "--dry-run"]) == 0
    cikti = capsys.readouterr().out
    assert f"appimage: {ilk} -> {ikinci}" in cikti
    assert f"exe: {ilk} -> {ikinci}" in cikti
    assert meta.read_text(encoding="utf-8") == once


def test_meta_guncelle_paket_yoksa_atlar_meta_degismez(depo):
    kok, meta = depo
    once = meta.read_text(encoding="utf-8")
    guncelle_mod = _guncelle_mod()
    sonuc = guncelle_mod.guncelle(kok, meta)
    assert len(sonuc) == 1 and "zaten güncel" in sonuc[0], sonuc
    assert meta.read_text(encoding="utf-8") == once


def test_meta_guncelle_tek_paket_gunceller(depo):
    """Sadece AppImage paketi varsa meta yalnız AppImage'ı günceller."""
    kok, meta = depo
    ilk = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    (kok / "README.md").write_text("yeni\n", encoding="utf-8")
    _commit_hepsi(kok, "ikinci")
    ikinci = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, ikinci + "\n")

    guncelle_mod = _guncelle_mod()
    sonuc = guncelle_mod.guncelle(kok, meta)
    assert len(sonuc) == 1, sonuc
    assert f"appimage={ikinci}" in sonuc[0] and f"exe={ilk}" in sonuc[0]
    veri = _meta_oku(meta)
    assert veri["appimage"]["commit"] == ikinci
    assert veri["exe"]["commit"] == ilk


def test_meta_guncelle_build_commit_yoksa_hata_meta_degismez(depo):
    kok, meta = depo
    once = meta.read_text(encoding="utf-8")
    _appimage_paketi(kok, None)
    _exe_paketi(kok, None)
    guncelle_mod = _guncelle_mod()
    hatalar = guncelle_mod.guncelle(kok, meta)
    assert len(hatalar) == 2
    assert all("BUILD-COMMIT yok" in h for h in hatalar)
    assert meta.read_text(encoding="utf-8") == once


def test_meta_guncelle_sahte_veya_ilerdeki_commit_reddedilir(depo):
    """Paketteki commit gerçek değilse ya da HEAD'in ilerisindeyse meta yazılmaz."""
    kok, meta = depo
    guncelle_mod = _guncelle_mod()
    once = meta.read_text(encoding="utf-8")

    # 1) Sahte commit: gerçek bir git commit'i değil.
    _appimage_paketi(kok, "deadbee\n")
    _exe_paketi(kok, "deadbee\n")
    hatalar = guncelle_mod.guncelle(kok, meta)
    assert len(hatalar) == 2
    assert all("gerçek bir git commit değil" in h for h in hatalar)
    assert meta.read_text(encoding="utf-8") == once

    # 2) HEAD'in ilerisindeki commit (başka dalda kalmış).
    _git(kok, "checkout", "-q", "-b", "yan")
    (kok / "README.md").write_text("yan dal\n", encoding="utf-8")
    _git(kok, "add", "README.md")
    _git(kok, "commit", "-q", "-m", "yan dal")
    yan = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _git(kok, "checkout", "-q", "-")
    _appimage_paketi(kok, yan + "\n")
    _exe_paketi(kok, yan + "\n")
    hatalar = guncelle_mod.guncelle(kok, meta)
    assert len(hatalar) == 2
    assert all("HEAD'in atası değil" in h for h in hatalar)
    assert meta.read_text(encoding="utf-8") == once


def test_meta_guncelle_gecersiz_toml_hata_meta_degismez(depo, capsys):
    kok, meta = depo
    bozuk = "[appimage\ncommit = x\n"
    meta.write_text(bozuk, encoding="utf-8")
    guncelle_mod = _guncelle_mod()
    with pytest.raises(ValueError, match="meta okunamadı"):
        guncelle_mod.guncelle(kok, meta)
    assert guncelle_mod.main(["--repo", str(kok)]) == 1
    assert "HATA:" in capsys.readouterr().err
    assert meta.read_text(encoding="utf-8") == bozuk


def test_meta_guncelle_bozuk_yeniden_yazim_diske_yazilmaz(depo, monkeypatch):
    """Yeniden yazım doğrulanamazsa os.replace çağrılmaz, meta değişmez."""
    kok, meta = depo
    ilk = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    (kok / "README.md").write_text("yeni\n", encoding="utf-8")
    _commit_hepsi(kok, "ikinci")
    ikinci = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, ikinci + "\n")
    _exe_paketi(kok, ikinci + "\n")
    once = meta.read_text(encoding="utf-8")
    guncelle_mod = _guncelle_mod()

    # 1) Geçersiz TOML
    monkeypatch.setattr(guncelle_mod, "_commit_satirlarini_degistir",
                        lambda metin, yeni: "[bozuk\n")
    with pytest.raises(ValueError, match="yeni meta geçerli TOML değil"):
        guncelle_mod.guncelle(kok, meta)
    assert meta.read_text(encoding="utf-8") == once

    # 2) Geçerli TOML ama hedef commit yanlış
    yanlis = (
        "[appimage]\n"
        f'commit = "{ilk}"\n'
        'kaynak = ["src"]\n'
        "[exe]\n"
        f'commit = "{ilk}"\n'
        'kaynak = ["src"]\n'
    )
    monkeypatch.setattr(guncelle_mod, "_commit_satirlarini_degistir",
                        lambda metin, yeni: yanlis)
    with pytest.raises(ValueError, match="yeni meta doğrulanamadı"):
        guncelle_mod.guncelle(kok, meta)
    assert meta.read_text(encoding="utf-8") == once


def test_meta_guncelle_yorum_ve_kaynaklari_korur(depo):
    kok, meta = depo
    ilk = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    meta.write_text(
        "# başlık yorumu\n"
        "[appimage]\n"
        f'commit = "{ilk}"\n'
        "kaynak = [\n"
        '    "src",\n'
        '    "scripts/ekstra.txt",\n'
        "]\n\n"
        "# ikinci yorum\n"
        "[exe]\n"
        f'commit = "{ilk}"\n'
        'kaynak = ["src", "Dockerfile.exe"]\n',
        encoding="utf-8",
    )
    (kok / "README.md").write_text("yeni\n", encoding="utf-8")
    _commit_hepsi(kok, "ikinci")
    ikinci = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, ikinci + "\n")
    _exe_paketi(kok, ikinci + "\n")

    guncelle_mod = _guncelle_mod()
    sonuc = guncelle_mod.guncelle(kok, meta)
    assert len(sonuc) == 1 and ikinci in sonuc[0], sonuc
    yeni = meta.read_text(encoding="utf-8")
    assert "# başlık yorumu" in yeni
    assert "# ikinci yorum" in yeni
    assert '"scripts/ekstra.txt"' in yeni
    assert 'kaynak = ["src", "Dockerfile.exe"]' in yeni
    veri = _meta_oku(meta)
    assert veri["appimage"]["commit"] == ikinci
    assert veri["appimage"]["kaynak"] == ["src", "scripts/ekstra.txt"]
    assert veri["exe"]["kaynak"] == ["src", "Dockerfile.exe"]
    assert list(meta.parent.glob("*.tmp")) == []


def test_meta_guncelle_git_deposunda_head_yoksa_hata(tmp_path):
    """Git deposu var ama HEAD yoksa sahte kabul edilmez; meta yazılmaz."""
    kok = tmp_path / "bosdepo"
    kok.mkdir()
    _git(kok, "init", "-q")
    meta = kok / "dogrulama" / "derleme-meta.toml"
    meta.parent.mkdir()
    meta.write_text(
        '[appimage]\ncommit = "abc1234"\nkaynak = ["src"]\n'
        '[exe]\ncommit = "abc1234"\nkaynak = ["src"]\n',
        encoding="utf-8",
    )
    _appimage_paketi(kok, "abc1234\n")
    _exe_paketi(kok, "abc1234\n")
    once = meta.read_text(encoding="utf-8")
    guncelle_mod = _guncelle_mod()
    hatalar = guncelle_mod.guncelle(kok, meta)
    assert len(hatalar) == 2
    assert all("HEAD çözülemiyor" in h for h in hatalar)
    assert meta.read_text(encoding="utf-8") == once
