"""Oturum mesaj kimliği/revizyonu ve çoklu-örnek birleştirme testleri."""
from __future__ import annotations

from pathlib import Path

import pdf_chat_app_v44 as app


def _pdf(path: Path, icerik: bytes = b"%PDF-1.4 test") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(icerik)
    return path


def _icerik(mesajlar):
    return [{k: v for k, v in m.items() if k not in ("id", "rev")}
            for m in mesajlar]


def _sakla(pdf: Path, sid: str, mesajlar):
    app.save_pdf_session(str(pdf), sid, mesajlar)
    return app.load_pdf_session(str(pdf), sid)


def test_kayit_kalici_mesaj_kimligi_ve_revizyon_tasir(tmp_path):
    pdf = _pdf(tmp_path / "kimlik.pdf")
    sid = "20261231_100000_aaaa1111"
    ilk = _sakla(pdf, sid, [{"role": "user", "content": "soru"}])

    assert ilk[0]["id"].startswith("msg-")
    assert ilk[0]["rev"] == 1
    tekrar = app.load_pdf_session(str(pdf), sid)
    assert tekrar[0]["id"] == ilk[0]["id"]

    raw = app._pdf_oturum_verisini_oku(app._get_pdf_session_path(str(pdf)))
    assert raw["_meta"]["schema_version"] == app._OTURUM_SEMA_SURUMU
    assert raw["_meta"]["session_revisions"][app._session_key(sid)] >= 1
    assert raw[app._session_key(sid)][0]["id"] == ilk[0]["id"]


def test_eski_mesajlar_kararli_kimlik_alir(tmp_path):
    pdf = _pdf(tmp_path / "eski.pdf")
    sid = "20261231_101000_bbbb2222"
    hedef = Path(app._get_pdf_session_path(str(pdf)))
    hedef.parent.mkdir(parents=True, exist_ok=True)
    app._pdf_oturum_dosyasini_yaz(str(hedef), {
        "_meta": {"pdf_path": str(pdf)},
        app._session_key(sid): [
            {"role": "user", "content": "eski soru"},
            {"role": "assistant", "content": "eski yanit"},
        ],
    })

    ilk = app.load_pdf_session(str(pdf), sid)
    ikinci = app.load_pdf_session(str(pdf), sid)
    assert [m["id"] for m in ilk] == [m["id"] for m in ikinci]
    assert all(m["rev"] == 1 for m in ilk)

    app.save_pdf_session(str(pdf), sid, ilk)
    raw = app._pdf_oturum_verisini_oku(str(hedef))
    assert raw[app._session_key(sid)][0]["id"] == ilk[0]["id"]
    assert raw["_meta"]["schema_version"] == app._OTURUM_SEMA_SURUMU


def test_es_zamanli_eklemeler_kaybolmaz(tmp_path):
    pdf = _pdf(tmp_path / "ekleme.pdf")
    sid = "20261231_102000_cccc3333"
    baslangic = _sakla(pdf, sid, [{"role": "user", "content": "kok"}])
    a = app.load_pdf_session(str(pdf), sid)
    b = app.load_pdf_session(str(pdf), sid)

    a.append({"role": "assistant", "content": "A ekledi"})
    app.save_pdf_session(str(pdf), sid, a)
    b.append({"role": "assistant", "content": "B ekledi"})
    app.save_pdf_session(str(pdf), sid, b)

    sonuc = app.load_pdf_session(str(pdf), sid)
    assert [m["content"] for m in sonuc] == [
        "kok", "A ekledi", "B ekledi"]
    assert sonuc[0]["id"] == baslangic[0]["id"]
    assert len({m["id"] for m in sonuc}) == 3


def test_ayni_icerikli_mesajlar_ayri_kimlik_korur(tmp_path):
    pdf = _pdf(tmp_path / "tekrar.pdf")
    sid = "20261231_103000_dddd4444"
    mesajlar = _sakla(pdf, sid, [
        {"role": "user", "content": "ayni"},
        {"role": "user", "content": "ayni"},
    ])
    assert len(mesajlar) == 2
    assert mesajlar[0]["id"] != mesajlar[1]["id"]

    app.save_pdf_session(str(pdf), sid, mesajlar + [
        {"role": "user", "content": "ayni"}])
    sonuc = app.load_pdf_session(str(pdf), sid)
    assert len(sonuc) == 3
    assert len({m["id"] for m in sonuc}) == 3


def test_es_zamanli_ayni_icerikli_ilk_kayitlar_kaybolmaz(tmp_path):
    pdf = _pdf(tmp_path / "ayni_ekleme.pdf")
    sid = "20261231_103500_aaaa5555"
    a = [{"role": "user", "content": "ayni soru"}]
    b = [{"role": "user", "content": "ayni soru"}]
    app.save_pdf_session(str(pdf), sid, a)
    app.save_pdf_session(str(pdf), sid, b)

    sonuc = app.load_pdf_session(str(pdf), sid)
    assert [m["content"] for m in sonuc] == ["ayni soru", "ayni soru"]
    assert sonuc[0]["id"] != sonuc[1]["id"]


