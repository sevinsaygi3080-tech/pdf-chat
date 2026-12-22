"""ci_ozet.py: ci-olaylar.log son-sonuç okuyucusu."""
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
BETIK = KOK / "scripts" / "ci_ozet.py"
CI_YEREL = (KOK / "scripts" / "ci_yerel.sh").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def mod():
    import importlib.util
    spec = importlib.util.spec_from_file_location("ci_ozet", BETIK)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _yaz(tmp_path, metin):
    yol = tmp_path / "ci-olaylar.log"
    yol.write_text(metin, encoding="utf-8")
    return yol


def test_son_satir_kazanir(mod, tmp_path):
    yol = _yaz(
        tmp_path,
        "2026-12-14 10:00:00\ttam\t0\t300\n"
        "2026-12-14 10:09:00\ttam\t1\t531\n",
    )
    son, bozuk = mod.oku(yol)
    assert bozuk == 0
    assert son["tam"] == ("2026-12-14 10:09:00", "1", 531)


def test_bozuk_satirlar_sayilir(mod, tmp_path):
    yol = _yaz(
        tmp_path,
        "2026-12-14 10:00:00\truff\t0\t3\n"
        "bozuk\n"
        "2026-12-14 10:00:10\tduman\tx\t65\n"
        "\n",
    )
    son, bozuk = mod.oku(yol)
    assert bozuk == 2
    assert list(son) == ["ruff"]


def test_ozet_bicimi(mod):
    satirlar = mod.ozetle({
        "ruff": ("2026-12-14 10:00:00", "0", 3),
        "tam": ("2026-12-14 10:09:00", "1", 531),
    })
    assert any(s.startswith("ruff") and "OK" in s and "3s" in s for s in satirlar)
    assert any(s.startswith("tam") and "KIRMIZI (1)" in s and "8dk51s" in s
               for s in satirlar)


def test_yoksa_exit_1(mod, tmp_path):
    assert mod.main(["ci_ozet.py", str(tmp_path / "yok.log")]) == 1


def test_varsayilan_yol_ve_ci_ciktisi(mod, tmp_path, monkeypatch):
    assert mod._VARSAYILAN == Path("ci-sonuclari/ci-olaylar.log")
    assert "scripts/ci_ozet.py" in CI_YEREL


def test_ci_yerel_git_kosum_kilidi_var():
    # Eşzamanlı koşum kilidi (flock -n): ikinci koşum basetemp ve
    # ci-sonuclari dosyalarını paylaşamaz; mesaj net ve exit 1 olur.
    satirlar = CI_YEREL.splitlines()
    kilit = [s for s in satirlar if "flock -n 9" in s]
    assert len(kilit) == 1
    idx = satirlar.index(kilit[0])
    assert "HATA: başka bir ci_yerel.sh" in satirlar[idx + 1]
    assert satirlar[idx + 3].strip() == "exit 1"
    assert any("flock yok" in s for s in satirlar), CI_YEREL[:2000]


def test_ci_yerel_basetemp_proje_ici():
    # Basetemp proje içinde (ci-sonuclari/ altında) kurulur: /tmp
    # temizlenirse xdist işçi klasörleri kaybolur (973 ayar hatası).
    satirlar = CI_YEREL.splitlines()
    basetemp = [s for s in satirlar if s.startswith('BASTEMP=')]
    assert len(basetemp) == 1
    assert '/tmp/pdfchat-ci-' not in basetemp[0]
    assert 'ci-sonuclari/basetemp-' in basetemp[0]
    assert 'PDFCHAT_CI_BASETEMP' in basetemp[0]
    idx = satirlar.index(basetemp[0])
    # mkdir ebeveyni basetemp satırından önce gelmeli (pytest parents=False).
    assert 'mkdir -p ci-sonuclari' in satirlar[idx - 1]
    # Trap (EXIT-temizliği) aynen durur.
    trap_satirlari = [s for s in satirlar if s.strip().startswith("trap '") and "EXIT" in s]
    assert len(trap_satirlari) == 1
    assert 'rm -rf \"$BASTEMP\"' in trap_satirlari[0]


