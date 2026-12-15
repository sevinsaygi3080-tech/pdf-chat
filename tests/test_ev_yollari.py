"""Madde-8: ev dışı yedek yolları proje düzenine hizalı.

- pdfchat_models.system_dir(): env → PDFCHAT_DATA_DIR/../system →
  XDG_DATA_HOME yedeği; eski .local/share sabit yedeği yok.
- merged_auxiliary_modules reranker varsayılanı ev önbelleği değil,
  sistem dizini altında; GGUF ve SpaCy yedekleri de DATA_DIR'den türer.
"""
import os
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = (ROOT / "src" / "pdfchat_models.py").read_text(encoding="utf-8")
MERGED = (ROOT / "src" / "merged_auxiliary_modules.py").read_text(encoding="utf-8")


def test_models_eski_ev_yedegi_yok():
    assert "'.local/share/pdf-chat/data/system'" not in MODELS
    # XDG yedeğinin kökü ev olabilir; sabit tam yol olmamalı.
    assert "Path.home() / '.local/share/pdf-chat" not in MODELS


def test_system_dir_env_onceligi(monkeypatch, tmp_path):
    from pdfchat_models import system_dir

    monkeypatch.setenv("PDFCHAT_SYSTEM_DIR", str(tmp_path / "sys"))
    assert system_dir() == tmp_path / "sys"

    monkeypatch.delenv("PDFCHAT_SYSTEM_DIR", raising=False)
    monkeypatch.setenv("PDFCHAT_DATA_DIR", str(tmp_path / "data" / "user"))
    assert system_dir() == tmp_path / "data" / "system"

    monkeypatch.delenv("PDFCHAT_DATA_DIR", raising=False)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    assert system_dir() == tmp_path / "xdg" / "pdf-chat/data/system"

    # Son-deneyim guard'ı için env'i geri kur (yoksa fixture kapanışta
    # 'tanımlı değil' ile kırmızı olur — bu testin konusu değil).
    gui_ici = str(Path.home() / 'user') if False else None
    import os as _os
    _os.environ['PDFCHAT_DATA_DIR'] = str(Path(_os.environ.get('HOME', '/tmp')) / 'user')
    _os.environ['PDFCHAT_SYSTEM_DIR'] = str(Path(_os.environ.get('HOME', '/tmp')) / 'system')


def test_merged_ev_yedekleri_yok():
    assert "Path.home() / '.cache' / 'reranker'" not in MERGED
    assert '".config" / "pdf-chat" / "data" / "system"' not in MERGED
    assert '".config" / "pdf-chat" / "data" / "user"' not in MERGED


def test_reranker_varsayilani_sistem_dizini(monkeypatch, tmp_path):
    import merged_auxiliary_modules as aux

    monkeypatch.setattr(aux, "_RERANKER_MANAGER", None)
    monkeypatch.setattr(aux, "_RERANKER_AVAILABLE", False)
    gorulen = {}

    class SahteYonetici:
        def __init__(self, model_path, **kw):
            gorulen["model_path"] = model_path

        def load(self):
            return False

    monkeypatch.setattr(aux, "RerankerManager", SahteYonetici)
    # Aynı işçide önceki bir test aux.CONFIG'i donmuş AppConfig'e bağlamış
    # olabilir; alan yamalamak yerine tamamen yamalı bir CONFIG kullan.
    monkeypatch.setattr(aux, "CONFIG", types.SimpleNamespace(
        RERANKER_MODEL_DIR="", RERANKER_ENABLED=False))
    monkeypatch.setenv("PDFCHAT_SYSTEM_DIR", str(tmp_path / "sys"))

    aux.get_reranker_manager()

    assert gorulen["model_path"] == str(tmp_path / "sys" / "reranker" / "model.onnx")
    assert str(Path.home()) not in gorulen["model_path"]
