"""Oturum TOML doğrulama ve güvenli onarım testleri."""
from __future__ import annotations

import tomllib

import pdfchat_oturum_onarim as onarim
from pdfchat_oturum_veri import oturum_dosyasini_yaz


def _oturum_yaz(yol):
    return oturum_dosyasini_yaz(yol, {
        '_meta': {
            'pdf_path': '/ornek/kitap.pdf',
            'doc_id': 'pdf-ornek',
            'schema_version': 1,
            'session_revisions': {},
        },
        'session_s1': [
            {'role': 'user', 'content': 'kimliksiz'},
            {'id': 'msg-a', 'rev': 0, 'role': 'user', 'content': 'revsiz'},
            {'id': 'msg-a', 'rev': 1, 'role': 'assistant', 'content': 'tekrar'},
            {'id': 'msg-b', 'rev': 1, 'role': 'user', 'content': 'silinmis'},
        ],
        '_tombstones': {
            'session_s1': {'msg-b': 0, 'msg-yetim': 4},
            'session_bos': {'msg-eski': 3},
        },
    })


def test_oturum_dogrulama_raporlar_onarim_guvenli_duzeltir(tmp_path):
    yol = tmp_path / 'doc.toml'
    assert _oturum_yaz(yol)
    ham = yol.read_bytes()

    okundu, degisti, sorunlar, uyarilar = onarim.dosyayi_islem(yol, onar=False)
    assert okundu and not degisti and sorunlar
    assert yol.read_bytes() == ham

    okundu, degisti, sorunlar, uyarilar = onarim.dosyayi_islem(yol, onar=True)
    assert okundu and degisti and sorunlar
    assert any('session_bos' in u for u in uyarilar)
    yedek = tmp_path / 'doc.toml.onarim-yedek'
    assert yedek.read_bytes() == ham

    with open(yol, 'rb') as f:
        veri = tomllib.load(f)
    assert veri['_meta']['schema_version'] == 2
    mesajlar = veri['session_s1']
    assert len(mesajlar) == 3
    assert len({m['id'] for m in mesajlar}) == 3
    assert all(isinstance(m['id'], str) and m['id'] for m in mesajlar)
    assert all(type(m['rev']) is int and m['rev'] >= 1 for m in mesajlar)
    assert 'msg-b' not in {m['id'] for m in mesajlar}
    assert veri['_tombstones']['session_s1']['msg-b'] >= 1
    assert veri['_tombstones']['session_bos']['msg-eski'] == 3
    assert veri['_meta']['session_revisions']['session_s1'] == 4
    assert veri['_meta']['session_revisions']['session_bos'] == 3


def test_oturum_onarim_ileri_sema_ve_bozuk_dosyayi_bicimlemez(tmp_path):
    ileri = tmp_path / 'ileri.toml'
    ileri.write_text(
        '[_meta]\nschema_version = 3\napp_version = "gelecek"\n',
        encoding='utf-8')
    once = ileri.read_bytes()
    okundu, degisti, sorunlar, _uyarilar = onarim.dosyayi_islem(ileri, onar=True)
    assert okundu and not degisti
    assert any('ileri şema' in s for s in sorunlar)
    assert ileri.read_bytes() == once

    bozuk = tmp_path / 'bozuk.toml'
    bozuk.write_text('bozuk toml {', encoding='utf-8')
    once_b = bozuk.read_bytes()
    okundu, degisti, sorunlar, _uyarilar = onarim.dosyayi_islem(bozuk, onar=True)
    assert not okundu and not degisti and sorunlar
    assert bozuk.read_bytes() == once_b


def test_oturum_komutu_dry_run_ve_onarim_exit_kodlari(tmp_path):
    yol = tmp_path / 'doc.toml'
    assert _oturum_yaz(yol)
    once = yol.read_bytes()
    assert onarim.main(['--oturum-dogrula', '--oturum-dizini', str(tmp_path)]) == 1
    assert yol.read_bytes() == once
    assert onarim.main(['--oturum-onar', '--oturum-dizini', str(tmp_path)]) == 0
    assert onarim.main(['--oturum-dogrula', '--oturum-dizini', str(tmp_path)]) == 0


def test_oturum_onarim_revizyon_sayacini_ve_izinleri_korur(tmp_path):
    yol = tmp_path / 'doc.toml'
    assert oturum_dosyasini_yaz(yol, {
        '_meta': {
            'schema_version': 1,
            'session_revisions': {'session_s1': 7},
        },
        'session_s1': [
            {'id': 'msg-a', 'rev': 1, 'role': 'user', 'content': 'eski'},
        ],
    })
    yol.chmod(0o600)
    okundu, degisti, sorunlar, _uyarilar = onarim.dosyayi_islem(yol, onar=True)
    assert okundu and degisti and sorunlar
    veri = tomllib.loads(yol.read_text(encoding='utf-8'))
    assert veri['_meta']['session_revisions']['session_s1'] == 7
    assert (yol.stat().st_mode & 0o777) == 0o600


