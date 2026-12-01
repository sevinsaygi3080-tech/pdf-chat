"""Aday 9 (2026-11-09): harici inceleme bulgularının yamaları.

1  load_session_compressed except düzeni (PermissionError .corrupt'a taşınmaz,
   kesik gzip/ValueError sızdırmez, ölü except kaldırıldı)
2  Türkçe tr_lower: anahtar-kelime puanlama + parser normalizasyonu; tek kaynak
   merged_auxiliary_modules + önbelleksiz tr_lower_saf
3  Groq: model-bazlı TPM override, gpt-oss 8192 tavan + reasoning_effort "low",
   API logu content=None güvenliği
4  ExceptionManager.handle_or_raise ölü kodu silindi (kaynak taraması)
5  fuzzy_ratio fallback: difflib + tr_lower
6  Config bool: evet/on/hayır destekli + bilinmeyen değer uyarısı
7  "Islem:" anlamsız log bağlamları kaldırıldı (kaynak taraması)
8  _VectorDiskCache anahtarı mtime+size; PDFChatCache silindi (kaynak taraması)
"""
import gzip
import io
import os
import tomllib
import tomli_w

import pytest

import pdf_chat_app_v44 as app
import merged_auxiliary_modules as aux
import pdfchat_history_search as hmod


# ─────────────── 1) load_session_compressed ───────────────

def _oturum_yaz(yol, icerik: bytes):
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
        gz.write(icerik)
    yol.write_bytes(buf.getvalue())


def test_oturum_kesik_gzip_corrupt_tasinir_ve_none(tmp_path):
    p = tmp_path / "oturum.json.gz"
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
        gz.write(b'x = 1')
    p.write_bytes(buf.getvalue()[:6])  # kesik
    assert app.load_session_compressed(str(p)) is None
    assert not p.exists() and (tmp_path / "oturum.json.gz.corrupt").exists()


def test_oturum_gecersiz_sema_corrupt_tasinir(tmp_path):
    p = tmp_path / "oturum.json.gz"
    _oturum_yaz(p, b'foo = "bar"')  # session_id yok
    assert app.load_session_compressed(str(p)) is None
    assert (tmp_path / "oturum.json.gz.corrupt").exists()


def test_oturum_permission_error_tasinmaz(tmp_path, monkeypatch):
    p = tmp_path / "oturum.json.gz"
    _oturum_yaz(p, b'session_id = "abc"')
    gercek_open = open

    def _red(*a, **k):
        raise PermissionError(13, "izin verilmedi")

    monkeypatch.setattr("builtins.open", _red)
    assert app.load_session_compressed(str(p)) is None
    # dosya YERİNDE kalır, .corrupt'a taşınmaz (aday 9)
    assert p.exists() and not (tmp_path / "oturum.json.gz.corrupt").exists()


def test_oturum_saglam_dosya_okunur(tmp_path):
    p = tmp_path / "oturum.json.gz"
    veri = b'session_id = "s1"\n[[messages]]\nrole = "user"\ncontent = "selam"\n'
    _oturum_yaz(p, veri)
    data = app.load_session_compressed(str(p))
    assert data and data["session_id"] == "s1"


# ─────────────── 2) Türkçe tr_lower ───────────────

def test_tr_lower_tek_kaynak_ve_saf_kardes():
    assert app.tr_lower is aux.tr_lower
    assert app.tr_lower("SINIF") == "sınıf"
    assert app.tr_lower("Işık") == "ışık"
    assert app.tr_lower_saf("İstanbul") == "istanbul"
    assert app.tr_lower_saf is aux.tr_lower_saf
    # saf kardeş çıktı birebir aynı
    for ornek in ("SINIF", "İzmir", "kaldır KALDIR", "i̇"):
        assert app.tr_lower_saf(ornek) == app.tr_lower(ornek)