def test_silme_eski_ornegi_diriltmez(tmp_path):
    pdf = _pdf(tmp_path / "silme.pdf")
    sid = "20261231_104000_eeee5555"
    baslangic = _sakla(pdf, sid, [
        {"role": "user", "content": "silinecek"},
        {"role": "assistant", "content": "kalacak"},
    ])
    silinecek = baslangic[0]["id"]
    a = app.load_pdf_session(str(pdf), sid)
    b = app.load_pdf_session(str(pdf), sid)

    a = [m for m in a if m["id"] != silinecek]
    app.save_pdf_session(str(pdf), sid, a, deleted_ids=[silinecek])
    b.append({"role": "assistant", "content": "B nin yeni mesaji"})
    app.save_pdf_session(str(pdf), sid, b)
    sonuc = app.load_pdf_session(str(pdf), sid)
    assert silinecek not in {m["id"] for m in sonuc}
    assert [m["content"] for m in sonuc] == [
        "kalacak", "B nin yeni mesaji"]

    raw = app._pdf_oturum_verisini_oku(app._get_pdf_session_path(str(pdf)))
    assert silinecek in raw["_tombstones"][app._session_key(sid)]

    app.save_pdf_session(str(pdf), sid, baslangic)
    sonuc2 = app.load_pdf_session(str(pdf), sid)
    assert silinecek not in {m["id"] for m in sonuc2}


def test_duzenleme_revizyonu_artirir(tmp_path):
    pdf = _pdf(tmp_path / "duzenleme.pdf")
    sid = "20261231_105000_ffff6666"
    ilk = _sakla(pdf, sid, [{"role": "user", "content": "ilk"}])
    ilk[0]["content"] = "duzenlendi"
    app.save_pdf_session(str(pdf), sid, ilk)

    sonuc = app.load_pdf_session(str(pdf), sid)
    assert sonuc[0]["content"] == "duzenlendi"
    assert sonuc[0]["id"] == ilk[0]["id"]
    assert sonuc[0]["rev"] == 2


def test_oturum_silme_eski_kopyayi_diriltmez(tmp_path):
    pdf = _pdf(tmp_path / "tumunu_sil.pdf")
    sid = "20261231_106000_7777aaaa"
    baslangic = _sakla(pdf, sid, [{"role": "user", "content": "eski"}])
    assert app.delete_session_from_pdf(str(pdf), sid) is True
    assert app.load_pdf_session(str(pdf), sid) is None

    app.save_pdf_session(str(pdf), sid, baslangic)
    assert app.load_pdf_session(str(pdf), sid) is None


def test_es_zamanli_ekleme_bos_silmede_korunur(tmp_path):
    pdf = _pdf(tmp_path / "bos_sil.pdf")
    sid = "20261231_107000_bbbb6666"
    baslangic = _sakla(pdf, sid, [
        {"role": "user", "content": "s1"},
        {"role": "assistant", "content": "c1"},
    ])
    a = app.load_pdf_session(str(pdf), sid)
    b = app.load_pdf_session(str(pdf), sid)
    b.append({"role": "assistant", "content": "B ekledi"})
    app.save_pdf_session(str(pdf), sid, b)

    silinen = [m["id"] for m in a]
    app.save_pdf_session(str(pdf), sid, [], deleted_ids=silinen)

    sonuc = app.load_pdf_session(str(pdf), sid)
    assert [m["content"] for m in sonuc] == ["B ekledi"]
    assert sonuc[0]["id"] not in silinen


def test_eski_revizyonlu_duzenleme_yeni_icerigi_ezmez(tmp_path):
    pdf = _pdf(tmp_path / "rev_cakisma.pdf")
    sid = "20261231_108000_cccc7777"
    ilk = _sakla(pdf, sid, [{"role": "user", "content": "ilk"}])
    a = app.load_pdf_session(str(pdf), sid)
    b = app.load_pdf_session(str(pdf), sid)
    a[0]["content"] = "yeni"
    app.save_pdf_session(str(pdf), sid, a)
    b[0]["content"] = "eski kopyadan"
    app.save_pdf_session(str(pdf), sid, b)

    sonuc = app.load_pdf_session(str(pdf), sid)
    assert sonuc[0]["id"] == ilk[0]["id"]
    assert sonuc[0]["content"] == "yeni"
    assert sonuc[0]["rev"] == 2

    app.save_pdf_session(str(pdf), sid, b)
    sonuc2 = app.load_pdf_session(str(pdf), sid)
    assert sonuc2[0]["content"] == "yeni"
    assert sonuc2[0]["rev"] == 2

