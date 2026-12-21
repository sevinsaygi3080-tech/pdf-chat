"""artefakt_tazelik.py: izlenen derleme meta verisi ile kaynak uyumu."""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
BETIK = KOK / "scripts" / "artefakt_tazelik.py"
META_GUNCELLEME_BETIK = KOK / "scripts" / "derleme_meta_guncelle.py"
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


def _kaynak_degistir_ve_commit_et(kok, icerik, mesaj):
    """Kaynak dosyasını değiştirip commit eder; paketler eski commit'te kalır."""
    (kok / "src" / "app.py").write_text(icerik, encoding="utf-8")
    _commit_hepsi(kok, mesaj)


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


def test_meta_sonrasi_kaynak_commit_i_uyari(mod, depo, capsys):
    """Meta commit HEAD'in gerisinde: sert hata değil, uyarı (exit 0)."""
    kok, meta = depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, commit + "\n")
    _exe_paketi(kok, commit + "\n")
    _kaynak_degistir_ve_commit_et(kok, "x = 3\n", "kaynak degisti")
    hatalar, uyarilar = mod.denetle(kok, meta)
    assert hatalar == []
    assert len(uyarilar) == 2
    assert all("meta commit" in u and "gerisinde" in u and "src/app.py" in u
               for u in uyarilar)
    assert mod.main(["--repo", str(kok)]) == 0
    cikti = capsys.readouterr()
    assert "UYARI:" in cikti.err
    assert "yeniden derleyin" in cikti.err
    assert "derleme_meta_guncelle.py" in cikti.err
    assert "KIRMIZI" not in cikti.err


def test_strict_modu_drift_uyarisini_kirmizi_yapar(mod, depo, capsys):
    """--strict: drift uyarısı varken exit 1; temiz depoda exit 0."""
    kok, meta = depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, commit + "\n")
    _exe_paketi(kok, commit + "\n")
    assert mod.main(["--repo", str(kok), "--strict"]) == 0
    _kaynak_degistir_ve_commit_et(kok, "x = 3\n", "kaynak degisti")
    assert mod.main(["--repo", str(kok), "--strict"]) == 1
    err = capsys.readouterr().err
    assert "UYARI:" in err
    assert "KIRMIZI (--strict)" in err



def test_json_ciktisi_durumlari_ve_exit_kodunu_verir(mod, depo, capsys):
    """--json: temiz, drift (normal/strict) ve sert hata için JSON döndürür."""
    kok, _ = depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, commit + "\n")
    _exe_paketi(kok, commit + "\n")

    assert mod.main(["--repo", str(kok), "--json"]) == 0
    veri = json.loads(capsys.readouterr().out)
    assert veri == {"status": "ok", "strict": False,
                    "errors": [], "warnings": []}

    _kaynak_degistir_ve_commit_et(kok, "x = 3\n", "drift")
    assert mod.main(["--repo", str(kok), "--json"]) == 0
    veri = json.loads(capsys.readouterr().out)
    assert veri["status"] == "warning" and len(veri["warnings"]) == 2

    assert mod.main(["--repo", str(kok), "--json", "--strict"]) == 1
    cikti = capsys.readouterr()
    veri = json.loads(cikti.out)
    assert veri["status"] == "warning" and veri["strict"] is True
    assert veri["errors"] == [] and cikti.err == ""

    (kok / "src" / "app.py").write_text("x = 4\n", encoding="utf-8")
    assert mod.main(["--repo", str(kok), "--json"]) == 1
    veri = json.loads(capsys.readouterr().out)
    assert veri["status"] == "error" and len(veri["errors"]) == 2


