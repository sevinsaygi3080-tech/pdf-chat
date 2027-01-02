"""Sürüm etiketi iş akışı: AppImage + EXE derle ve GitHub Release'e yükle."""
import subprocess
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
AKIS = KOK / ".github" / "workflows" / "release.yml"


def test_release_akisi_tetik_ve_izin():
    y = AKIS.read_text(encoding="utf-8")
    assert "tags:" in y and "'v*'" in y
    assert "workflow_dispatch" in y
    assert "contents: write" in y
    assert "gh release create" in y and "scripts/release_yukle.py" in y
    assert "scripts/surum_etiketi_dogrula.py" in y


def test_tam_test_release_ile_ayni_refi_kullanir():
    yaml = pytest.importorskip("yaml")
    tam = yaml.safe_load(
        (KOK / ".github" / "workflows" / "tam-test.yml").read_text(encoding="utf-8"))
    rel = yaml.safe_load(AKIS.read_text(encoding="utf-8"))
    tam_on = tam.get(True) or tam.get("on")
    assert tam_on["workflow_call"]["inputs"]["ref"]["default"] == ""
    tam_job = tam["jobs"]["tam-test"]
    checkout = next(
        s for s in tam_job["steps"]
        if str(s.get("uses", "")).startswith("actions/checkout"))
    assert checkout["with"]["ref"] == "${{ inputs.ref || github.sha }}"
    assert tam["concurrency"]["group"] == (
        "tam-test-${{ github.workflow }}-${{ inputs.ref || github.sha }}")
    assert rel["jobs"]["tam_test"]["with"]["ref"] == (
        "${{ github.event.inputs.etiket || github.ref_name }}")


def test_release_akisi_appimage_ve_exe_derler():
    y = AKIS.read_text(encoding="utf-8")
    assert y.count("PDFCHAT_META_GUNCELLE: '0'") == 2
    assert "--appimage" in y and "--exe" in y
    assert "scripts/exe_site_hazirla.sh" in y
    assert "upload-artifact" not in y and "download-artifact" not in y
    assert y.count("scripts/release_yukle.py") >= 3
    assert "gh release download" in y
    assert "git push" not in y
    assert "sha256sum" in y
    assert "scripts/artefakt_tazelik.py --kaynak-only" in y
    assert y.count("PDFCHAT_BUILD_COMMIT") >= 2
    assert "scripts/release_dogrula.py" in y
    assert "scripts/appimage_denetle.py" in y
    assert "squashfs-tools" in y and "defusedxml==0.7.1" in y
    assert "DOGRULAMA_PYTHON" in y and "python3 -m venv" in y
    assert "pip install --quiet --user" not in y
    assert "python3 scripts/appimage_denetle.py" not in y
    assert y.index("AppImage derle") < y.index("scripts/appimage_denetle.py")
    assert y.index("scripts/release_yukle.py") < y.index("scripts/release_dogrula.py")


def test_release_akisi_taslak_ve_self_hosted():
    y = AKIS.read_text(encoding="utf-8")
    assert "taslak:" in y and "--draft" in y
    assert "TASLAK_RELEASE" in y
    assert "runs-on: [self-hosted, Linux, X64, pdfchat]" in y
    assert "Disk alanı boşalt" not in y
    assert "APP_VERSION=\"$SURUM\"" in y


def test_workflow_yaml_gecerli():
    yaml = pytest.importorskip("yaml")
    for yol in sorted((KOK / ".github" / "workflows").glob("*.yml")):
        veri = yaml.safe_load(yol.read_text(encoding="utf-8"))
        assert isinstance(veri, dict) and isinstance(veri.get("jobs"), dict), yol.name


def test_surum_etiketi_dogrula_durumlari(tmp_path):
    import sys
    sys.path.insert(0, str(KOK / "scripts"))
    import surum_etiketi_dogrula as mod
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "pdfchat_version.py").write_text(
        'APP_VERSION = "3.12.0"\n', encoding="utf-8")
    assert mod.dogrula(tmp_path, "v3.12.0") == "3.12.0"
    for etiket in ("3.12.0", "v", "surum-3", ""):
        with pytest.raises(ValueError):
            mod.dogrula(tmp_path, etiket)
    with pytest.raises(ValueError):
        mod.dogrula(tmp_path, "v3.16.0")
    (tmp_path / "src" / "pdfchat_version.py").write_text(
        'APP_VERSION = "9.9.9"\n', encoding="utf-8")
    with pytest.raises(ValueError):
        mod.dogrula(tmp_path, "v3.12.0")