def test_oturum_onarim_bozuk_ve_yinelenen_silinmis_kayitlari_korur(tmp_path):
    bozuk = tmp_path / 'bozuk-mezar.toml'
    bozuk.write_text(
        '_tombstones = "bozuk"\n\n[session_s1]\n',
        encoding='utf-8')
    once = bozuk.read_bytes()
    okundu, degisti, sorunlar, _uyarilar = onarim.dosyayi_islem(
        bozuk, onar=True)
    assert okundu and not degisti and sorunlar
    assert bozuk.read_bytes() == once

    yinelenen = tmp_path / 'yinelenen.toml'
    assert oturum_dosyasini_yaz(yinelenen, {
        '_meta': {'schema_version': 2},
        'session_s1': [
            {'id': 'msg-a', 'rev': 1, 'role': 'user', 'content': 'silinmis'},
            {'id': 'msg-a', 'rev': 1, 'role': 'assistant', 'content': 'kopya'},
            {'id': 'msg-b', 'rev': 1, 'role': 'user', 'content': 'kalacak'},
        ],
        '_tombstones': {'session_s1': {'msg-a': 2}},
    })
    okundu, degisti, sorunlar, _uyarilar = onarim.dosyayi_islem(
        yinelenen, onar=True)
    assert okundu and degisti and sorunlar
    veri = tomllib.loads(yinelenen.read_text(encoding='utf-8'))
    assert [m['id'] for m in veri['session_s1']] == ['msg-b']


def test_oturum_onarim_mezar_ozetiyle_silinmis_mesaji_temizler(tmp_path):
    import tomllib
    from pdfchat_oturum_veri import tombstone_digest

    yol = tmp_path / 'ozetli.toml'
    veri = {
        '_meta': {'schema_version': 2,
                  'session_revisions': {'session_s1': 1}},
        'session_s1': [
            {'id': 'msg-gizli', 'rev': 1, 'role': 'user', 'content': 'silinmis'},
            {'id': 'msg-kalan', 'rev': 1, 'role': 'assistant', 'content': 'kalan'},
        ],
        '_tombstone_digests': {
            'session_s1': [tombstone_digest('msg-gizli')],
        },
    }
    veri['session_s1'][0]['rev'] = 7
    import tomli_w
    with open(yol, 'wb') as f:
        tomli_w.dump(veri, f)
    onceki_bayt = yol.read_bytes()

    okundu, degisti, sorunlar, _uyarilar = onarim.dosyayi_islem(
        yol, onar=True)
    assert okundu and degisti
    assert any('mezar taşı özetiyle silinmiş' in s for s in sorunlar)
    with open(yol, 'rb') as f:
        temiz = tomllib.load(f)
    assert [m['id'] for m in temiz['session_s1']] == ['msg-kalan']
    assert 'msg-gizli' not in {
        m['id'] for m in temiz.get('session_s1', [])}
    assert temiz['_meta']['session_revisions']['session_s1'] >= 7
    yedek = yol.with_name(yol.name + '.onarim-yedek')
    assert yedek.exists() and yedek.read_bytes() == onceki_bayt


def test_oturum_onarim_gecersiz_mezar_ozetini_guvensiz_bulur(tmp_path):
    import tomli_w

    yol = tmp_path / 'bozuk_ozet.toml'
    with open(yol, 'wb') as f:
        tomli_w.dump({
            '_meta': {'schema_version': 2},
            'session_s1': [],
            '_tombstone_digests': {'session_s1': 'liste-degil'},
        }, f)
    onceki = yol.read_bytes()
    okundu, degisti, sorunlar, _uyarilar = onarim.dosyayi_islem(
        yol, onar=True)
    assert okundu and not degisti
    assert any('özetleri liste değil' in s for s in sorunlar)
    assert yol.read_bytes() == onceki


def test_oturum_onarim_eski_kimligi_mezar_ozetiyle_eslesen_mesaji_atlar(
        tmp_path):
    import tomli_w
    from pdfchat_oturum_veri import eski_mesaj_kimligi, tombstone_digest

    ham = {'role': 'user', 'content': 'silinmis eski kayit'}
    eski = eski_mesaj_kimligi(ham, 0)
    yol = tmp_path / 'eksik_kimlik.toml'
    with open(yol, 'wb') as f:
        tomli_w.dump({
            '_meta': {'schema_version': 2},
            'session_s1': [ham],
            '_tombstone_digests': {
                'session_s1': [tombstone_digest(eski)]},
        }, f)
    okundu, degisti, sorunlar, _uyarilar = onarim.dosyayi_islem(
        yol, onar=True)
    assert okundu and degisti
    assert any('mezar taşı özetiyle silinmiş' in s for s in sorunlar)