def test_json_strict_sureci_json_ile_exit_kodunu_uyumlu_verir(depo):
    """Sürüm kontrolü komutu: --json --strict JSON ve exit kodu tutarlı."""
    kok, meta = depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, commit + "\n")
    _exe_paketi(kok, commit + "\n")

    def calistir():
        return subprocess.run(
            [sys.executable, str(BETIK), "--repo", str(kok),
             "--meta", str(meta), "--json", "--strict"],
            capture_output=True, text=True, check=False,
        )

    sonuc = calistir()
    veri = json.loads(sonuc.stdout)
    assert sonuc.returncode == 0
    assert veri == {"status": "ok", "strict": True,
                    "errors": [], "warnings": []}
    assert sonuc.stderr == ""

    _kaynak_degistir_ve_commit_et(kok, "x = 3\n", "kaynak degisti")
    sonuc = calistir()
    veri = json.loads(sonuc.stdout)
    assert sonuc.returncode == 1
    assert veri["status"] == "warning" and veri["errors"] == []
    assert len(veri["warnings"]) == 2
    assert sonuc.stderr == ""

    (kok / "src" / "app.py").write_text("x = 4\n", encoding="utf-8")
    sonuc = calistir()
    veri = json.loads(sonuc.stdout)
    assert sonuc.returncode == 1
    assert veri["status"] == "error" and len(veri["errors"]) == 2
    assert sonuc.stderr == ""


def test_meta_commit_atasi_degilse_sert_hata(mod, depo, capsys):
    """Başka dalda kalmış meta commit: uyarı değil, sert hata (exit 1)."""
    kok, meta = depo
    _git(kok, "checkout", "-q", "-b", "yan")
    (kok / "README.md").write_text("yan dal\n", encoding="utf-8")
    _git(kok, "add", "README.md")
    _git(kok, "commit", "-q", "-m", "yan dal")
    yan = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _git(kok, "checkout", "-q", "-")
    meta.write_text(
        "[appimage]\n"
        f'commit = "{yan}"\n'
        'kaynak = ["src"]\n'
        "[exe]\n"
        f'commit = "{yan}"\n'
        'kaynak = ["src"]\n',
        encoding="utf-8",
    )
    _appimage_paketi(kok, yan + "\n")
    _exe_paketi(kok, yan + "\n")
    hatalar, uyarilar = mod.denetle(kok, meta)
    assert len(hatalar) == 2
    assert all("HEAD" in h and "içinde değil" in h for h in hatalar)
    assert uyarilar == []
    assert mod.main(["--repo", str(kok)]) == 1
    assert "HATA:" in capsys.readouterr().err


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


def test_appimage_gomulu_commit_okunur(mod, tmp_path):
    appimage = _appimage_paketi(tmp_path, None)
    assert mod.appimage_gomulu_commit(appimage) is None
    (tmp_path / "dist" / "pdf-chat-test-x86_64.AppImage.commit").write_text(
        "abc1234\n", encoding="utf-8")
    assert mod.appimage_gomulu_commit(appimage) == "abc1234"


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
    assert "meta durum: güncel" in rapor
    assert "kaynak diff: yok" in rapor
    assert "çalışma ağacı: temiz" in rapor
    assert "paket: " in rapor
    assert "gömülü commit: " in rapor
    # --report flag prints rapor and exits 0
    assert mod.main(["--repo", str(kok), "--report"]) == 0


def test_rapor_drift_uyarisi_gosterir(mod, depo):
    """--report, meta commit HEAD'in gerisindeyken drift uyarısını yazar."""
    kok, meta = depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, commit + "\n")
    _exe_paketi(kok, commit + "\n")
    _kaynak_degistir_ve_commit_et(kok, "x = 4\n", "drift")
    rapor = mod.rapor(kok, meta)
    assert rapor.count("UYARI — meta commit") == 2
    assert rapor.count("kaynak diff (meta commit'ten sonra): src/app.py") == 2
    assert mod.main(["--repo", str(kok), "--report"]) == 0


def _kapsar(kaynak, yol):
    """Yol, kaynak listesindeki bir yolun kendisi veya altında mı?"""
    return any(yol == k or yol.startswith(k.rstrip("/") + "/") for k in kaynak)


