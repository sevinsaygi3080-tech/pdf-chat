"""aday-163: ag gunlugu yalniz yerelde kalir.

PDFCHAT_API_LOG=1 iken uc saglayici (Groq/Ollama/Cohere) yanit ozetini
DATA_DIR/logs/api_responses altina TOML olarak yazar. Kanit:
  1) kayit yalniz veri klasoru altinda olusur,
  2) klasor 0700, dosya 0600 (baska yerel kullanici okuyamaz),
  3) yazim sirasinda aga cikilmaz (socket + requests kapaliyken de yazar),
  4) veri klasoru disindaki bir yol istenirse hicbir sey yazilmaz,
  5) PDFCHAT_API_LOG kapaliyken hicbir dosya olusmaz.
"""

import socket
import stat
import tomllib

import pdf_chat_app_v44 as v44


def _ag_kapat(monkeypatch):
    def yasak(*a, **k):
        raise RuntimeError("Bu testte ag yasaktir")
    monkeypatch.setattr(socket.socket, "connect", yasak)
    monkeypatch.setattr(socket, "create_connection", yasak)
    monkeypatch.setattr(v44.requests, "post", yasak)
    monkeypatch.setattr(v44.requests, "get", yasak)


def _hazirla(monkeypatch, tmp_path):
    monkeypatch.setattr(v44, "DATA_DIR", str(tmp_path))
    monkeypatch.setenv("PDFCHAT_API_LOG", "1")
    _ag_kapat(monkeypatch)


def _kayitlar(tmp_path):
    return sorted((tmp_path / "logs" / "api_responses").glob("*.toml"))


def test_163_uclu_saglayici_yalniz_veri_klasorune_yazar(monkeypatch, tmp_path):
    _hazirla(monkeypatch, tmp_path)
    v44._log_groq_api_response(
        "llama-3.1-8b-instant",
        {"choices": [{"message": {"content": "kisa yanit"}}]},
        {"prompt_tokens": 2, "completion_tokens": 3, "total_tokens": 5},
    )
    v44._log_ollama_api_response("model-x", "http://127.0.0.1:11434/api", "yerel yanit")
    v44._log_cohere_api_response("command-r", "cohere yaniti")

    kayitlar = _kayitlar(tmp_path)
    assert [p.name.split("_")[0] for p in kayitlar] == ["cohere", "groq", "ollama"]
    for p in kayitlar:
        # Yol veri klasoru altinda; baska yere kopya yok.
        assert str(p).startswith(str(tmp_path))
        assert tomllib.loads(p.read_text(encoding="utf-8"))["provider"] in {
            "groq", "ollama", "cohere"}


def test_163_dosya_ve_klasor_izni_sahibe_ozel(monkeypatch, tmp_path):
    _hazirla(monkeypatch, tmp_path)
    v44._log_cohere_api_response("command-r", "gizli belge metni")
    kayit = _kayitlar(tmp_path)[0]
    assert stat.S_IMODE(kayit.stat().st_mode) == 0o600
    assert stat.S_IMODE(kayit.parent.stat().st_mode) == 0o700


def test_163_veri_klasoru_disina_yazmaz(monkeypatch, tmp_path):
    _hazirla(monkeypatch, tmp_path)
    disari = tmp_path.parent / "aday163-disari"
    disari.mkdir()
    (tmp_path / "logs").mkdir()
    # Kayit klasoru disariya baglanirsa yazim yapilmaz.
    (tmp_path / "logs" / "api_responses").symlink_to(disari, target_is_directory=True)
    v44._log_cohere_api_response("command-r", "cohere yaniti")
    assert list(disari.glob("*.toml")) == []


def test_163_bayrak_kapaliyken_dosya_yok(monkeypatch, tmp_path):
    monkeypatch.setattr(v44, "DATA_DIR", str(tmp_path))
    monkeypatch.delenv("PDFCHAT_API_LOG", raising=False)
    v44._log_groq_api_response(
        "llama-3.1-8b-instant",
        {"choices": [{"message": {"content": "x"}}]},
        {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
    )
    assert _kayitlar(tmp_path) == []


def test_163_yazim_agi_kullanmaz(monkeypatch, tmp_path):
    _hazirla(monkeypatch, tmp_path)
    # Ağ yasak: yazim yine de tamamlanir (yalnizca dosya islemi).
    v44._log_ollama_api_response("model-x", "http://127.0.0.1:11434/api", "yanit")
    assert len(_kayitlar(tmp_path)) == 1


def test_163_eski_yol_korumus_parcalar():
    """Uc cagri da ortak yaziciyi kullanir; ayri kopya kalmadi."""
    import inspect
    for fn in (v44._log_groq_api_response, v44._log_ollama_api_response,
               v44._log_cohere_api_response):
        kaynak = inspect.getsource(fn)
        assert "_api_log_yaz(" in kaynak
        assert "tomli_w.dump" not in kaynak
        assert "os.makedirs" not in kaynak
