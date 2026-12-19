"""artefakt_tazelik.py: izlenen derleme meta verisi ile kaynak uyumu."""
from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
BETIK = KOK / "scripts" / "artefakt_tazelik.py"
CI_YEREL = (KOK / "scripts" / "ci_yerel.sh").read_text(encoding="utf-8")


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


def test_temiz_agac_gecer(mod, depo):
    kok, meta = depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, commit + "\n")
    _exe_paketi(kok, commit + "\n")
    assert mod.kontrol(kok, meta) == []
    assert mod.main(["--repo", str(kok)]) == 0


def test_kaydedilmemis_kaynak_degisikligi_kirmizi(mod, depo):
    kok, meta = depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, commit + "\n")
    _exe_paketi(kok, commit + "\n")
    (kok / "src" / "app.py").write_text("x = 2\n", encoding="utf-8")
    hatalar = mod.kontrol(kok, meta)
    assert len(hatalar) == 2  # appimage + exe
    assert all("kaydedilmemiş" in h and "src/app.py" in h for h in hatalar)
    assert mod.main(["--repo", str(kok)]) == 1


def test_izlenmeyen_kaynak_dosyasi_kirmizi(mod, depo):
    kok, meta = depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, commit + "\n")
    _exe_paketi(kok, commit + "\n")
    (kok / "src" / "yeni.py").write_text("y = 1\n", encoding="utf-8")
    hatalar = mod.kontrol(kok, meta)
    assert len(hatalar) == 2
    assert all("src/yeni.py" in h for h in hatalar)


def test_meta_sonrasi_kaynak_commit_i_kirmizi(mod, depo):
    kok, meta = depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, commit + "\n")
    _exe_paketi(kok, commit + "\n")
    (kok / "src" / "app.py").write_text("x = 3\n", encoding="utf-8")
    _commit_hepsi(kok, "kaynak degisti")
    hatalar = mod.kontrol(kok, meta)
    assert len(hatalar) == 2
    assert all("src/app.py" in h for h in hatalar)


def test_kaynak_disi_degisiklik_gecer(mod, depo):
    kok, meta = depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, commit + "\n")
    _exe_paketi(kok, commit + "\n")
    (kok / "README.md").write_text("yeni doc\n", encoding="utf-8")
    _commit_hepsi(kok, "sadece doc")
    (kok / "README.md").write_text("kaydedilmemis doc\n", encoding="utf-8")
    assert mod.kontrol(kok, meta) == []


def test_bilinmeyen_meta_commit_i_kirmizi(mod, depo):
    kok, _ = depo
    meta_yolu = kok / "dogrulama" / "derleme-meta.toml"
    meta_yolu.write_text(
        '[appimage]\ncommit = "deadbee"\nkaynak = ["src"]\n'
        '[exe]\ncommit = "deadbee"\nkaynak = ["src"]\n',
        encoding="utf-8",
    )
    hatalar = mod.kontrol(kok, meta_yolu)
    assert len(hatalar) == 4
    assert all("bulunamadı" in h or "paket yok" in h for h in hatalar)
    assert sum("bulunamadı" in h for h in hatalar) == 2
    assert sum("paket yok" in h for h in hatalar) == 2


def test_exe_gomulu_commit_okunur(mod, tmp_path):
    exe = tmp_path / "pdfchat_exe"
    (exe / "_internal").mkdir(parents=True)
    (exe / "pdf-chat.exe").write_bytes(b"")
    assert mod.exe_gomulu_commit(exe) is None
    (exe / "_internal" / "BUILD-COMMIT").write_text("abc1234\n", encoding="utf-8")
    assert mod.exe_gomulu_commit(exe / "pdf-chat.exe") == "abc1234"










































def _exe_paketi(kok, icerik):
    exe = kok / "dist" / "pdfchat_exe"
    (exe / "_internal").mkdir(parents=True, exist_ok=True)
    (exe / "pdf-chat.exe").write_bytes(b"")
    if icerik is None:
        (exe / "_internal" / "BUILD-COMMIT").unlink(missing_ok=True)
    else:
        (exe / "_internal" / "BUILD-COMMIT").write_text(icerik, encoding="utf-8")
    return exe


def test_meta_ile_gomulu_commit_uyusursa_gecer(mod, depo):
    kok, meta = depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _exe_paketi(kok, commit + "\n")
    _appimage_paketi(kok, commit + "\n")
    assert mod.kontrol(kok, meta) == []
    assert mod.main(["--repo", str(kok)]) == 0


def test_gomulu_commit_meta_ile_uyusmazsa_kirmizi(mod, depo):
    kok, meta = depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _exe_paketi(kok, "abc1234\n")
    _appimage_paketi(kok, commit + "\n")
    hatalar = mod.kontrol(kok, meta)
    assert len(hatalar) == 1
    assert "gömülü" in hatalar[0] and "abc1234" in hatalar[0]
    assert mod.main(["--repo", str(kok)]) == 1