def test_ci_yerel_xvfb_ekran_secimi_var():
    # GUI testleri DISPLAY yoksa atlanır (943 atlamanın 926'sı).
    # xvfb-run varsa koşu sanal ekranda olur; DISPLAY silinmez,
    # xvfb yoksa gerçek ekran olduğu gibi geçer.
    assert 'xvfb-run -a' in CI_YEREL
    assert '_CI_EKRAN' in CI_YEREL
    assert '"${_CI_EKRAN[@]}" env PDFCHAT_TEST_TIMEOUT' in CI_YEREL
    assert 'env -u DISPLAY' not in CI_YEREL


def test_ci_yerel_ruff_tum_agaci_tarar():
    # Eski hata dogrulama/ altında kaçtı (kullanılmayan io importu).
    # Ruff kapısı klasör listesi yerine tüm ağacı tarar; yeni klasör
    # otomatik kapsama girer.
    satirlar = [s.strip() for s in CI_YEREL.splitlines()]
    assert any(s.startswith('if "$PDFCHAT_PYTHON" -m ruff check . >')
               for s in satirlar), CI_YEREL[:2000]


def test_kendini_dene(mod):
    assert mod.main(["ci_ozet.py", "--kendini-dene"]) == 0


def test_onceki_karsilastirma_sure_ve_durum(mod):
    onceki = {
        "ruff": ("2026-12-14 09:00:00", "0", 3),
        "tam": ("2026-12-14 09:10:00", "0", 400),
        "duman": ("2026-12-14 09:01:00", "1", 20),
    }
    simdi = {
        "ruff": ("2026-12-14 10:00:00", "1", 3),
        "tam": ("2026-12-14 10:10:00", "0", 531),
        "duman": ("2026-12-14 10:01:00", "0", 65),
    }
    satirlar = mod.karsilastir(onceki, simdi)
    assert any(s.startswith("ruff") and "OK->KIRMIZI" in s and "sure ayni" in s for s in satirlar), satirlar
    assert any(s.startswith("tam") and "OK->OK" in s and "+2dk11s" in s for s in satirlar), satirlar
    assert any(s.startswith("duman") and "KIRMIZI (1)->OK" in s and "+45s" in s for s in satirlar), satirlar


def test_karsilastirma_kayip_ve_ilk_kosu(mod):
    onceki = {"tam": ("2026-12-14 09:10:00", "0", 400)}
    simdi = {
        "tam": ("2026-12-14 10:10:00", "0", 300),
        "duman": ("2026-12-14 10:01:00", "0", 65),
    }
    satirlar = mod.karsilastir(onceki, simdi)
    assert any(s.startswith("tam") and "-1dk40s" in s for s in satirlar), satirlar
    assert any("duman" in s and "yeni" in s for s in satirlar), satirlar
    satirlar2 = mod.karsilastir(simdi, onceki)
    assert any("duman" in s and "yok" in s for s in satirlar2), satirlar2
    assert mod.karsilastir({}, simdi)


def test_uyari_sayisi_ve_kip_logdan_okunur_ozetde_gorunur(mod, tmp_path, capsys):
    yol = _yaz(
        tmp_path,
        "2026-12-14 10:00:00\truff\t0\t3\n"
        "2026-12-14 10:00:01\tartefakt-tazeligi\t0\t1\t2\n"
        "2026-12-14 10:01:00\tartefakt-tazeligi\t1\t1\t2\tsurum\n"
        "2026-12-14 10:02:00\tduman\t0\t65\t\tduman\n",
    )
    son, bozuk = mod.oku(yol)
    assert bozuk == 0
    assert son["artefakt-tazeligi"] == ("2026-12-14 10:01:00", "1", 1)
    assert mod.uyarilari_oku(yol) == {"artefakt-tazeligi": 2}
    assert mod.kipleri_oku(yol) == {"artefakt-tazeligi": "surum",
                                  "duman": "duman"}
    assert mod.main(["ci_ozet.py", str(yol)]) == 0
    cikti = capsys.readouterr().out
    satirlar = cikti.splitlines()
    tazelik = next(s for s in satirlar if s.startswith("artefakt-tazeligi"))
    assert "KIRMIZI (1)" in tazelik and "kip: surum" in tazelik
    assert "uyari: 2" in tazelik
    duman = next(s for s in satirlar if s.startswith("duman"))
    assert "kip: duman" in duman and "uyari:" not in duman
    assert "kip:" not in satirlar[0] and "uyari:" not in satirlar[0]


