# aday-114 pinleri — builder-imaj-stampı (eski-imaj-tuzası).
# Kullanıcı-logu-1 kanıtı: --nuitka eski imajla limits.h-FATAL'i yeniden
# üretti; guard Dockerfile-değişimini görmüyordu. Bu pinler yeni guard'ı
# sabitler. Ders-uyumu: pin yalnız pdf-chat.sh'e bakar (repo-geneli scan yok).
import pathlib
import re

KOK = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = (KOK / "pdf-chat.sh").read_text(encoding="utf-8")


def blok(fon_adi: str) -> str:
    m = re.search(rf"^{fon_adi}\(\) \{{\n(.*?)^\}}$", SCRIPT, re.M | re.S)
    assert m, f"{fon_adi} bulunamadı"
    return m.group(1)


def test_builder_imaji_helper_stampli():
    g = blok("builder_imaji")
    # hash-karşılaştırma + stamp-dosyası-karşılaştırma koşulu
    assert '"$mevcut" != "$hash"' in g
    assert 'cat "$stamp" 2>/dev/null || true' in g
    # imaj-yoksa-da-rebuild
    assert 'image inspect "$image"' in g
    # stamp SADECE başarılı build'den sonra yazılır (sıra pini)
    assert g.index('"${DOCKER[@]}" build -f "$dockerfile" -t "$image" .') \
        < g.index("printf '%s\\n' \"$hash\" > \"$stamp\"")
    # mkdir -p stamp-dir'ı önceler
    assert g.index('mkdir -p "$(dirname "$stamp")"') \
        < g.index("printf '%s\\n' \"$hash\" > \"$stamp\"")


def test_uc_builder_helper_kullanir_kor_guard_gitti():
    beklenen = {
        "nuitka_derle": ("Dockerfile.nuitka", "nuitka.sha256"),
        "exe_derle": ("Dockerfile.exe", "exe.sha256"),
        "mingw_derle": ("Dockerfile.mingw", "mingw.sha256"),
    }
    for fon, (dockerfile, stamp) in beklenen.items():
        g = blok(fon)
        assert f'builder_imaji "$' in g, fon
        assert dockerfile in g, fon
        assert stamp in g, fon
        # eski kör guard tamamen kalktı: builder gövdesinde çıplak inspect yok
        assert "image inspect" not in g, fon


def test_stamp_yollari_dist_altinda_uc_cagri():
    # stamp build-state'tir: dist/ altında durur (zip-kapsamı-dışı konum)
    assert SCRIPT.count("dist/.builder-stamp/") == 3
    assert SCRIPT.count('builder_imaji "$') == 3
    assert "builder_imaji() {" in SCRIPT
