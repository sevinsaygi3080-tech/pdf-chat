"""aday-160: AppImage duman testi betigi (en sade bicim).

Kapsam yalniz betigin kendi mantigi: yol bulma, eksik dosya kodu,
.sha256 saglamasi, komut secimi (xvfb/atla) ve cikis kodu. Gercek
AppImage derlemesi YAPILMAZ; alt surec sahte fonksiyonla temsil edilir.
"""

import hashlib
import importlib.util
import subprocess
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
BETIK = KOK / "scripts" / "appimage_duman.py"


def _yukle():
    spec = importlib.util.spec_from_file_location("appimage_duman", BETIK)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def mod():
    return _yukle()


def _sahte_appimage(tmp_path, icerik=b"paket", sidecar=True, dogru=True):
    p = tmp_path / "pdf-chat-9.9.9-x86_64.AppImage"
    p.write_bytes(icerik)
    p.chmod(0o755)
    if sidecar:
        ozet = hashlib.sha256(icerik if dogru else b"baska").hexdigest()
        (tmp_path / (p.name + ".sha256")).write_text(f"{ozet}  {p.name}\n",
                                                     encoding="utf-8")
    return p


def test_160_dosya_yok_kodu_2(mod, tmp_path):
    assert mod.main([str(tmp_path / "yok.AppImage")]) == 2


def test_160_dosya_yok_atla_kodu_0(mod, tmp_path):
    assert mod.main([str(tmp_path / "yok.AppImage"), "--skip-if-missing"]) == 0


def test_160_sha_uydurmuyorsa_kalir(mod, tmp_path, monkeypatch):
    p = _sahte_appimage(tmp_path, dogru=False)
    cagrildi = []
    monkeypatch.setattr(mod, "_kos", lambda *a, **k: cagrildi.append(a) or True)
    assert mod.main([str(p)]) == 1
    assert cagrildi == []          # bozuk paket kosulmaz


def test_160_self_test_ve_gui_kosar(mod, tmp_path, monkeypatch):
    p = _sahte_appimage(tmp_path)
    komutlar = []

    def _kos(cmd, env, timeout, ad):
        komutlar.append((ad, cmd, env))
        return True

    monkeypatch.setattr(mod, "_kos", _kos)
    monkeypatch.setenv("DISPLAY", ":99")
    monkeypatch.setattr(mod.shutil, "which", lambda ad: None)
    assert mod.main([str(p), "--gui", "required"]) == 0
    adlar = [a for a, _c, _e in komutlar]
    assert adlar == ["self-test", "gui-self-test"]
    ilk = komutlar[0][1]
    assert ilk[0] == str(p) and ilk[1] == "--self-test"
    # gecici veri klasorleri ortamda; gercek ev dizini kullanilmaz
    env = komutlar[0][2]
    assert env["APPIMAGE_EXTRACT_AND_RUN"] == "1"
    assert "pdfchat-duman-" in env["PDFCHAT_DATA_DIR"]


def test_160_ev_dizini_gercek_ev_degil(mod, tmp_path, monkeypatch):
    """Ev dizini gecici olmali: gercek evdeki eski veri sorusu acilmasin."""
    p = _sahte_appimage(tmp_path)
    gorulen = {}
    monkeypatch.setattr(mod, "_kos",
                        lambda cmd, env, timeout, ad: gorulen.update(env) or True)
    monkeypatch.setenv("DISPLAY", ":99")
    assert mod.main([str(p)]) == 0
    assert gorulen["HOME"] != str(Path.home())
    assert gorulen["HOME"].startswith(gorulen["TMPDIR"])
    assert gorulen["XDG_CONFIG_HOME"].startswith(gorulen["HOME"])
    assert gorulen["XDG_DATA_HOME"].startswith(gorulen["HOME"])


def test_160_gui_skip_ve_xvfb(mod, tmp_path, monkeypatch):
    p = _sahte_appimage(tmp_path)
    komutlar = []
    monkeypatch.setattr(mod, "_kos",
                        lambda cmd, env, timeout, ad: komutlar.append(ad) or True)
    monkeypatch.delenv("DISPLAY", raising=False)
    assert mod.main([str(p), "--gui", "skip"]) == 0
    assert komutlar == ["self-test"]

    komutlar.clear()
    monkeypatch.setattr(mod.shutil, "which", lambda ad: "/usr/bin/xvfb-run")
    assert mod.main([str(p), "--gui", "required"]) == 0
    assert komutlar == ["self-test", "gui-self-test"]


def test_160_gui_gercek_ekrani_kullanmaz(mod, tmp_path, monkeypatch):
    """xvfb-run varsa GUI sanal ekranda kosar; DISPLAY alt surece gecmez."""
    p = _sahte_appimage(tmp_path)
    komutlar = []

    def _kos(cmd, env, timeout, ad):
        komutlar.append((ad, cmd, env))
        return True

    monkeypatch.setattr(mod, "_kos", _kos)
    monkeypatch.setattr(mod.shutil, "which", lambda ad: "/usr/bin/xvfb-run")
    monkeypatch.setenv("DISPLAY", ":0")
    assert mod.main([str(p), "--gui", "required"]) == 0
    ad, cmd, env = komutlar[-1]
    assert ad == "gui-self-test"
    assert cmd[:2] == ["xvfb-run", "-a"]
    assert cmd[-1] == "--gui-self-test"
    assert "DISPLAY" not in env