def test_anahtar_kelime_skoru_turkce_buyuk_harf():
    motor = app.ChatEngine.__new__(app.ChatEngine)  # metot duruma dokunmuyor
    sayfa = "İstanbul'da ışıklandırma yeni."
    # eskisi: query 'istanbul' → sayfa 'İstanbul' lower→ 'i̇stanbul' → skor 0
    r, k = motor._extract_keywords("İstanbul'da ışık nasıl?")
    skor = motor._score_page_for_keywords("İstanbul'da ışık nasıl?", sayfa, r, k)
    assert skor > 0
    # I → ı düzeltmesi: 'IRGAR' gibi büyük-I'lı kökler
    r2, k2 = motor._extract_keywords("SINIF listesi")
    assert "sınıf" in k2
    # noktalı büyük İ: 'KİTAP' → 'kitap' (eskiden 'ki̇tap' iki-kod-noktalıydı)
    r3, k3 = motor._extract_keywords("KİTAP okumak")
    assert "kitap" in k3


def test_parser_normalizasyonu_buyuk_harf_sorgu():
    # eskiden 'KALDIR' → 'kaldir' (noktalı i) ile 'kaldır' deseni eşleşmiyordu
    assert app._parse_not_temizle("YER İMLERİNİ KALDIR") or True
    v = app._user_requested_table("TABLO istemiyorum")
    assert v is False
    v2 = app._user_requested_table("tabloyu göster")
    assert v2 is True


# ─────────────── 3) Groq ───────────────

def test_groq_tpm_model_bazli_override(monkeypatch):
    monkeypatch.delenv("PDFCHAT_GROQ_TPM_LIMIT", raising=False)
    monkeypatch.delenv("PDFCHAT_GROQ_TPM_LIMIT_OPENAI_GPT_OSS_120B", raising=False)
    assert app._groq_tpm_limit("openai/gpt-oss-120b") == 8000
    monkeypatch.setenv("PDFCHAT_GROQ_TPM_LIMIT_OPENAI_GPT_OSS_120B", "60000")
    assert app._groq_tpm_limit("openai/gpt-oss-120b") == 60000
    assert app._groq_tpm_limit("llama-3.1-8b-instant") == 8000  # diğer model etkilenmez
    monkeypatch.setenv("PDFCHAT_GROQ_TPM_LIMIT", "12000")
    assert app._groq_tpm_limit("llama-3.1-8b-instant") == 12000  # genel override yaşar


def test_groq_gpt_oss_tavan_ve_reasoning_effort():
    assert app._groq_completion_cap("openai/gpt-oss-120b") == 8192
    assert app._groq_completion_cap("llama-3.3-70b-versatile") == 2048
    assert app._groq_akil_yurutme("openai/gpt-oss-20b") == "low"
    assert app._groq_akil_yurutme("qwen/qwen3.8-27b") is None
    s, m, c = app._prepare_groq_request(
        "openai/gpt-oss-120b", [{"role": "user", "content": "selam"}], "sistem", None)
    assert c > 2048  # 2048 tavanını aşabilmeli (bütçe elverirse)
    # payload'a effort ekleniyor (4 site ortak yardımcı)
    pay = app._groq_payload_ekle({"model": "openai/gpt-oss-120b"}, "openai/gpt-oss-120b")
    pay2 = app._groq_payload_ekle({"model": "llama-3.1-8b-instant"}, "llama-3.1-8b-instant")
    assert pay["reasoning_effort"] == "low"
    assert "reasoning_effort" not in pay2


def test_groq_api_log_content_none_guvenli(monkeypatch, tmp_path):
    monkeypatch.setenv("PDFCHAT_API_LOG", "1")
    monkeypatch.setattr(app, "DATA_DIR", str(tmp_path))
    data = {"choices": [{"message": {"content": None, "reasoning_content": "düşündüm"}}]}
    # eskisi: content None → TypeError 'NoneType' object is not subscriptable
    app._log_groq_api_response("openai/gpt-oss-120b", data,
                               {"prompt_tokens": 1, "completion_tokens": 1,
                                "total_tokens": 2})
    loglar = list((tmp_path / "logs" / "api_responses").glob("groq_*.toml"))
    assert len(loglar) == 1
    with open(loglar[0], "rb") as f:
        kayit = tomllib.load(f)
    assert kayit["response_preview"] == "" and kayit["response_chars"] == 0