def test_gecmis_sinirini_asan_kayitlar_temizlenir(tmp_path, monkeypatch):
    import dataclasses

    pdf = _pdf(tmp_path / "sinir.pdf")
    sid = "20261231_109000_dddd8888"
    monkeypatch.setattr(
        app, "CONFIG",
        dataclasses.replace(app.CONFIG, SESSION_HISTORY_MAX=3))
    mesajlar = [{"role": "user", "content": f"m{i}"} for i in range(5)]
    app.save_pdf_session(str(pdf), sid, mesajlar)

    sonuc = app.load_pdf_session(str(pdf), sid)
    assert [m["content"] for m in sonuc] == ["m2", "m3", "m4"]
    raw = app._pdf_oturum_verisini_oku(app._get_pdf_session_path(str(pdf)))
    mezar = raw["_tombstones"][app._session_key(sid)]
    assert len(mezar) == 2



def test_eski_mesaj_kimligi_konumdan_bagimsizdir():
    a = app._mesaj_kayitlarini_hazirla([
        {'role': 'user', 'content': 'birinci'},
        {'role': 'assistant', 'content': 'ikinci'},
    ])
    b = app._mesaj_kayitlarini_hazirla([
        {'role': 'assistant', 'content': 'ikinci'},
        {'role': 'user', 'content': 'birinci'},
    ])
    assert {m['content']: m['id'] for m in a} == {
        m['content']: m['id'] for m in b}


def test_cakisan_duzenleme_kurtarma_kaydina_alir(tmp_path):
    pdf = _pdf(tmp_path / "cakisma.pdf")
    sid = "20261231_107000_aaaa9999"
    ilk = _sakla(pdf, sid, [{"role": "user", "content": "ilk"}])
    kimlik = ilk[0]["id"]
    duzenleme = [{"id": kimlik, "rev": 1, "role": "user",
                  "content": "yerel düzenleme"}]
    assert app.save_pdf_session(str(pdf), sid, duzenleme) == []
    gelen = [{"id": kimlik, "rev": 1, "role": "user",
              "content": "eski örnek"}]
    cakismalar = app.save_pdf_session(str(pdf), sid, gelen)
    assert len(cakismalar) == 1
    assert cakismalar[0]["local"]["content"] == "yerel düzenleme"
    assert cakismalar[0]["incoming"]["content"] == "eski örnek"
    assert cakismalar[0]["winner"] == "yerel"

    raw = app._pdf_oturum_verisini_oku(app._get_pdf_session_path(str(pdf)))
    kayit = raw["_conflicts"][app._session_key(sid)]
    assert len(kayit) == 1 and kayit[0]["incoming"]["content"] == "eski örnek"
    sonuc = app.load_pdf_session(str(pdf), sid)
    assert sonuc[0]["content"] == "yerel düzenleme"
    assert sonuc[0]["rev"] == 2

    assert app.delete_session_from_pdf(str(pdf), sid)
    raw2 = app._pdf_oturum_verisini_oku(app._get_pdf_session_path(str(pdf)))
    assert app._session_key(sid) not in raw2.get("_conflicts", {})
    assert app._session_key(sid) not in raw2


def test_mezar_taslari_en_yeni_kayitlari_koruyarak_sikistirilir():
    from pdfchat_oturum_veri import oturum_mezarlarini_sikistir
    mezarlar = {f"msg-{i}": i + 1 for i in range(10)}
    sonuc = oturum_mezarlarini_sikistir(mezarlar, sinir=3)
    assert list(sonuc) == ["msg-7", "msg-8", "msg-9"]
    assert list(sonuc.values()) == [8, 9, 10]
    assert oturum_mezarlarini_sikistir({'a': 1}, sinir=0) == {}


def test_sikistirilan_mezar_taslari_ozet_kontroluyle_korunur():
    from pdfchat_oturum_veri import (
        oturum_mesajlarini_birlestir,
        oturum_mezarlarini_sikistir_ve_kaydet,
        tombstone_digest,
    )
    veri = {}
    mezarlar = {f"msg-{i}": i + 1 for i in range(600)}
    kalan = oturum_mezarlarini_sikistir_ve_kaydet(
        veri, "session_s1", mezarlar)
    assert len(kalan) == 500
    assert "msg-0" not in kalan
    ozetler = veri["_tombstone_digests"]["session_s1"]
    assert tombstone_digest("msg-0") in ozetler
    yeni = [{"id": "msg-0", "rev": 1, "role": "user", "content": "geri gelmemeli"}]
    sonuc, _mezarlar = oturum_mesajlarini_birlestir(
        [], yeni, {}, silinen_ozetler=set(ozetler))
    assert sonuc == []
