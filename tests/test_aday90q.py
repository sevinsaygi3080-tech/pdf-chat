"""aday-90q: birim-normalizasyon (DIŞ-ANALİZ-12 #P2-6) + ollama-key taban-URL.

Dış-analizin "birim karışıklığı" üç somut yeri + key-check hedefi (kod-kanıtı
2026-11-17, isimle-arama; satırlar 90m/o/p yamalarıyla kaymıştır):
(1) _call_economic_summary_once guard'ı UTF-8 BAYT sayıp TOKEN limitiyle
    (num_ctx) karşılaştırıyordu → Türkçe UTF-8'de bayt ≥ token olduğundan
    SAHTE "bütçe aşılıyor" reddi mümkündü. Artık token-estimatörü
    (strict_tokenizer birebir; yoksa hibrit tahmin — bytes//3 tavanı korunur,
    konservatif yönde). test_economic_summary'nin 'ş'*2000/2048 reddi
    yerinde kalır (estimatör 2385 > 2048).
(2) _check_cohere_token_budget aynı .get'i İKİ farklı default'la (4096/8192)
    çağırıyordu → tek lookup (8192); bilinmeyen-modelde sayısal davranış
    birebir korunur (eski min(4096,4096)=4096; yeni min(8192,4096)=4096).
(3) _groq_estimate ile _groq_estimate_without_loading aynı headroom formülünü
    İKİ kopya tutuyordu → _groq_headroom tek tanım; sayısal eşitlik pinli.
(4) _check_ollama_cloud_key taban-URL'si hardcoded → _ollama_base_url()
    (chat-trafiğiyle AYNI hedef; default yapılandırmada ollama.com —
    test_ollama_key_validation'ın URL assert'i birebir korunur).
"""
import pathlib

import pytest

app = pytest.importorskip("pdf_chat_app_v44")

SRC = (pathlib.Path(__file__).resolve().parents[1] / "src"
       / "pdf_chat_app_v44.py").read_text(encoding="utf-8")


def _govde(baslangic: str, sonraki: str) -> str:
    b0 = SRC.index(baslangic)
    b1 = SRC.index(sonraki, b0)
    return SRC[b0:b1]


# ════════════════ pinler ════════════════

def test_90q_guard_bayt_yok_token_var():
    govde = _govde("def _call_economic_summary_once",
                   "\nclass ScrollableChatFrame")
    assert 'Güvenlikli token bütçesi aşılıyor' in govde          # mesaj-korunur
    assert ".encode(" not in govde                                # bayt-sayımı-YOK
    assert govde.count("_groq_estimate_without_loading") == 3     # guard + 2-strict
    assert "+ max_tokens + 512 > context_limit" in govde          # marj-korunur


def test_90q_cohere_tek_default():
    govde = _govde("def _check_cohere_token_budget",
                   "\ndef _log_cohere_api_response")
    assert govde.count("COHERE_MODEL_LIMITS.get(model,") == 1     # TEK-lookup
    assert "COHERE_MODEL_LIMITS.get(model, 8192)" in govde
    assert ".get(model, 4096)" not in govde


def test_90q_headroom_tek_tanim():
    assert SRC.count("def _groq_headroom") == 1
    govde = _govde("def _groq_headroom", "def _prepare_groq_request")
    assert govde.count("return _groq_headroom(") == 2             # iki-estimatör
    assert govde.count("1.35") == 1                               # formül-yalnız-helperde


def test_90q_ollama_key_pinleri():
    # aday-156: ağ gövdesi _ag altında; pinler orayı okur (davranış aynı).
    govde = _govde("def _check_ollama_cloud_key_ag", "\ndef ")
    assert '_ollama_base_url() + "/api/usage?range=24h"' in govde
    assert "https://ollama.com/api/usage" not in govde            # hardcoded-GİTTİ


# ════════════════ davranış ════════════════