def test_exe_paketinde_commit_yoksa_kirmizi(mod, depo):
    kok, meta = depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, commit + "\n")
    exe = kok / "dist" / "pdfchat_exe"
    (exe / "_internal").mkdir(parents=True)
    (exe / "pdf-chat.exe").write_bytes(b"")
    hatalar = mod.kontrol(kok, meta)
    assert len(hatalar) == 1
    assert "BUILD-COMMIT yok" in hatalar[0]


def test_exe_derlemesi_commit_gomger():
    shell = (KOK / "pdf-chat.sh").read_text(encoding="utf-8")
    govde = shell[shell.index("exe_derle() {"):shell.index("mingw_derle() {")]
    assert "PDFCHAT_BUILD_COMMIT=" in govde
    assert "scripts/pdfchat_exe.spec" in govde
    spec = (KOK / "scripts" / "pdfchat_exe.spec").read_text(encoding="utf-8")
    assert "PDFCHAT_BUILD_COMMIT" in spec
    assert 'datas.append((_bc_yol, "."))' in spec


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


def _appimage_paketi(kok, icerik):
    dist = kok / "dist"
    dist.mkdir(exist_ok=True)
    appimage = dist / "pdf-chat-test-x86_64.AppImage"
    appimage.write_text(_FAKE_APPIMAGE_SCRIPT, encoding="utf-8")
    appimage.chmod(0o755)
    sidecar = dist / "pdf-chat-test-x86_64.AppImage.commit"
    if icerik is None:
        sidecar.unlink(missing_ok=True)
    else:
        sidecar.write_text(icerik, encoding="utf-8")
    return appimage


def test_appimage_gomulu_commit_okunur(mod, tmp_path):
    appimage = _appimage_paketi(tmp_path, None)
    assert mod.appimage_gomulu_commit(appimage) is None
    (tmp_path / "dist" / "pdf-chat-test-x86_64.AppImage.commit").write_text(
        "abc1234\n", encoding="utf-8")
    assert mod.appimage_gomulu_commit(appimage) == "abc1234"


def test_appimage_meta_ile_gomulu_commit_uyusursa_gecer(mod, depo):
    kok, meta = depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, commit + "\n")
    _exe_paketi(kok, commit + "\n")
    assert mod.kontrol(kok, meta) == []
    assert mod.main(["--repo", str(kok)]) == 0


def test_appimage_gomulu_commit_meta_ile_uyusmazsa_kirmizi(mod, depo):
    kok, meta = depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, "abc1234\n")
    _exe_paketi(kok, commit + "\n")
    hatalar = mod.kontrol(kok, meta)
    assert len(hatalar) == 1
    assert "gömülü" in hatalar[0] and "abc1234" in hatalar[0]
    assert mod.main(["--repo", str(kok)]) == 1


def test_appimage_paketinde_commit_yoksa_kirmizi(mod, depo):
    kok, meta = depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, None)
    _exe_paketi(kok, commit + "\n")
    hatalar = mod.kontrol(kok, meta)
    assert len(hatalar) == 1
    assert "BUILD-COMMIT yok" in hatalar[0]


def test_paket_yoksa_kirmizi(mod, depo):
    kok, meta = depo
    hatalar = mod.kontrol(kok, meta)
    assert len(hatalar) == 2  # appimage + exe
    assert all("paket yok" in h for h in hatalar)
    assert mod.main(["--repo", str(kok)]) == 1


def test_rapor_modu_yazdirir(mod, depo):
    kok, meta = depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, commit + "\n")
    _exe_paketi(kok, commit + "\n")
    rapor = mod.rapor(kok, meta)
    assert "[appimage]" in rapor
    assert "[exe]" in rapor
    assert "meta commit: " in rapor
    assert "kaynak diff: yok" in rapor
    assert "çalışma ağacı: temiz" in rapor
    assert "paket: " in rapor
    assert "gömülü commit: " in rapor
    # --report flag prints rapor and exits 0
    assert mod.main(["--repo", str(kok), "--report"]) == 0


def test_ci_yerel_baglantisi_var():
    assert "scripts/artefakt_tazelik.py" in CI_YEREL
    assert "_ci_kaydet artefakt-tazeligi" in CI_YEREL
    satirlar = CI_YEREL.splitlines()
    idx = next(i for i, s in enumerate(satirlar)
               if "scripts/artefakt_tazelik.py" in s)
    assert satirlar[idx + 1].strip().startswith("_ci_kaydet artefakt-tazeligi 0")
    assert "exit 1" in "\n".join(satirlar[idx:idx + 5])