def test_cift_satir_onceki_kosuyu_bozmaz(mod, tmp_path, capsys):
    yol = _yaz(
        tmp_path,
        "2026-12-14 09:00:00\ttam\t0\t300\n"
        "2026-12-14 09:10:00\ttam\t1\t531\n"
        "2026-12-14 10:00:00\ttam\t0\t400\n",
    )
    assert mod.main(["ci_ozet.py", "--plan", str(yol)]) == 0
    cikti = capsys.readouterr().out
    assert "KIRMIZI (1)->OK" in cikti
    assert "+131" not in cikti
    assert "-2dk11s" in cikti


def test_test_sayisini_oku_collecttan(mod, tmp_path):
    (tmp_path / "collect.log").write_text("4226 tests collected in 21.70s\n", encoding="utf-8")
    assert mod.test_sayisini_oku(tmp_path) == 4226
    assert mod.test_sayisini_oku(tmp_path / "ci-olaylar.log") == 4226


def test_test_sayisini_oku_xml_yedek(mod, tmp_path):
    (tmp_path / "duman.xml").write_text(
        '<?xml version="1.0"?><testsuite tests="112" failures="0" errors="0" skipped="0"></testsuite>\n',
        encoding="utf-8")
    assert mod.test_sayisini_oku(tmp_path) == 112


def test_junit_ozetleri_oku(mod, tmp_path):
    (tmp_path / "duman.xml").write_text(
        '<?xml version="1.0"?><testsuite tests="112" failures="1" errors="2" skipped="3"></testsuite>\n',
        encoding="utf-8")
    (tmp_path / "tam.xml").write_text(
        '<?xml version="1.0"?><testsuite tests="10" failures="0" errors="0" skipped="1"></testsuite>\n',
        encoding="utf-8")
    ozetler = mod.junit_ozetleri_oku(tmp_path)
    assert [o["ad"] for o in ozetler] == ["duman", "tam"]
    assert ozetler[0]["tests"] == 112
    assert ozetler[0]["failures"] == 1
    assert ozetler[0]["errors"] == 2
    assert ozetler[0]["skipped"] == 3


def test_kapsam_oku_oran(mod, tmp_path):
    (tmp_path / "collect.log").write_text("100 tests collected in 1.0s\n", encoding="utf-8")
    (tmp_path / "duman.xml").write_text(
        '<?xml version="1.0"?><testsuite tests="25" failures="0" errors="0" skipped="0"></testsuite>\n',
        encoding="utf-8")
    kap = mod.kapsam_oku(tmp_path)
    assert kap["toplam"] == 100
    assert kap["kosulan"] == 25
    assert kap["oran"] == 25.0


def test_kisa_ozet_kapi_test_sayisi_kapsam(mod, tmp_path):
    _yaz(tmp_path,
         "2026-12-14 10:00:00\truff\t0\t3\t\tsurum\n"
         "2026-12-14 10:00:10\tcollect\t0\t5\t\tsurum\n"
         "2026-12-14 10:00:20\tduman\t1\t20\t\tsurum\n")
    (tmp_path / "collect.log").write_text("50 tests collected in 2.0s\n", encoding="utf-8")
    (tmp_path / "duman.xml").write_text(
        '<?xml version="1.0"?><testsuite tests="12" failures="1" errors="0" skipped="0"></testsuite>\n',
        encoding="utf-8")
    satirlar = mod.kisa_ozet(tmp_path)
    metin = "\n".join(satirlar)
    assert "kapsam: surum" in metin
    assert "test sayısı: 50" in metin
    assert "duman: 12 test, 1 başarısız, 0 hata, 0 atlandı" in metin
    assert any("duman" in s and "KIRMIZI (1)" in s for s in satirlar)


def test_main_kisa_bayragi_dizinle(mod, tmp_path, capsys):
    _yaz(tmp_path,
         "2026-12-14 10:00:00\truff\t0\t3\t\tduman\n"
         "2026-12-14 10:00:10\tcollect\t0\t5\t\tduman\n")
    (tmp_path / "collect.log").write_text("7 tests collected in 0.1s\n", encoding="utf-8")
    rc = mod.main(["ci_ozet.py", "--kisa", str(tmp_path)])
    cikti = capsys.readouterr().out
    assert rc == 0
    assert "test sayısı: 7" in cikti
    assert "kapsam: duman" in cikti