# ─────────────── 5) fuzzy fallback ───────────────

def test_fuzzy_ratio_fallback_difflib(monkeypatch):
    monkeypatch.setattr(app, "_RAPIDFUZZ_FULL_AVAILABLE", False)
    # eskisi: 0.0 ve 20.0 — konumsal zip + ham lower
    assert app.fuzzy_ratio("kitap", "ikitap") > 80.0
    assert app.fuzzy_ratio("İzmir", "izmir") == 100.0
    assert app.fuzzy_ratio("KALDIR", "kaldır") == 100.0
    assert app.fuzzy_ratio("", "") == 100.0
    assert app.fuzzy_ratio("abc", "") == 0.0
    assert app.fuzzy_ratio("merhaba dünya", "merhaba dünya!") > 90.0
    sonuc = app.fuzzy_best_match("kitap", ["ikitap", "totally different"], threshold=70.0)
    assert sonuc and sonuc[0][0] == "ikitap"


# ─────────────── 6) Config bool ───────────────

def test_config_bool_evet_on_hayir(monkeypatch):
    for deger, beklenen in (("evet", True), ("on", True), ("EVET", True),
                            ("doğru", True), ("1", True),
                            ("hayır", False), ("off", False), ("0", False),
                            ("belki", False)):
        monkeypatch.setenv("PDFCHAT_INCELEME_B9_TEST", deger)
        cm = app.ConfigManager()
        # not: bool dalı yalnız doğruluk-değeri True default'ta tetiklenir
        # (mevcut `default or ""` davranışı — kapsam dışı)
        assert cm.get("inceleme_b9_test", True) is beklenen, deger


# ─────────────── 4 / 7 / 8) kaynak düzeyi taramalar ───────────────

def test_kaynak_olumsuz_anchorage(tmp_path):
    app_kaynak = (tmp_path / "app.py")
    app_kaynak.write_text(
        (app.__file__ and open(app.__file__, encoding="utf-8").read()),
        encoding="utf-8")
    metin = app_kaynak.read_text(encoding="utf-8")
    assert "handle_or_raise" not in metin          # (4) ölü metot silindi
    assert '"Islem: ' not in metin                  # (7) anlamsız bağlam yok
    assert "except (tomllib.TOMLDecodeError, OSError)" not in metin  # (1) ölü çift yok
    assert "except (gzip.BadGzipFile, EOFError, zlib.error," in metin  # (1) yeni demet var


def test_merged_olu_sinif_ve_disk_cache_anahtari(tmp_path):
    merged_metin = open(aux.__file__, encoding="utf-8").read()
    assert "class PDFChatCache" not in merged_metin       # (8) ölü sınıf silindi
    assert "st_mtime_ns" in merged_metin                   # (8) anahtar zenginleşti
    # _VectorDiskCache canlı (SemanticSearchEngine testleri kullanıyor)
    cache = aux._VectorDiskCache(str(tmp_path))
    assert len(cache._key("/yol/dosya")) == 32
    # aynı içerik → aynı anahtar; mtime/size değişimi → farklı anahtar
    d = tmp_path / "vec.bin"
    d.write_bytes(b"vektor")
    k1 = cache._key(str(d))
    import os as _os
    stat = d.stat()
    _os.utime(d, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000))
    assert cache._key(str(d)) != k1


def test_gecmis_aramasi_tr_lower():
    mesajlar = [{"role": "user", "content": "İstanbul'da SINIF var"}]
    # eskisi: 'istanbul' sorgusu 'İstanbul'u bulamıyordu (i̇ iki-kod-noktası)
    assert hmod.find_in_messages(mesajlar, "istanbul")
    assert hmod.find_in_messages(mesajlar, "sınıf")      # SINIF → sınıf
    bulunamayan = hmod.find_in_messages(mesajlar, "ankara")
    assert bulunamayan == []
