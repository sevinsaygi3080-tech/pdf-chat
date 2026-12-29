"""aday-77: kalıcı data proje-dışına taşındı (~/pdf-chat-data).

16.-koşum teşhisi: kullanıcı paketi 'klasörü sil + taze zip aç' ritüeliyle
güncelliyor; betik data'yı proje-içine bağladığından data 6 kez sıfırlandı
(2×23 dk semantic build emeği kayboldu). Karar (kullanıcı-onaylı): data kökü
proje-dışında; betik eski proje-içi data'yı mv ile yeni köke taşır.
"""
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BETIK = ROOT / "pdf-chat.sh"


def test_eski_proje_ici_data_referansi_kalmadi():
    src = BETIK.read_text(encoding="utf-8")
    # Bağlama/mkdir'de proje-içi data kullanılamaz (tek istisna: taşıma-
    # fonksiyonunun ESKİ kaynak-yolu).
    kalan = [l for l in src.splitlines()
             if "$ROOT/data" in l and "local eski=" not in l]
    assert not kalan, f"eski referans kaldı: {kalan}"
    assert 'mkdir -p data/user' not in src


def test_data_root_tanimi_ve_varsayilan():
    src = BETIK.read_text(encoding="utf-8")
    assert 'DATA_ROOT="${HOME:-$PWD}/pdf-chat-data"' in src
    assert "aday-77" in src


def test_prepare_sirasi_tasima_once():
    src = BETIK.read_text(encoding="utf-8")
    assert ("prepare() { check_project; aday77_data_tasi; "
            'mkdir -p "$DATA_ROOT/user" "$DATA_ROOT/system" "$CACHE_ROOT"; check_docker; '
            "migrate_legacy_home; }") in src


def test_dockerfile_kapi_tarafi_degismez():
    # Kapsayıcı-içi /data bağlama-hedefi aynı; sadece ana-makine kaynağı değişti.
    dsrc = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "PDFCHAT_DATA_DIR=/data/user" in dsrc
    assert "HOME=/data/user" in dsrc


def _fonksiyonu_cek() -> str:
    out = subprocess.run(
        ["sed", "-n", "/^aday77_data_tasi() {/,/^}/p", str(BETIK)],
        capture_output=True, text=True, check=True)
    return out.stdout


def _kos(fn_kaynak: str, env: dict[str, str]) -> subprocess.CompletedProcess:
    betik = f"{fn_kaynak}\neski_rc=0\naday77_data_tasi\n"
    # Tam-ortem + ezme: PATH kalmazsa find/mv bulunamaz.
    tum = {**os.environ, **env}
    return subprocess.run(["bash", "-c", betik], capture_output=True,
                          text=True, env=tum)


def test_tasima_gercek_kabuk_davranisi(tmp_path):
    fn = _fonksiyonu_cek()
    assert "aday77_data_tasi" in fn

    # A) eski data dolu + yeni kök boş → taşınır, eski dizin kalkar, gizli dosya dahil
    kok = tmp_path / "A"; eski = kok / "data"; yeni = kok / "dis-data"
    (eski / "user" / "session").mkdir(parents=True)
    (eski / ".gizli-isaret").write_text("x")
    (eski / "system" / "config").mkdir(parents=True)
    (yeni).mkdir()
    r = _kos(fn, {"ROOT": str(kok), "DATA_ROOT": str(yeni), "HOME": str(tmp_path)})
    assert r.returncode == 0, r.stderr
    assert "aday-77" in r.stdout
    assert (yeni / "user" / "session").is_dir()
    assert (yeni / ".gizli-isaret").read_text() == "x"
    assert (yeni / "system" / "config").is_dir()
    assert not eski.exists()

    # B) yeni kökte user zaten var → dokunma, eski yerinde kalır
    kok = tmp_path / "B"; eski = kok / "data"; yeni = kok / "dis-data"
    (eski / "user").mkdir(parents=True)
    (eski / "user" / "eski.txt").write_text("e")
    (yeni / "user").mkdir(parents=True)
    (yeni / "user" / "yeni.txt").write_text("y")
    r = _kos(fn, {"ROOT": str(kok), "DATA_ROOT": str(yeni), "HOME": str(tmp_path)})
    assert r.returncode == 0, r.stderr
    assert "UYARI" in r.stderr
    assert (eski / "user" / "eski.txt").exists()
    assert not (yeni / "user" / "eski.txt").exists()

    # C) eski data yok → no-op
    kok = tmp_path / "C"; yeni = kok / "dis-data"
    yeni.mkdir(parents=True)
    r = _kos(fn, {"ROOT": str(kok), "DATA_ROOT": str(yeni), "HOME": str(tmp_path)})
    assert r.returncode == 0, r.stderr
    assert not (yeni / "user").exists()