def test_kaynak_listeleri_gercek_derleme_girdilerini_kapsar():
    """Meta kaynak listeleri derleme dosyalarının kullandığı girdileri kapsar."""
    meta = tomllib.loads(
        (KOK / "dogrulama" / "derleme-meta.toml").read_text(encoding="utf-8")
    )
    dockerfile = (KOK / "Dockerfile").read_text(encoding="utf-8")
    appdir = (KOK / "scripts" / "appdir_builder.sh").read_text(encoding="utf-8")
    exe_docker = (KOK / "Dockerfile.exe").read_text(encoding="utf-8")
    spec = (KOK / "scripts" / "pdfchat_exe.spec").read_text(encoding="utf-8")

    appimage_girdileri = {"Dockerfile", "scripts/appdir_builder.sh"}
    appimage_girdileri |= set(re.findall(r"requirements[\w.-]*\.txt", dockerfile))
    appimage_girdileri |= {
        p.removesuffix("/.").rstrip("/")
        for p in re.findall(r"/app/([\w./-]+)", appdir)
    }

    exe_girdileri = {"Dockerfile.exe", "scripts/pdfchat_exe.spec"}
    exe_girdileri |= set(re.findall(r"requirements[\w.-]*\.txt", exe_docker))
    izlenen = set(subprocess.run(
        ["git", "-C", str(KOK), "ls-files"],
        capture_output=True, text=True, check=True,
    ).stdout.splitlines())
    for yol in re.findall(r'os\.path\.join\(kok,\s*"([^"]+)"', spec):
        if any(_kapsar({yol}, t) for t in izlenen):
            exe_girdileri.add(yol)

    for artefakt, girdiler in (("appimage", appimage_girdileri),
                               ("exe", exe_girdileri)):
        kaynak = meta[artefakt]["kaynak"]
        eksik = sorted(g for g in girdiler if not _kapsar(kaynak, g))
        assert eksik == [], f"{artefakt} kaynak listesinde eksik: {eksik}"


def test_ci_yerel_baglantisi_var():
    assert "scripts/artefakt_tazelik.py" in CI_YEREL
    assert "_ci_kaydet artefakt-tazeligi" in CI_YEREL
    satirlar = CI_YEREL.splitlines()
    idx = next(i for i, s in enumerate(satirlar)
               if "scripts/artefakt_tazelik.py" in s)
    kayit = next(i for i, s in enumerate(satirlar)
                 if s.strip().startswith("_ci_kaydet artefakt-tazeligi 0"))
    assert "_CI_UYARI" in satirlar[kayit]
    assert "grep -c '^UYARI:'" in satirlar[kayit - 1]
    hata_kayit = next(i for i, s in enumerate(satirlar)
                      if s.strip().startswith("_ci_kaydet artefakt-tazeligi 1"))
    assert "_CI_UYARI" in satirlar[hata_kayit]
    assert "grep -c '^UYARI:'" in satirlar[hata_kayit - 1]
    assert "exit 1" in satirlar[hata_kayit]
    # Sürüm kipi: tazelik kapısı --strict ve --surum-denetimi ile koşar.
    assert '"${_CI_STRICT[@]}"' in satirlar[idx]
    assert '_CI_STRICT=(--strict --surum-denetimi)' in CI_YEREL
    assert 'if [ "$_CI_KIP" = "surum" ]' in CI_YEREL
    # Updater runs before the freshness gate, and after real builds.
    upd = next(i for i, s in enumerate(satirlar)
               if "scripts/derleme_meta_guncelle.py" in s)
    chk = next(i for i, s in enumerate(satirlar)
               if "scripts/artefakt_tazelik.py" in s)
    assert upd < chk
    pdf_chat = (KOK / "pdf-chat.sh").read_text(encoding="utf-8")
    assert pdf_chat.count("meta_guncelle") >= 3  # tanım + AppImage + EXE