def test_160_gui_yoksa_required_kalir(mod, tmp_path, monkeypatch):
    p = _sahte_appimage(tmp_path)
    monkeypatch.setattr(mod, "_kos", lambda *a, **k: True)
    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.setattr(mod.shutil, "which", lambda ad: None)
    assert mod.main([str(p), "--gui", "required"]) == 1
    assert mod.main([str(p), "--gui", "auto"]) == 0


def test_160_temizle_artik_klasoru_siler(mod, tmp_path):
    """_temizle: var olan agaci siler, yoksa hata vermez (gecikmeli yazim yolu)."""
    derin = tmp_path / "a" / "b" / "c"
    derin.mkdir(parents=True)
    (derin / "dosya").write_text("x", encoding="utf-8")
    mod._temizle(tmp_path / "a", deneme=1)
    assert not (tmp_path / "a").exists()
    mod._temizle(tmp_path / "yok", deneme=1)   # hata vermemeli


def test_160_temp_dir_ve_tmpdir_ayni(mod, tmp_path, monkeypatch):
    """Acma alani --temp-dir altinda; alt surec TMPDIR'i de orayi gosterir."""
    p = _sahte_appimage(tmp_path)
    istenen = tmp_path / "calisma"
    istenen.mkdir()
    gorulen = {}

    def _kos(cmd, env, timeout, ad):
        gorulen["env"] = env
        gorulen["kok"] = str(Path(env["TMPDIR"]).parent)
        return True

    monkeypatch.setattr(mod, "_kos", _kos)
    monkeypatch.setenv("DISPLAY", ":99")
    assert mod.main([str(p), "--temp-dir", str(istenen)]) == 0
    assert gorulen["kok"] == str(istenen)
    assert gorulen["env"]["TMPDIR"].startswith(str(istenen))
    assert gorulen["env"]["PDFCHAT_DATA_DIR"].startswith(str(istenen))

    # Varsayilan calisma koku dist/ disinda olmali: kesilen kosum kalintisi
    # tazelik kapisini kirmasin.
    dist = tmp_path / "depo" / "dist"
    dist.mkdir(parents=True)
    p2 = _sahte_appimage(dist)
    gorulen2 = {}
    monkeypatch.setattr(mod, "_kos",
                        lambda cmd, env, timeout, ad: gorulen2.update(env) or True)
    assert mod.main([str(p2), "--gui", "skip"]) == 0
    assert not Path(gorulen2["TMPDIR"]).is_relative_to(dist)


def test_160_eski_duman_klasorleri_temizlenir(mod, tmp_path, monkeypatch):
    """Kesilen kosumdan kalan pdfchat-duman-* silinir; baska klasore dokunulmaz."""
    p = _sahte_appimage(tmp_path)
    istenen = tmp_path / "calisma"
    eski = istenen / "pdfchat-duman-eski"
    eski.mkdir(parents=True)
    (eski / "artik").write_text("x", encoding="utf-8")
    baska = istenen / "baska"
    baska.mkdir()
    monkeypatch.setattr(mod, "_kos", lambda *a, **k: True)
    monkeypatch.setenv("DISPLAY", ":99")
    assert mod.main([str(p), "--temp-dir", str(istenen), "--gui", "skip"]) == 0
    assert list(istenen.glob("pdfchat-duman-*")) == []
    assert baska.is_dir()


def test_160_kos_hata_kodu_uzun_cikti_kesilmez(mod, tmp_path):
    """_kos: sifir-disi cikis False doner; timeout False doner."""
    import sys
    r = mod._kos([sys.executable, "-c", "raise SystemExit(3)"], {}, 60, "deneme")
    assert r is False
    r2 = mod._kos([sys.executable, "-c", "import time; time.sleep(3)"],
                  {}, 1, "yavas")
    assert r2 is False


def test_160_ci_yerel_betigi_adimi_cagirir():
    ci = (KOK / "scripts" / "ci_yerel.sh").read_text(encoding="utf-8")
    assert "scripts/appimage_duman.py --skip-if-missing" in ci


def test_160_yerel_betigi_tazelik_adimini_erken_cagirir():
    metin = (KOK / "scripts" / "test_yerel.sh").read_text(encoding="utf-8")
    komut = "python3 scripts/appimage_duman.py --freshness-only --skip-if-missing"
    assert komut in metin
    # Ucuz adim: venv kurulumu ve pytest'ten once kosar.
    assert metin.index(komut) < metin.index('if [ ! -x ".venv/bin/python" ]')
    assert metin.index(komut) < metin.index('exec "$PDFCHAT_PYTHON" -m pytest')


