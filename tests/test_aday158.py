"""aday-158: OpenRouter kalan kredi + gunluk kullanim gosterimi.

Kapsam: yalniz limit_remaining + usage_daily sayisal ise metne girer;
null/missing/string/bool alanlar atlanir; anahtar etiketi (label) ve
anahtar degeri metne girmez; alan yoksa eski dogrulandi metni aynidir;
401/403 davranisi degismez. Alan tipleri docs'tan: number|null
(https://openrouter.ai/docs/api/api-reference/api-keys/get-current-key).
"""

import pytest

import pdf_chat_app_v44 as v44


class _Resp:
    def __init__(self, code, data):
        self.status_code = code
        self._data = data
        self.closed = False

    def json(self):
        return self._data

    def close(self):
        self.closed = True


def _kur(monkeypatch, code, data):
    urls = []

    def get(url, **kw):
        urls.append(url)
        return _Resp(code, data)

    monkeypatch.setattr(v44.requests, "get", get)
    return urls


def test_158_kalan_ve_bugun_metne_girer(monkeypatch):
    _kur(monkeypatch, 200, {"data": {"limit_remaining": 74.5,
                                     "usage_daily": 25.5,
                                     "label": "sk-or-v1-au7...890"}})
    kind, msg = v44._check_models_cloud_key("openrouter", "sk-or-v1-real")
    assert kind == "ok"
    assert "anahtarı geçerli (kalan $74.50, bugün $25.50)" in msg  # aday-194: i18n sözlüğü tr="bugün"
    assert "sk-or-v1-au7" not in msg  # etiket okunmaz
    assert "sk-or-v1-real" not in msg


def test_158_yalniz_kalan_varsa_yalniz_o(monkeypatch):
    _kur(monkeypatch, 200, {"data": {"limit_remaining": 10}})
    kind, msg = v44._check_models_cloud_key("openrouter", "sk-or-x")
    assert kind == "ok"
    assert "kalan $10.00" in msg
    assert "bugün" not in msg  # aday-194: bugün-kısmı yokluğu


def test_158_yalniz_bugun_varsa_yalniz_o(monkeypatch):
    _kur(monkeypatch, 200, {"data": {"usage_daily": 0}})
    kind, msg = v44._check_models_cloud_key("openrouter", "sk-or-y")
    assert kind == "ok"
    assert "bugün $0.00" in msg
    assert "kalan" not in msg


def test_158_alan_yoksa_eski_metin(monkeypatch):
    _kur(monkeypatch, 200, {"data": {"usage": 1.5}})
    kind, msg = v44._check_models_cloud_key("openrouter", "sk-or-z")
    assert (kind, msg) == ("ok", "✓ OpenRouter anahtarı geçerli")


def test_158_null_ve_sayi_disi_alanlar_atlanir(monkeypatch):
    _kur(monkeypatch, 200, {"data": {"limit_remaining": None,
                                     "usage_daily": "25.5"}})
    kind, msg = v44._check_models_cloud_key("openrouter", "sk-or-s")
    assert kind == "ok"
    assert "$" not in msg
    # bool da sayi sayilmaz
    assert v44._openrouter_kalan_metni(
        {"limit_remaining": True, "usage_daily": 3}) == " (bugün $3.00)"


def test_158_hata_durumlari_ayni(monkeypatch):
    _kur(monkeypatch, 401, {"error": "nope"})
    kind, _msg = v44._check_models_cloud_key("openrouter", "kotu")
    assert kind == "err"
    _kur(monkeypatch, 403, {"error": "nope"})
    kind2, _m2 = v44._check_models_cloud_key("openrouter", "kotu2")
    assert kind2 == "warn"
