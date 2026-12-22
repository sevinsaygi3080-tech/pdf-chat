# aday-119 pinleri — 9 gerçek-latent savunma-derinliği yaması.
# Kaynak: harici analiz-raporunun satır-kanitlı doğrulanmış maddeleri
# (aday-118-ek verdicti). Ders-uyumu: pin yalnız iki dosyaya bakar;
# yama ile BİRLİKTE evrilir; wrap-normalize kullanılmaz (kod-literal).
import pathlib

KOK = pathlib.Path(__file__).resolve().parents[1]
APP = (KOK / "src" / "pdf_chat_app_v44.py").read_text(encoding="utf-8")
CFG = (KOK / "src" / "pdfchat_config.py").read_text(encoding="utf-8")  # aday-202


def blok(fon_adi: str, kaynak: str | None = None) -> str:
    import re
    kaynak = APP if kaynak is None else kaynak
    m = re.search(rf"^{re.escape(fon_adi)}\(", kaynak, re.M)
    assert m, f"{fon_adi} bulunamadı"
    satirlar = kaynak[m.start():].splitlines(keepends=True)
    parca = [satirlar[0]]
    for satir in satirlar[1:]:
        if satir and not satir[0].isspace():
            break  # sonraki top-level satır → gövde bitti
        parca.append(satir)
    return "".join(parca)


def test_env_dali_korumali_ve_platform_dali_genis():
    g = blok("def _get_app_data_dir")
    # [2] env-dalı try'lı
    assert 'os.environ.get("PDFCHAT_DATA_DIR")' in g
    assert "PDFCHAT_DATA_DIR kullanılamıyor" in g
    assert "except OSError as e:" in g
    # [7] boş-string env → or-default
    assert "os.environ.get('APPDATA') or str(Path('~').expanduser())" in g
    assert "os.environ.get('XDG_DATA_HOME') or" in g
    # [6] dar-Permission kalktı (dosya-geneli tek-siteydi); aday-121 pin-evrimi:
    # makedirs-fallback dalı artık 'as e' (loglu — DIŞ-ANALİZ-13 #5)
    assert "except OSError as e:  # aday-119" in g


def test_resolve_fail_closed():
    assert "def _guvenli_resolve(yol: Path) -> Path:" in APP
    assert "raise ValueError" in blok("def _guvenli_resolve")
    g = blok("def _to_absolute_path")
    assert g.count("_guvenli_resolve(") >= 3  # iki-denetim + DATA_DIR
    assert "yol.resolve().is_relative_to" not in g
    assert "sonuc_yolu.resolve().is_relative_to" not in g


def test_config_get_tipi_ve_save_finally():
    # [8] falsy-default tipi korunur
    # aday-202 modülerleştirme: ConfigManager pdfchat_config'ye taşındı
    assert 'default if default is not None else ""' in CFG
    assert 'default or "")' not in CFG
    # [5] save finally-temizliği
    g = blok("    def save", CFG)
    assert "finally:" in g
    assert "os.unlink(tmp)" in g
    assert "UnboundLocalError" in g


def test_auto_download_hizali():
    # aday-167: tiktoken açılış-yolu indirme-parametresini kaldırdı (yalnız
    # durum raporu; indirme Onar/--models altında) — site sayısı 3→2.
    assert APP.count('_env_bool("PDFCHAT_AUTO_DOWNLOAD")') == 2
    assert 'os.environ.get("PDFCHAT_AUTO_DOWNLOAD", "1") != "0"' not in APP
    # helper ConfigManager-uzlaşımlı değer-kümesi
    h = blok("def _env_bool")
    for k in ("true", "1", "yes", "on", "evet", "doğru",
              "false", "0", "no", "off", "hayır", "hayir", "yanlış", "yanlis"):
        assert f'"{k}"' in h, k


def test_semantic_serialize_guard():
    # _serialize_index gövdesinde semantic-dalı guard np-kullanımından önce
    m = blok("def _serialize_index")
    assert 'if not SEMANTIC_SEARCH_AVAILABLE:' in m
    assert m.index('if not SEMANTIC_SEARCH_AVAILABLE:') < m.index("np.array(")


def test_set_index_cache_dir_import_oncesi_guvenli():
    g = blok("def set_index_cache_dir")
    assert "from pdfchat_errors import ExceptionManager" in g
    assert "log.error(" in g  # import da başarısızsa log-düşüşü