@pytest.fixture()
def tam_depo(tmp_path, depo):
    """Gerçek CI koşumu için düzgün paketlere sahip boş git deposu."""
    kok, meta = depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _surum_paketleri(kok, commit)
    _exe_paketi(kok, commit + "\n")
    return kok, meta


@pytest.fixture()
def tam_mod(mod):
    """Gerçek script modülü (kopya değil)."""
    return mod


def _ci_yerel_hazirla(kok, *betikler):
    """CI betiklerini ve betik modüllerini deposa kopyalar."""
    scripts = kok / "scripts"
    scripts.mkdir()
    for ad in betikler:
        shutil.copy(KOK / "scripts" / ad, scripts / ad)


def _ci_yapay_python(kok):
    """ci_yerel.sh için python: venv/pip adımlarını atlar, betikleri çalıştırır."""
    betik = kok / "sahte_python"
    betik.write_text(
        "#!/usr/bin/env bash\n"
        'case "${1:-}|${2:-}|${3:-}" in\n'
        '  "-c||") exit 1 ;;\n'
        '  "-m|pytest|--version") echo "pytest 8" ;;\n'
        '  "-m|pip|"*) exit 0 ;;\n'
        '  "-m|ruff|"*) exit 0 ;;\n'
        f'  *) exec {sys.executable} "$@" ;;\n'
        "esac\n",
        encoding="utf-8",
    )
    betik.chmod(0o755)
    return betik


def _surum_paketleri(kok, commit, ad="pdf-chat-3.12.0-x86_64.AppImage"):
    """Güncel AppImage ve sha256 var, EXE paketi yok."""
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, commit + "\n", ad=ad)
    _surum_sha_yaz(kok, ad)
    _paket_yaslarini_tazele(kok)
    return commit


def _surum_sha_yaz(kok, ad="pdf-chat-3.12.0-x86_64.AppImage"):
    (kok / "dist" / (ad + ".sha256")).write_text("0" * 64 + f"  {ad}\n",
                                                 encoding="utf-8")


def _paket_yaslarini_tazele(kok):
    for yol in (kok / "dist").rglob("*"):
        if yol.is_file() and not yol.name.startswith("."):
            os.utime(yol, None)


def _surum_paketleri(kok, commit, ad="pdf-chat-3.12.0-x86_64.AppImage"):
    appimage = _appimage_paketi(kok, commit + "\n", ad=ad)
    _surum_sha_yaz(kok, ad)
    _exe_paketi(kok, commit + "\n")
    _paket_yaslarini_tazele(kok)
    return appimage


def test_ci_yerel_surum_zinciri_mod_ve_gate(tam_depo, tam_mod):
    """Gerçek ci_yerel.sh surum: meta güncellemesi, gate ve sürümler bağlanır."""
    kok, meta = tam_depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _ci_yerel_hazirla(kok, "artefakt_tazelik.py", "artefakt_commit.py",
                      "derleme_meta_guncelle.py", "dist_dosyalari.py",
                      "artefakt_ortak.py")
    shutil.copy(KOK / "scripts" / "ci_yerel.sh", kok / "scripts" / "ci_yerel.sh")
    _surum_paketleri(kok, commit)
    _exe_paketi(kok, commit + "\n")

    # 1) Derleme-meta güncellemesi gerçek koşum içinde çalışır.
    sonuc = subprocess.run(
        [sys.executable, "scripts/derleme_meta_guncelle.py"],
        cwd=kok, capture_output=True, text=True, check=False,
    )
    assert sonuc.returncode == 0, sonuc.stdout + sonuc.stderr
    assert "zaten güncel" in sonuc.stdout

    # 2) Aynı kaynak üzerinden tazelik kapısı temiz gece.
    assert tam_mod.main(["--repo", str(kok)]) == 0

    # 3) Kaynak commit'i paketten sonrasına atsa, gerçek CI koşumu KIRMIZI olur.
    _kaynak_degistir_ve_commit_et(kok, "x = 3\n", "kaynak degisti")
    sonuc = subprocess.run(
        ["bash", "scripts/ci_yerel.sh", "surum"],
        cwd=kok,
        env={**os.environ, "PDFCHAT_PYTHON": str(_ci_yapay_python(kok)),
             "PDFCHAT_CI_KILIT": "ci-sonuclari/.kilit-test"},
        capture_output=True, text=True, check=False,
    )
    assert sonuc.returncode == 1, sonuc.stdout + sonuc.stderr
    olaylar = (kok / "ci-sonuclari" / "ci-olaylar.log").read_text(encoding="utf-8")
    son = [s.split("\t") for s in olaylar.splitlines()
           if s.split("\t")[1] == "artefakt-tazeligi"][-1]
    assert son[2] == "1" and son[5] == "surum"
    assert "derleme-meta" in olaylar  # meta güncellemesi de kayda geçti