def test_90q_guard_sahte_red_kalkti_http_yok(monkeypatch):
    # 48000-char Türkçe mesaj = 96000 BAYT ama ~32K-token tavanlı estimatörle
    # 40960-token num_ctx'e SİĞAR. Eski-bayt-guard 97712 > 40960 → ValueError
    # (SAHTE red); yeni-guard geçer ve istek aşamasına ulaşır → ağ-monkeypatch
    # bağlantı-hatası verir (istek GİTTİğinin kanıtı; ValueError ASLA değil).
    def post(*a, **k):
        import requests as _r
        raise _r.exceptions.ConnectionError("kapali-90q")

    monkeypatch.setattr(app.requests, "post", post)
    mesaj = "ğışçöü" * 8000
    bayt = len(("s" + mesaj).encode("utf-8"))
    assert bayt + 500 + 512 > 40960                               # eski-guard REDDederdi
    with pytest.raises(app.RetryableAPIError):                    # ValueError-DEĞİL
        app._call_economic_summary_once(
            "ollama", "x", "m", mesaj, "s", lambda: False,
            max_tokens=500, context_limit=40960)


def test_90q_guard_gercek_red_yerinde():
    # gerçek-taşma hâlâ engellenir + HTTP-YOK (bayt-çağrısı-olmadığı için
    # requests.post'a dokunmaya gerek yok — guard dispatch'ten ÖNCE)
    with pytest.raises(ValueError):
        app._call_economic_summary_once(
            "ollama", "x", "m", "merhaba", "s", lambda: False,
            max_tokens=500, context_limit=10)


def test_90q_cohere_davranis_korunur():
    # bilinmeyen-model: max_completion None → 4096 (eskiyle-birebir)
    assert app._check_cohere_token_budget("bilinmeyen-90q", "kısa metin", 2, None) == 4096
    # ≥128k-bilinen-model: None → cap 8192
    buyuk = next((m for m, v in app.COHERE_MODEL_LIMITS.items() if v >= 128_000), None)
    if buyuk:
        assert app._check_cohere_token_budget(buyuk, "kısa metin", 2, None) == 8192
    # max_completion verilirse saygı: min(verilen, headroom), taban 64
    assert app._check_cohere_token_budget("bilinmeyen-90q", "kısa metin", 2, 100) == 100


def test_90q_headroom_esitlik_eski_formulle():
    ornekler = [
        ("a" * 97, [{"role": "user", "content": "b" * 53}]),
        ("ğışçöü" * 31, [{"role": "user", "content": "öçşü" * 17},
                         {"role": "assistant", "content": "yanıt"},
                         {"role": "user", "content": "devam"}]),
    ]
    for sistem, msgs in ornekler:
        metin = sistem + "".join(str(m.get("content", "")) for m in msgs)
        # ESKİ _groq_estimate formülü (estimate_tokens-kolu)
        eski1 = max(int(app.estimate_tokens(metin) * 1.35),
                    len(metin.encode("utf-8")) // 3) + 20 * (len(msgs) + 1)
        assert app._groq_estimate(sistem, msgs) == eski1
        # ESKİ without_loading formülü (tokenizer=None → hibrit-blend)
        by_chars = int(len(metin) / 2.8) + 1
        by_words = int(len(metin.split()) * 1.3 * 1.15) + 1
        tkn = int(by_chars * .55 + by_words * .45) if metin else 0
        eski2 = max(int(tkn * 1.35), len(metin.encode("utf-8")) // 3) + 20 * (len(msgs) + 1)
        assert app._groq_estimate_without_loading(sistem, msgs, None) == eski2


def test_90q_ollama_key_ayni_taban(monkeypatch):
    """Key-check chat-trafiğiyle AYNI tabanı hedefler; default ollama.com."""
    import requests as _r

    class Response:
        status_code = 200
        def json(self): return {"totals": {}}
        def close(self): pass

    yakalanan: list[str] = []

    def get(url, **k):
        yakalanan.append(url)
        return Response()

    monkeypatch.setattr(app.requests, "get", get)
    monkeypatch.setattr(app, "_ollama_base_url", lambda: "http://localhost:11434")
    app._ANAHTAR_KONTROL_ONBELLEGI.clear()  # aday-156: ayni-anahtar kaydi temizle
    durum, mesaj = app._check_ollama_cloud_key("test-key-90q")
    assert yakalanan == ["http://localhost:11434/api/usage?range=24h"]
    assert (durum, mesaj) == ("ok", "✓ Ollama anahtarı doğrulandı")

    monkeypatch.setattr(app, "_ollama_base_url", lambda: "https://ollama.com")
    app._ANAHTAR_KONTROL_ONBELLEGI.clear()  # aday-156: taban degisti, yeni ag
    app._check_ollama_cloud_key("test-key-90q")
    assert yakalanan[-1] == "https://ollama.com/api/usage?range=24h"  # default-değişmez
