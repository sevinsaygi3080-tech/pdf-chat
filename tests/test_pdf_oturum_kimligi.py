"""İçerik tabanlı PDF oturum kimliği testleri.

Aynı adlı PDF'ler birbirinin geçmişini ezmemeli; taşınan/yeniden
adlandırılan PDF'nin geçmişi içerik özetiyle bulunmalı; eski ad-bazlı
oturum dosyaları güvenle taşınmalı.
"""
from __future__ import annotations

import shutil
from pathlib import Path

import pdf_chat_app_v44 as app


def _icerik(mesajlar):
    if mesajlar is None:
        return None
    return [{k: v for k, v in m.items() if k not in ("id", "rev")}
            for m in mesajlar]


def _pdf(path: Path, icerik: bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(icerik)
    return path


def test_ayni_adli_farkli_pdfler_ayri_gecmis_tutulur(tmp_path):
    a = _pdf(tmp_path / "a" / "kitap.pdf", b"%PDF-1.4 birinci belge")
    b = _pdf(tmp_path / "b" / "kitap.pdf", b"%PDF-1.4 ikinci belge")
    sid = "20261230_100000_aaaa1111"
    app.save_pdf_session(str(a), sid, [{"role": "user", "content": "A"}])
    app.save_pdf_session(str(b), sid, [{"role": "user", "content": "B"}])

    assert app._get_pdf_session_path(str(a)) != app._get_pdf_session_path(str(b))
    assert _icerik(app.load_pdf_session(str(a), sid)) == [{"role": "user", "content": "A"}]
    assert _icerik(app.load_pdf_session(str(b), sid)) == [{"role": "user", "content": "B"}]
    assert not (Path(app.CONFIG.PDF_SESSIONS_DIR) / "kitap.pdf.toml").exists()


def test_tasinan_pdfnin_gecmisi_icerikle_bulunur(tmp_path):
    eski = _pdf(tmp_path / "eski" / "kitap.pdf", b"%PDF-1.4 tasinan belge")
    yeni = tmp_path / "yeni" / "baska_ad.pdf"
    yeni.parent.mkdir(parents=True, exist_ok=True)
    sid = "20261230_101000_bbbb2222"
    mesaj = [{"role": "assistant", "content": "gecmis"}]
    app.save_pdf_session(str(eski), sid, mesaj)

    shutil.move(str(eski), str(yeni))

    assert _icerik(app.load_pdf_session(str(yeni), sid)) == _icerik(mesaj)


def test_eski_ad_bazli_oturum_icerik_kimligine_tasinir(tmp_path):
    pdf = _pdf(tmp_path / "legacy.pdf", b"%PDF-1.4 eski dosya")
    sid = "20261230_102000_cccc3333"
    eski = Path(app._legacy_pdf_session_path(str(pdf)))
    eski.parent.mkdir(parents=True, exist_ok=True)
    veri = {
        "_meta": {"pdf_path": str(pdf)},
        app._session_key(sid): [{"role": "user", "content": "eski mesaj"}],
    }
    app.tomli_w.dump(veri, eski.open("wb"))
    eski.with_name(eski.name + ".migrated").unlink(missing_ok=True)

    assert _icerik(app.load_pdf_session(str(pdf), sid)) == [
        {"role": "user", "content": "eski mesaj"}
    ]
    yeni = Path(app._get_pdf_session_path(str(pdf)))
    assert yeni.exists()
    assert eski.exists()
    assert eski.with_name(eski.name + ".migrated").exists()
    assert _icerik(app.load_pdf_session(str(pdf), sid)) == [
        {"role": "user", "content": "eski mesaj"}
    ]


def test_baska_pdfnin_eski_dosyasi_tasinmaz(tmp_path):
    pdf = _pdf(tmp_path / "ortak.pdf", b"%PDF-1.4 yeni belge")
    baska = _pdf(tmp_path / "baska.pdf", b"%PDF-1.4 baska belge")
    sid = "20261230_103000_dddd4444"
    eski = Path(app._legacy_pdf_session_path(str(pdf)))
    eski.parent.mkdir(parents=True, exist_ok=True)
    veri = {
        "_meta": {"pdf_path": str(baska)},
        app._session_key(sid): [{"role": "user", "content": "yanlis belge"}],
    }
    app.tomli_w.dump(veri, eski.open("wb"))

    assert app.load_pdf_session(str(pdf), sid) is None
    assert eski.exists()
    assert not Path(app._get_pdf_session_path(str(pdf))).exists()


def test_bozuk_oturum_dosyasi_kenara_alinir(tmp_path):
    pdf = _pdf(tmp_path / "bozuk.pdf", b"%PDF-1.4 bozuk oturum")
    sid = "20261230_104500_abab1212"
    hedef = Path(app._get_pdf_session_path(str(pdf)))
    hedef.parent.mkdir(parents=True, exist_ok=True)
    hedef.write_bytes(b"bozuk toml {")
    mesaj = [{"role": "user", "content": "kurtarilan"}]

    app.save_pdf_session(str(pdf), sid, mesaj)

    assert _icerik(app.load_pdf_session(str(pdf), sid)) == _icerik(mesaj)
    assert list(hedef.parent.glob("*.bozuk"))
    assert not list(hedef.parent.glob(f"{hedef.stem}.*.toml"))


def test_olmayan_pdf_yol_kimligiyle_calisir(tmp_path):
    yok = str(tmp_path / "silinmis.pdf")
    sid = "20261230_104000_eeee5555"
    app.save_pdf_session(yok, sid, [{"role": "user", "content": "yol"}])
    assert Path(app._get_pdf_session_path(yok)).name.startswith("path-")
    assert _icerik(app.load_pdf_session(yok, sid)) == [{"role": "user", "content": "yol"}]


def test_okunamayan_pdf_sonradan_okununca_oturum_tasinir(tmp_path):
    pdf_yolu = tmp_path / "sonradan.pdf"
    sid = "20261230_105000_ffff6666"
    mesaj = [{"role": "user", "content": "yol oturumu"}]
    app.save_pdf_session(str(pdf_yolu), sid, mesaj)
    assert Path(app._get_pdf_session_path(str(pdf_yolu))).name.startswith("path-")

    _pdf(pdf_yolu, b"%PDF-1.4 sonradan okunur")
    assert _icerik(app.load_pdf_session(str(pdf_yolu), sid)) == _icerik(mesaj)
    assert Path(app._get_pdf_session_path(str(pdf_yolu))).name.startswith("pdf-")
    assert _icerik(app.load_pdf_session(str(pdf_yolu), sid)) == _icerik(mesaj)


def test_okunamayan_pdf_okuma_sonrasi_eski_icerk_oturumu_bulunur(tmp_path):
    pdf_yolu = _pdf(tmp_path / "kaybolan.pdf", b"%PDF-1.4 icerik")
    sid = "20261230_106000_77778888"
    mesaj = [{"role": "user", "content": "icerik oturumu"}]
    app.save_pdf_session(str(pdf_yolu), sid, mesaj)
    pdf_yolu.unlink()

    assert _icerik(app.load_pdf_session(str(pdf_yolu), sid)) == _icerik(mesaj)


def test_sahipsiz_eski_oturum_tasinmaz(tmp_path):
    pdf = _pdf(tmp_path / "sahipsiz.pdf", b"%PDF-1.4 sahipsiz")
    sid = "20261230_107000_9999aaaa"
    eski = Path(app._legacy_pdf_session_path(str(pdf)))
    eski.parent.mkdir(parents=True, exist_ok=True)
    app.tomli_w.dump({app._session_key(sid): [
        {"role": "user", "content": "belirsiz"}]}, eski.open("wb"))

    assert app.load_pdf_session(str(pdf), sid) is None
    assert eski.exists()
    assert not Path(app._get_pdf_session_path(str(pdf))).exists()


def test_benzersiz_olmayan_basename_eslestirilmez(tmp_path):
    eski = tmp_path / "eski" / "kitap.pdf"
    yeni = _pdf(tmp_path / "yeni" / "kitap.pdf", b"%PDF-1.4 yeni")
    assert app.App._resolve_pdf_path(str(eski), {str(yeni)}) is None


def test_ayni_icerikli_ikinci_eski_oturum_birlesir(tmp_path):
    icerik = b"%PDF-1.4 ayni icerik"
    p1 = _pdf(tmp_path / "bir" / "bir.pdf", icerik)
    p2 = _pdf(tmp_path / "iki" / "iki.pdf", icerik)
    sid1, sid2 = "20261230_109000_aaaa0001", "20261230_109000_aaaa0002"
    for pdf, sid, metin in ((p1, sid1, "birinci"), (p2, sid2, "ikinci")):
        eski = Path(app._legacy_pdf_session_path(str(pdf)))
        eski.parent.mkdir(parents=True, exist_ok=True)
        app.tomli_w.dump({
            "_meta": {"pdf_path": str(pdf)},
            app._session_key(sid): [{"role": "user", "content": metin}],
        }, eski.open("wb"))

    assert _icerik(app.load_pdf_session(str(p1), sid1)) == [
        {"role": "user", "content": "birinci"}]
    assert _icerik(app.load_pdf_session(str(p2), sid2)) == [
        {"role": "user", "content": "ikinci"}]
    assert _icerik(app.load_pdf_session(str(p1), sid1)) == [
        {"role": "user", "content": "birinci"}]


def test_restore_tasinan_pdf_tek_kayit_ve_sayaclar(tmp_path):
    eski = _pdf(tmp_path / "eski" / "kitap.pdf", b"%PDF-1.4 restore")
    yeni = tmp_path / "yeni" / "yeni_ad.pdf"
    yeni.parent.mkdir(parents=True, exist_ok=True)
    sid = "20261230_108000_bbbbcccc"
    mesajlar = [
        {"role": "user", "content": "soru", "query_num": 3},
        {"role": "assistant", "content": "yanit", "response_num": 3},
    ]
    app.save_pdf_session(str(eski), sid, mesajlar)
    shutil.move(str(eski), str(yeni))
    veri = app.load_all_pdf_histories_for_session(sid)

    nesne = object.__new__(app.App)
    nesne.pdf_histories = {}
    nesne.history = []
    nesne._restore_pdf_histories(veri, {str(yeni)}, str(yeni), sid)

    assert _icerik(nesne.pdf_histories[str(yeni)]) == _icerik(mesajlar)
    assert nesne._query_counter == 3
    assert nesne._response_counter == 3
    assert _icerik(nesne.history) == _icerik(mesajlar)


def test_silinen_son_cift_oturumu_diskten_siler(tmp_path):
    pdf = _pdf(tmp_path / "bosalan.pdf", b"%PDF-1.4 bosalan")
    sid = "20261230_110000_aaaa9999"
    cift = [{"role": "user", "content": "s"},
            {"role": "assistant", "content": "c"}]
    app.save_pdf_session(str(pdf), sid, cift)
    nesne = object.__new__(app.App)
    nesne.active_pdf_path = str(pdf)
    nesne.history = list(cift)
    nesne.pdf_histories = {str(pdf): list(cift)}
    nesne.session_id = sid
    nesne._save_pdf_sessions = lambda **kwargs: None
    nesne._load_history_to_ui = lambda h: None
    nesne._set_status = lambda k, t: None

    nesne._delete_message_pair(nesne.history[0])

    assert app.load_pdf_session(str(pdf), sid) is None


def test_gecersiz_meta_yolu_tasinmaz(tmp_path):
    pdf = _pdf(tmp_path / "gecersiz.pdf", b"%PDF-1.4 gecersiz")
    sid = "20261230_111500_aaaa0000"
    eski = Path(app._legacy_pdf_session_path(str(pdf)))
    eski.parent.mkdir(parents=True, exist_ok=True)
    app.tomli_w.dump({
        "_meta": {"pdf_path": 123},
        app._session_key(sid): [{"role": "user", "content": "x"}],
    }, eski.open("wb"))

    assert app.load_pdf_session(str(pdf), sid) is None
    assert eski.exists()
    assert not Path(app._get_pdf_session_path(str(pdf))).exists()


def test_eski_surum_ayna_dosyasi_okunur_ve_geri_birlesir(tmp_path):
    pdf = _pdf(tmp_path / "ayna.pdf", b"%PDF-1.4 ayna")
    sid = "20261231_130000_abab1212"
    mesaj = [{"role": "user", "content": "yeni surum mesaji"}]
    app.save_pdf_session(str(pdf), sid, mesaj)
    eski = Path(app._legacy_pdf_session_path(str(pdf)))
    assert eski.exists()
    veri = app._pdf_oturum_verisini_oku(str(eski))
    assert veri[app._session_key(sid)][0]["content"] == "yeni surum mesaji"

    # Eski surum gibi ayni ad-bazli dosyaya yeni mesaj ekle.
    veri[app._session_key(sid)].append(
        {"role": "assistant", "content": "eski surum eki"})
    with open(eski, "wb") as f:
        app.tomli_w.dump(veri, f)

    sonuc = app.load_pdf_session(str(pdf), sid)
    assert [m["content"] for m in sonuc] == [
        "yeni surum mesaji", "eski surum eki"]
    ham = app._pdf_oturum_verisini_oku(app._get_pdf_session_path(str(pdf)))
    assert [m["content"] for m in ham[app._session_key(sid)]] == [
        "yeni surum mesaji", "eski surum eki"]


def test_baska_pdfnin_doc_idsiz_aynasini_birlestirmez(tmp_path):
    pdf = _pdf(tmp_path / "ortak_ad.pdf", b"%PDF-1.4 bu belge")
    baska = _pdf(tmp_path / "diger" / "ortak_ad.pdf", b"%PDF-1.4 diger belge")
    sid = "20261231_140000_abab3434"
    app.save_pdf_session(str(pdf), sid, [{"role": "user", "content": "bu belge"}])
    eski = Path(app._legacy_pdf_session_path(str(pdf)))
    veri = {
        "_meta": {"pdf_path": str(baska)},
        app._session_key(sid): [{"role": "user", "content": "diger belge"}],
    }
    app.tomli_w.dump(veri, eski.open("wb"))

    assert [m["content"] for m in app.load_pdf_session(str(pdf), sid)] == [
        "bu belge"]


def test_sahipsiz_eski_ayna_korunur(tmp_path):
    pdf = _pdf(tmp_path / "sahipsiz.pdf", b"%PDF-1.4 sahipsiz")
    sid = "20261231_141000_cdcd5656"
    eski = Path(app._legacy_pdf_session_path(str(pdf)))
    eski.parent.mkdir(parents=True, exist_ok=True)
    app.tomli_w.dump(
        {app._session_key(sid): [{"role": "user", "content": "eski"}]},
        eski.open("wb"))
    paket = eski.read_bytes()

    app.save_pdf_session(str(pdf), sid, [{"role": "user", "content": "yeni"}])

    assert eski.read_bytes() == paket