def test_surum_denetimi_temiz_paketlerle_gecer(mod, depo):
    kok, meta = depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _surum_paketleri(kok, commit)
    assert mod.kontrol(kok, meta) == []
    assert mod.main(["--repo", str(kok), "--strict",
                     "--surum-denetimi"]) == 0


def test_surum_denetimi_eski_adli_paketi_reddeder(mod, depo, capsys):
    kok, meta = depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _surum_paketleri(kok, commit, ad="pdf-chat-3.11.0-x86_64.AppImage")
    hatalar, _ = mod.denetle(kok, meta, surum=True)
    assert any("güncel sürüm paketi yok" in h and "3.12.0" in h
               for h in hatalar)
    assert mod.main(["--repo", str(kok), "--strict",
                     "--surum-denetimi"]) == 1
    assert "HATA:" in capsys.readouterr().err
    # Güncel paketin yanında kalan eski paket de kapıyı kırmızı yapar.
    _surum_paketleri(kok, commit)
    hatalar, _ = mod.denetle(kok, meta, surum=True)
    assert any("eski sürüm" in h and "3.11.0" in h for h in hatalar)


def _paket_yaslarini_eski(kok, mod, *, appimage=None, exe=None):
    """Paket dosyalarını son kaynak commit'inden eskiye ayarlar."""
    son = mod._son_kaynak_zamani(kok, ["src"])
    for yol in _paket_yollar(kok, appimage=appimage, exe=exe):
        os.utime(yol, (son - 100, son - 100))


def _paket_yollar(kok, *, appimage=None, exe=None):
    """Kontrol edilen paket yolları: AppImage, sha256 ve EXE."""
    ad = (appimage or kok / "dist" / "pdf-chat-3.12.0-x86_64.AppImage").name
    yollar = [kok / "dist" / ad, kok / "dist" / (ad + ".sha256")]
    if exe is not None:
        yollar.append(exe)
    return yollar


def test_surum_denetimi_eski_tarihli_dosyayi_reddeder(mod, depo):
    kok, meta = depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    appimage = _surum_paketleri(kok, commit)
    exe = kok / "dist" / "pdfchat_exe" / "pdf-chat.exe"
    _paket_yaslarini_eski(kok, mod, appimage=appimage, exe=exe)
    hatalar, _ = mod.denetle(kok, meta, surum=True)
    print(hatalar)
    assert any("appimage" in h and "kaynak commit'inden eski" in h
               for h in hatalar)
    assert any("exe: pdf-chat.exe" in h and "kaynak commit'inden eski" in h
               for h in hatalar)
    assert mod.main(["--repo", str(kok), "--strict",
                     "--surum-denetimi"]) == 1