def test_160_tazelik_only_duman_kosmaz(mod, tmp_path, monkeypatch):
    """--freshness-only: yalniz tazelik denetimi; duman adimlari kosmaz."""
    p = _sahte_appimage(tmp_path, sidecar=False)
    cagrildi = []
    monkeypatch.setattr(mod, "_kos", lambda *a, **k: cagrildi.append(a) or True)
    monkeypatch.setattr(mod, "_bayat_mi", lambda *a, **k: "bayat: eski paket")
    assert mod.main([str(p), "--freshness-only"]) == 1
    monkeypatch.setattr(mod, "_bayat_mi", lambda *a, **k: None)
    assert mod.main([str(p), "--freshness-only"]) == 0
    assert cagrildi == []


def test_160_bayatsa_duman_baslamadan_kalir(mod, tmp_path, monkeypatch):
    """Bayat paket: _bayat_mi aciklama donerse duman kosulmadan 1 doner."""
    p = _sahte_appimage(tmp_path)
    cagrildi = []
    monkeypatch.setattr(mod, "_bayat_mi", lambda *a, **k: "bayat: eski paket")
    monkeypatch.setattr(mod, "_kos", lambda *a, **k: cagrildi.append(a) or True)
    assert mod.main([str(p)]) == 1
    assert cagrildi == []          # bayat paket kosulmaz


def test_160_taze_paket_dumana_gecer(mod, tmp_path, monkeypatch):
    p = _sahte_appimage(tmp_path)
    monkeypatch.setattr(mod, "_bayat_mi", lambda *a, **k: None)
    monkeypatch.setattr(mod, "_kos", lambda *a, **k: True)
    monkeypatch.setenv("DISPLAY", ":99")
    assert mod.main([str(p), "--gui", "skip"]) == 0


def test_160_betik_derleme_yapmaz():
    kaynak = BETIK.read_text(encoding="utf-8")
    for yasak in ("appdir_builder", "docker build", "appimagetool"):
        assert yasak not in kaynak


def _sahte_git(mod, tmp_path, kodlar, src_degisimi=""):
    """subprocess.run sahte: merge-base kodlari sirasiyla; digerleri 0."""
    sira = iter(kodlar)

    class _R:
        def __init__(self, rc, out=""):
            self.returncode = rc
            self.stdout = out

    def _run(cmd, **kw):
        if "merge-base" in cmd:
            return _R(next(sira))
        if "log" in cmd and kw.get("text"):
            return _R(0, src_degisimi)
        return _R(0, "41ddf08\n")

    return _run


def test_160_bilinmeyen_damga_bayat(mod, tmp_path, monkeypatch):
    """Bilinmeyen BUILD-COMMIT (exit 128) tazelik kaniti sayilmaz."""
    p = _sahte_appimage(tmp_path)
    monkeypatch.setattr(mod, "_build_commit_pakette", lambda a: "deadbeef")
    monkeypatch.setattr(mod.shutil, "which", lambda ad: "git")
    monkeypatch.setattr(mod.subprocess, "run", _sahte_git(mod, tmp_path, [128]))
    aciklama = mod._bayat_mi(p, tmp_path)
    assert aciklama is not None
    assert "deadbeef" in aciklama and "bulunamadi" in aciklama


def test_160_git_hata_bayat(mod, tmp_path, monkeypatch):
    """git karsilastirmasi yapilamazsa da bayat sayilir (sessiz gecis yok)."""
    p = _sahte_appimage(tmp_path)
    monkeypatch.setattr(mod, "_build_commit_pakette", lambda a: "abc1234")
    monkeypatch.setattr(mod.shutil, "which", lambda ad: "git")

    def _patla(cmd, **kw):
        raise OSError("git yok")

    monkeypatch.setattr(mod.subprocess, "run", _patla)
    aciklama = mod._bayat_mi(p, tmp_path)
    assert aciklama is not None and "yapilamadi" in aciklama


def test_160_atas_damga_taze(mod, tmp_path, monkeypatch):
    """HEAD, damganin torunu ve sonrasi src/ degisimi yoksa tazedir."""
    p = _sahte_appimage(tmp_path)
    monkeypatch.setattr(mod, "_build_commit_pakette", lambda a: "abc1234")
    monkeypatch.setattr(mod.shutil, "which", lambda ad: "git")
    monkeypatch.setattr(mod.subprocess, "run", _sahte_git(mod, tmp_path, [0], src_degisimi=""))
    assert mod._bayat_mi(p, tmp_path) is None


def test_160_damga_sonrasi_src_bayat(mod, tmp_path, monkeypatch):
    """Damga atasi olsa da sonrasi src/ degisimi paketi bayat yapar."""
    p = _sahte_appimage(tmp_path)
    monkeypatch.setattr(mod, "_build_commit_pakette", lambda a: "abc1234")
    monkeypatch.setattr(mod.shutil, "which", lambda ad: "git")
    monkeypatch.setattr(mod.subprocess, "run",
                         _sahte_git(mod, tmp_path, [0], src_degisimi="f83a936\n698bbd3\n"))
    aciklama = mod._bayat_mi(p, tmp_path)
    assert aciklama is not None
    assert "abc1234" in aciklama and "src/" in aciklama and "2 commit" in aciklama