def test_surum_etiketi_dogrula_cikti_ve_hata():
    import re
    surum = re.search(
        r'^APP_VERSION\s*=\s*"([^"]+)"',
        (KOK / "src" / "pdfchat_version.py").read_text(encoding="utf-8"),
        re.M).group(1)
    r = subprocess.run(
        ["python3", str(KOK / "scripts" / "surum_etiketi_dogrula.py"), f"v{surum}"],
        capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip() == surum, r.stderr
    r = subprocess.run(
        ["python3", str(KOK / "scripts" / "surum_etiketi_dogrula.py"), "v9.9.9"],
        capture_output=True, text=True)
    assert r.returncode == 1 and "HATA:" in r.stderr


def test_release_exe_dumani_yuklemeden_once_kosar():
    y = AKIS.read_text(encoding="utf-8")
    assert "bash scripts/exe_duman.sh duman-sonucu" in y
    assert "exe-duman-logu" not in y
    exe_blogu = y.split("\n  exe:\n", 1)[1].split("\n  release:\n", 1)[0]
    assert exe_blogu.index("Windows EXE derle") < exe_blogu.index("EXE duman testi")
    assert exe_blogu.index("EXE duman testi") < exe_blogu.index("Release dosyalarını hazırla")
    assert exe_blogu.index("Release dosyalarını hazırla") < exe_blogu.index("EXE paketini yükle")


def test_exe_duman_script_pinleri():
    s = (KOK / "scripts" / "exe_duman.sh").read_text(encoding="utf-8")
    assert "xvfb-run -a" in s and "wine 'Z:\\proje\\dist\\pdfchat_exe\\pdf-chat.exe'" in s
    assert "Zeyrek hazır" in s and "Sistem veri preloader tamamlandı" in s
    assert "pdfchat_exe/_internal/LICENSE" in s
    assert "pdfchat_exe/_internal/THIRD_PARTY_NOTICES.md" in s
    assert '"$rc" != 0 && "$rc" != 124' in s
    assert "grep -qF" in s
    r = subprocess.run(["bash", "-n", str(KOK / "scripts" / "exe_duman.sh")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def _sahte_docker_duman(tmp_path):
    fakebin = tmp_path / "bin"
    fakebin.mkdir()
    docker = fakebin / "docker"
    docker.write_text('''#!/bin/sh
printf "%s\\n" "$*" >> "$DOCKER_LOG"
case "$1" in
  info|image) exit 0;;
  run)
    duman=""
    for a in "$@"; do
      case "$a" in *:/duman) duman="${a%:/duman}";; esac
    done
    [ -z "${DUMAN_TEST_LOG:-}" ] || {
      mkdir -p "$duman/user/logs"
      printf '%s\\n' "$DUMAN_TEST_LOG" > "$duman/user/logs/pdfchat.log"
    }
    [ -z "${DUMAN_TEST_RC:-}" ] || printf '%s\\n' "$DUMAN_TEST_RC" > "$duman/duman_rc.txt"
    exit 0;;
esac
exit 0
''')
    docker.chmod(0o755)
    return fakebin


def _exe_duman_kos(tmp_path, log, rc, lisanslar=True):
    import os
    import shutil
    fakebin = _sahte_docker_duman(tmp_path)
    kok = tmp_path / "repo"
    (kok / "scripts").mkdir(parents=True)
    shutil.copy2(KOK / "scripts" / "exe_duman.sh", kok / "scripts" / "exe_duman.sh")
    (kok / "dist" / "pdfchat_exe" / "_internal").mkdir(parents=True)
    (kok / "dist" / "pdfchat_exe" / "pdf-chat.exe").write_text("", encoding="utf-8")
    if lisanslar:
        for ad in ("LICENSE", "THIRD_PARTY_NOTICES.md"):
            (kok / "dist" / "pdfchat_exe" / "_internal" / ad).write_text(
                "x", encoding="utf-8")
    env = os.environ.copy()
    env.update(PATH=f'{fakebin}:{env["PATH"]}',
               DOCKER_LOG=str(tmp_path / "docker.log"))
    env["DUMAN_TEST_LOG"] = log
    env["DUMAN_TEST_RC"] = rc
    cikti = tmp_path / "duman-sonucu"
    r = subprocess.run(
        ["bash", str(kok / "scripts" / "exe_duman.sh"), str(cikti)],
        env=env, capture_output=True, text=True, timeout=30)
    return r, cikti


def test_exe_duman_basarili(tmp_path):
    r, cikti = _exe_duman_kos(
        tmp_path, "INFO Zeyrek hazır: zeyrek_combined\nINFO Sistem veri preloader tamamlandı: {}", "124")
    assert r.returncode == 0, r.stderr
    assert "EXE dumanı OK" in r.stdout
    assert (cikti / "exe_duman.log").is_file()
    assert (cikti / "duman-ozet.txt").is_file()
    assert "rc=124" in (cikti / "duman-ozet.txt").read_text(encoding="utf-8")


def test_exe_duman_eksik_satirda_duser(tmp_path):
    r, _ = _exe_duman_kos(tmp_path, "INFO Zeyrek hazır: zeyrek_combined", "124")
    assert r.returncode != 0
    assert "beklenen satır yok" in r.stderr
    assert "Sistem veri preloader tamamlandı" in r.stderr


def test_exe_duman_hata_kodunda_duser(tmp_path):
    r, _ = _exe_duman_kos(
        tmp_path, "INFO Zeyrek hazır\nINFO Sistem veri preloader tamamlandı", "1")
    assert r.returncode != 0
    assert "beklenmeyen kodla" in r.stderr


def test_exe_duman_rc_yoksa_duser(tmp_path):
    r, _ = _exe_duman_kos(
        tmp_path, "INFO Zeyrek hazır\nINFO Sistem veri preloader tamamlandı", "")
    assert r.returncode != 0
    assert "duman_rc.txt yok" in r.stderr


def test_exe_site_hazirla_betik_pinleri():
    s = (KOK / "scripts" / "exe_site_hazirla.sh").read_text(encoding="utf-8")
    assert "uv pip install --target build/py-site" in s
    assert "--python-version 3.12" in s
    assert "--python-platform windows" in s
    assert "-r requirements.txt -r requirements-exe.txt" in s
    assert "build/py-wheels" in s
    r = subprocess.run(
        ["bash", "-n", str(KOK / "scripts" / "exe_site_hazirla.sh")],
        capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_pdf_chat_sh_meta_guncelle_kapatilabilir():
    s = (KOK / "pdf-chat.sh").read_text(encoding="utf-8")
    assert "PDFCHAT_META_GUNCELLE:-1" in s
    assert "${PDFCHAT_BUILD_COMMIT:-$(git -C \"$ROOT\" rev-parse --short=7 HEAD" in s
    assert "build/py-site eksik" in s
    r = subprocess.run(["bash", "-n", str(KOK / "pdf-chat.sh")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_release_akisi_ortak_onbellek_ve_paralel_derleme():
    y = AKIS.read_text(encoding="utf-8")
    assert "PDFCHAT_CACHE_DIR:" in y
    assert "PDFCHAT_MODEL_CACHE:" in y
    assert "PDFCHAT_CACHE_DIR/venv/bin/uv" in y
    # AppImage ve EXE işleri yalnız hazırlığa bağlıdır; birbirini beklemez.
    appimage = y.split("\n  appimage:\n", 1)[1].split("\n  exe:\n", 1)[0]
    exe = y.split("\n  exe:\n", 1)[1].split("\n  release:\n", 1)[0]
    assert "needs: hazirla" in appimage
    assert "needs: hazirla" in exe
    assert "needs:" in y.split("\n  release:\n", 1)[1]


def test_derleme_betikleri_paylasilan_onbellek_kullanir():
    s = (KOK / "pdf-chat.sh").read_text(encoding="utf-8")
    assert "PDFCHAT_CACHE_DIR" in s
    assert "PDFCHAT_MODEL_CACHE" in s
    assert 'DOCKER_BUILDKIT="${DOCKER_BUILDKIT:-1}"' in s
    assert "BUILDKIT_INLINE_CACHE=1" in s
    assert "$CACHE_ROOT/appimage:/output/.pdf-chat-cache" in s
    exe = (KOK / "scripts" / "exe_site_hazirla.sh").read_text(encoding="utf-8")
    assert "UV_CACHE_DIR" in exe and "PIP_CACHE_DIR" in exe
    appdir = (KOK / "scripts" / "appdir_builder.sh").read_text(encoding="utf-8")
    assert "pid_appimagetool" in appdir and "pid_runtime" in appdir
    assert "wait \"$pid_appimagetool\"" in appdir and "wait \"$pid_runtime\"" in appdir


def test_yerel_release_paralel_derler():
    s = (KOK / "scripts" / "yerel_release.py").read_text(encoding="utf-8")
    assert "ThreadPoolExecutor" in s
    assert "havuz.submit(_appimage_derle" in s
    assert "havuz.submit(_exe_paketi_hazirla" in s


def test_release_yukle_retry_ve_digest_dogrulamasi():
    s = (KOK / "scripts" / "release_yukle.py").read_text(encoding="utf-8")
    assert "_asset_uyumlu" in s
    assert "PDFCHAT_UPLOAD_DENEME" in s
    assert "deneme" in s and "zaman_asimi" in s
    assert "yükleme sonrası boyut/özet doğrulanamadı" in s
    r = subprocess.run(
        ["python3", "-m", "py_compile", str(KOK / "scripts" / "release_yukle.py")],
        capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_release_akisi_onarim_modu():
    y = AKIS.read_text(encoding="utf-8")
    assert "onarim:" in y
    assert "ONARIM:" in y
    assert y.count("id: eksik") == 2
    assert y.count("Eksik AppImage kontrolü") == 1
    assert y.count("Eksik EXE kontrolü") == 1
    assert y.count("steps.eksik.outputs.atla != 'true'") >= 8
    assert 'gh workflow run "Sürüm Paketleri"' in (KOK / "README.md").read_text(encoding="utf-8")


def test_ci_workflow_eski_calismalari_iptal_eder():
    y = (KOK / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "concurrency:" in y
    assert "group: ci-${{ github.ref }}" in y
    assert "cancel-in-progress: true" in y


def test_exe_duman_lisans_eksikse_duser(tmp_path):
    r, _ = _exe_duman_kos(
        tmp_path, "INFO Zeyrek hazır\nINFO Sistem veri preloader tamamlandı", "124",
        lisanslar=False)
    assert r.returncode != 0
    assert "lisans bildirimi yok" in r.stderr