def test_surum_denetimi_eski_exe_tarihini_reddeder(mod, depo):
    kok, meta = depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    appimage = _surum_paketleri(kok, commit)
    exe = kok / "dist" / "pdfchat_exe" / "pdf-chat.exe"
    _paket_yaslarini_eski(kok, mod, exe=exe)
    os.utime(appimage, (mod._son_kaynak_zamani(kok, ["src"]) + 10,
                       mod._son_kaynak_zamani(kok, ["src"]) + 10))
    os.utime(kok / "dist" / (appimage.name + ".sha256"),
             (mod._son_kaynak_zamani(kok, ["src"]) + 10,
              mod._son_kaynak_zamani(kok, ["src"]) + 10))
    hatalar, _ = mod.denetle(kok, meta, surum=True)
    assert not any("appimage" in h for h in hatalar)
    assert any("exe: pdf-chat.exe" in h and "kaynak commit'inden eski" in h
               for h in hatalar)
    assert mod.main(["--repo", str(kok), "--strict",
                     "--surum-denetimi"]) == 1


def _depo_tek_paketle_hazirla(kok, ad):
    """Güncel AppImage ve sha256 var, EXE paketi yok."""
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, commit + "\n", ad=ad)
    _surum_sha_yaz(kok, ad)
    _paket_yaslarini_tazele(kok)
    return commit


def test_surum_denetimi_eski_appimage_dosyasini_reddeder(mod, depo, capsys):
    kok, meta = depo
    commit = _depo_tek_paketle_hazirla(kok, "pdf-chat-3.11.0-x86_64.AppImage")
    hatalar, _ = mod.denetle(kok, meta, surum=True)
    assert any("güncel sürüm paketi yok" in h and "3.12.0" in h
               for h in hatalar)
    assert mod.main(["--repo", str(kok), "--strict",
                     "--surum-denetimi"]) == 1
    assert "HATA:" in capsys.readouterr().err
    # EXE paketini de ekleyip yeni paketi ekle: eski paket de kapıyı kırmızı yapar.
    _exe_paketi(kok, commit + "\n")
    _surum_paketleri(kok, commit)
    hatalar, _ = mod.denetle(kok, meta, surum=True)
    assert any("eski sürüm" in h and "3.11.0" in h for h in hatalar)


def test_surum_denetimi_eski_tarihli_paketi_reddeder(mod, depo):
    kok, meta = depo
    commit = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _surum_paketleri(kok, commit)
    _exe_paketi(kok, commit + "\n")
    _paket_yaslarini_tazele(kok)
    son = mod._son_kaynak_zamani(kok, ["src"])
    os.utime(kok / "dist" / "pdf-chat-3.12.0-x86_64.AppImage",
             (son - 100, son - 100))
    hatalar, _ = mod.denetle(kok, meta, surum=True)
    assert any("appimage" in h and "kaynak commit'inden eski" in h
               for h in hatalar)
    assert mod.main(["--repo", str(kok), "--strict",
                     "--surum-denetimi"]) == 1


def _driftli_depo_hazirla(kok, *betikler):
    """Betikleri kopyalar; paketler eski commit'te, kaynak bir commit ileride."""
    scripts = kok / "scripts"
    scripts.mkdir()
    for ad in betikler:
        shutil.copy(KOK / "scripts" / ad, scripts / ad)
    if "dist_dosyalari.py" in betikler:
        (scripts / "dist_dosyalari.py").write_text(
            (KOK / "scripts" / "dist_dosyalari.py").read_text(encoding="utf-8"),
            encoding="utf-8")
    ilk = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, ilk + "\n", ad="pdf-chat-3.12.0-x86_64.AppImage")
    _surum_sha_yaz(kok)
    _exe_paketi(kok, ilk + "\n")
    _kaynak_degistir_ve_commit_et(kok, "x = 3\n", "kaynak degisti")
    _paket_yaslarini_tazele(kok)


def test_pdf_chat_meta_guncelle_strict_driftte_duser(depo, tmp_path):
    """pdf-chat.sh meta_guncelle: drift varsa --strict kapısı derlemeyi düşürür."""
    kok, _ = depo
    _driftli_depo_hazirla(kok, "artefakt_tazelik.py", "artefakt_commit.py",
                          "derleme_meta_guncelle.py", "dist_dosyalari.py",
                          "artefakt_ortak.py")

    pdf_chat = (KOK / "pdf-chat.sh").read_text(encoding="utf-8")
    govde = pdf_chat[pdf_chat.index("meta_guncelle() {"):]
    govde = govde[:govde.index("\n}") + 2]
    betik = tmp_path / "meta_guncelle.sh"
    betik.write_text(
        "#!/usr/bin/env bash\n"
        "set -Eeuo pipefail\n"
        f'ROOT="{kok}"\n'
        f"{govde}\n"
        "meta_guncelle\n",
        encoding="utf-8",
    )
    sonuc = subprocess.run(
        ["bash", str(betik)], capture_output=True, text=True, check=False,
    )
    assert sonuc.returncode == 1, sonuc.stdout + sonuc.stderr
    assert "KIRMIZI (--strict)" in sonuc.stdout + sonuc.stderr


def test_ci_yerel_surum_driftte_strict_kirmizi(depo, tmp_path):
    """Sürüm kipi: drift varken CI tazelik kapısı --strict ile KIRMIZI olur."""
    kok, _ = depo
    _driftli_depo_hazirla(kok, "ci_yerel.sh", "artefakt_tazelik.py",
                          "artefakt_commit.py", "derleme_meta_guncelle.py",
                          "dist_dosyalari.py", "artefakt_ortak.py")
    # Sahte python: venv/pip adımlarını hızlı geçer, betikleri gerçek python'a aktarır.
    sahte_py = tmp_path / "sahte_python"
    sahte_py.write_text(
        "#!/usr/bin/env bash\n"
        'case "${1:-}|${2:-}|${3:-}" in\n'
        '  "-c||") exit 1 ;;\n'
        '  "-m|pytest|--version") echo "pytest 8" ;;\n'
        '  "-m|pip|"*) exit 0 ;;\n'
        f'  *) exec {sys.executable} "$@" ;;\n'
        "esac\n",
        encoding="utf-8",
    )
    sahte_py.chmod(0o755)
    sonuc = subprocess.run(
        ["bash", "scripts/ci_yerel.sh", "surum"],
        cwd=kok,
        env={**os.environ, "PDFCHAT_PYTHON": str(sahte_py)},
        capture_output=True, text=True, check=False,
    )
    assert sonuc.returncode == 1, sonuc.stdout + sonuc.stderr
    assert "KIRMIZI (--strict)" in sonuc.stdout + sonuc.stderr
    olaylar = (kok / "ci-sonuclari" / "ci-olaylar.log").read_text(encoding="utf-8")
    satir = next(s for s in olaylar.splitlines() if "artefakt-tazeligi" in s)
    parca = satir.split("\t")
    assert parca[1] == "artefakt-tazeligi" and parca[2] == "1"
    assert parca[4] == "2" and parca[5] == "surum"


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


def test_paket_commit_meta_ilerisindeyse_uyari(mod, depo, capsys):
    """Paketteki commit meta'dan yeniyse sert hata değil, drift uyarısı."""
    kok, meta = depo
    (kok / "README.md").write_text("yeni\n", encoding="utf-8")
    _commit_hepsi(kok, "yeni")
    ikinci = _git(kok, "rev-parse", "--short=7", "HEAD").stdout.strip()
    _appimage_paketi(kok, ikinci + "\n")
    _exe_paketi(kok, ikinci + "\n")
    hatalar, uyarilar = mod.denetle(kok, meta)
    assert hatalar == []
    assert len(uyarilar) == 2
    assert all("ilerisinde" in u and "derleme_meta_guncelle.py" in u
               for u in uyarilar)
    assert mod.main(["--repo", str(kok)]) == 0
    err = capsys.readouterr().err
    assert "UYARI:" in err and "derleme_meta_guncelle.py" in err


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
