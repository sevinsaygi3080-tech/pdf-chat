"""Yedekleme / geri yükleme (2026-11-09, aday 5).

Taşınabilir veri klasörünün (data/user) tek ZIP'e alınması ve geri
yüklenmesi. ZIP yapısı: her dosya 'user/' önekiyle + kökte
'pdf-chat-yedek-manifest.json' (sürüm/zaman/dosya sayısı). Geri yükleme
manifest DOĞRULAR (manifestsiz arşiv reddedilir — aday 20 #5 ile docstring
koda uyduruldu), yol güvenliği uygular
('../' veya kullanıcı klasörü dışına çıkan girdiler ATLANIR) ve mevcut
aynı adlı dosyaların üzerine YAZAR (bunun onayı çağıranın işidir).
Atomik yazım: önce .tmp, sonra os.replace.
"""
import json
import logging
import os
import shutil
import zipfile
from datetime import datetime
from pathlib import Path

log = logging.getLogger("pdfchat")  # aday-66 (dr9-S1)

_ONEK = "user/"
_MANIFEST = "pdf-chat-yedek-manifest.json"
_YEDEK_SURUMU = 1
_ISARET = ".son-yedek.json"
_AYAR_ADI = "settings.toml"


def _anahtar_satiri_mi(satir: str) -> bool:
    """aday-55 (Y2): 'x_key =' biçimli düz-metin anahtar satırı mı?

    yalnız kendi ürettiğimiz düz settings.toml formatı için; *_key_source
    gibi diğer alanlar korunur.
    """
    sol = satir.split("=", 1)[0].strip().strip('"').strip("'")
    return bool(sol) and sol.endswith("_key")


def _gvenli_hedef(data_dir: Path, arc: str):
    """'user/' önekini soyar; hedef kullanıcı klasörü içindeyse döndürür."""
    if not arc.startswith(_ONEK):
        return None
    goreceli = arc[len(_ONEK):]
    if not goreceli or goreceli.endswith("/"):
        return None
    kok = Path(data_dir).resolve()
    hedef = (kok / goreceli).resolve()
    if kok != hedef and kok not in hedef.parents:
        return None  # ../ kaçışı veya mutlak yol denemesi
    return hedef


def yedek_olustur(data_dir, hedef_zip) -> tuple:
    """data_dir içeriğini hedef_zip'e alır → (ok, yol|ileti, dosya_sayısı)."""
    data_dir = Path(data_dir)
    if not data_dir.is_dir():
        return (False, f"Veri klasörü yok: {data_dir}", 0)
    hedef_zip = Path(hedef_zip)
    try:
        hedef_zip.parent.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        return (False, f"Hedef klasör oluşturulamadı: {e}", 0)
    # aday-53 (G8): symlink'ler ARŞİVE ALINMAZ — hedefi data dışındaysa
    # içeriği yedeğe sızar; data-içi bağ ise geri-yüklemede bozuk kalır.
    dosyalar = sorted(p for p in data_dir.rglob("*")
                      if p.is_file() and not p.is_symlink() and p.name != _ISARET)
    manifest = {
        "uygulama": "pdf-chat",
        "surum": _YEDEK_SURUMU,
        "zaman": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "dosya_sayisi": 0,  # aday-66: döngü-sonunda yazılan-sayısıyla güncellenir
    }
    tmp = hedef_zip.with_name(hedef_zip.name + ".tmp")
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            yazilan = 0
            for p in dosyalar:
                _arc = _ONEK + p.relative_to(data_dir).as_posix()
                if p.name == _AYAR_ADI:
                    # aday-55 (Y2): yedekte düz-metin API anahtarı taşınmaz —
                    # *_key satırları çıkarılır; kalan ayarlar arşive girer.
                    # aday-66 (dr9-S1): okunamayan ayar dosyası HAM haliyle
                    # arşive ALINMAZ (plaintext-anahtar-sızıntı-potansiyeli);
                    # yedek eksik ama sızdırmaz.
                    try:
                        _temiz = "".join(
                            _s for _s in p.read_text(encoding="utf-8").splitlines(keepends=True)
                            if not _anahtar_satiri_mi(_s))
                        z.writestr(_arc, _temiz)
                        yazilan += 1
                        continue
                    except (OSError, ValueError) as exc:
                        log.warning("Ayar dosyası okunamadı, yedeğe ALINMADI "
                                    "(anahtar-gizliliği): %s", exc)
                        continue
                z.write(p, _arc)
                yazilan += 1
            manifest["dosya_sayisi"] = yazilan
            z.writestr(_MANIFEST, json.dumps(
                manifest, ensure_ascii=False, indent=2))
        os.replace(tmp, hedef_zip)
    except OSError as e:
        try:
            tmp.unlink()
        except OSError:
            pass
        return (False, f"Yedek yazılamadı: {e}", 0)
    return (True, str(hedef_zip), yazilan)  # aday-66: gerçek-yazılan


def yedek_bilgi(zip_yolu) -> dict:
    """ZIP'ten manifest + dosya sayısı → {'manifest': dict|None, 'dosya': n}."""
    zip_yolu = Path(zip_yolu)
    sonuc = {"manifest": None, "dosya": 0}
    try:
        with zipfile.ZipFile(zip_yolu) as z:
            adlar = z.namelist()
            sonuc["dosya"] = sum(1 for a in adlar if a != _MANIFEST)
            if _MANIFEST in adlar:
                try:
                    sonuc["manifest"] = json.loads(z.read(_MANIFEST))
                except (ValueError, OSError) as exc:
                    # aday-66 (dr9-S1): bozuk-manifest "eksik" ile karışmasın.
                    sonuc["manifest"] = None
                    sonuc["hata"] = "manifest okunamadı/bozuk"
                    log.warning("yedek_bilgi: manifest bozuk (%s): %s",
                                zip_yolu.name, exc)
    except OSError as exc:
        sonuc["hata"] = f"arşiv okunamadı: {exc}"
        log.warning("yedek_bilgi: arşiv okunamadı: %s", exc)
    except zipfile.BadZipFile:
        # aday-66 (dr9-S1): bozuk-arşiv teşhisi görünür olsun.
        sonuc["hata"] = "arşiv bozuk/geçersiz (ZIP açılamadı)"
        log.warning("yedek_bilgi: arşiv bozuk: %s", zip_yolu.name)
    return sonuc


def _oturum_toml_mu(arc: str) -> bool:
    return (arc.startswith(_ONEK + "pdf_sessions/")
            and arc.endswith(".toml"))


def _oturum_dosyasini_birlestir(mevcut: Path, gelen_bayt: bytes) -> bool:
    """Yerel oturum TOML'u ile yedekteki TOML'u güvenli biçimde birleştirir.

    Mesajlar kimlik/revizyon kurallarıyla birleştirilir; silme mezar taşları
    iki taraftan da korunur. Yerel bozuk/okunamazsa mevcut dosya korunur ve
    birleştirme başarısız sayılır.
    """
    try:
        import pdf_chat_app_v44 as app
    except Exception as exc:  # pragma: no cover - ağır GUI bağımlılığı yoksa
        log.warning("Oturum birleştirme için uygulama yüklenemedi: %s", exc)
        return False
    try:
        disk_veri = app._pdf_oturum_verisini_oku(str(mevcut))
        gelen_veri = app.tomllib.loads(gelen_bayt.decode("utf-8"))
    except (OSError, ValueError, TypeError, UnicodeDecodeError) as exc:
        log.warning("Oturum birleştirme verisi okunamadı (%s): %s",
                    mevcut.name, exc)
        return False
    if not isinstance(disk_veri, dict) or not isinstance(gelen_veri, dict):
        return False

    birlesik = dict(disk_veri)
    anahtarlar = {
        k for k in (*disk_veri.keys(), *gelen_veri.keys())
        if isinstance(k, str) and k.startswith("session_")
    }
    for anahtar in sorted(anahtarlar):
        yerel_mesajlar = app._oturum_mesajlarini_oku(disk_veri, anahtar)
        gelen_mesajlar = app._oturum_mesajlarini_oku(gelen_veri, anahtar)
        yerel_mezarlar = app._oturum_mezarlarini_oku(disk_veri, anahtar)
        gelen_mezarlar = app._oturum_mezarlarini_oku(gelen_veri, anahtar)
        mezarlar = {
            kimlik: max(yerel_mezarlar.get(kimlik, 0),
                        gelen_mezarlar.get(kimlik, 0))
            for kimlik in set(yerel_mezarlar) | set(gelen_mezarlar)
        }
        mesajlar, mezarlar = app._oturum_mesajlarini_birlestir(
            yerel_mesajlar, gelen_mesajlar, mezarlar)
        if mesajlar:
            birlesik[anahtar] = mesajlar
        else:
            birlesik.pop(anahtar, None)
        app._oturum_mezarlarini_yaz(birlesik, anahtar, mezarlar)

    yerel_meta = disk_veri.get("_meta") if isinstance(disk_veri.get("_meta"), dict) else {}
    gelen_meta = gelen_veri.get("_meta") if isinstance(gelen_veri.get("_meta"), dict) else {}
    meta = dict(yerel_meta or gelen_meta)
    for alan in ("pdf_path", "doc_id"):
        if not meta.get(alan) and gelen_meta.get(alan):
            meta[alan] = gelen_meta[alan]
    revizyonlar = {}
    for kaynak in (yerel_meta, gelen_meta):
        ham = kaynak.get("session_revisions") if isinstance(kaynak, dict) else None
        if isinstance(ham, dict):
            for anahtar, deger in ham.items():
                if (isinstance(anahtar, str) and isinstance(deger, int)
                        and not isinstance(deger, bool)):
                    revizyonlar[anahtar] = max(revizyonlar.get(anahtar, 0), deger)
    for anahtar in anahtarlar:
        mesajlar = birlesik.get(anahtar)
        if isinstance(mesajlar, list) and mesajlar:
            en_yuksek = max(int(m.get("rev", 1)) for m in mesajlar
                            if isinstance(m, dict))
            revizyonlar[anahtar] = max(revizyonlar.get(anahtar, 0), en_yuksek)
    meta["session_revisions"] = revizyonlar
    meta["schema_version"] = max(
        int(meta.get("schema_version", 0) or 0),
        int(getattr(app, "_OTURUM_SEMA_SURUMU", 2)))
    meta["app_version"] = getattr(app, "APP_VERSION", meta.get("app_version", ""))
    meta["updated_at"] = datetime.now().isoformat()
    birlesik["_meta"] = meta
    try:
        app._pdf_oturum_dosyasini_yaz(str(mevcut), birlesik)
    except (OSError, ValueError, TypeError) as exc:
        log.warning("Oturum birleştirilmiş dosya yazılamadı (%s): %s",
                    mevcut.name, exc)
        return False
    return True


# Aday 20 (#5): bozuk/kötü niyetli arşive karşı akıtma + üst sınırlar.
_GERI_YUKLEME_UYE_UST_BAYT = 512 * 1024 * 1024
_GERI_YUKLEME_TOPLAM_UST_BAYT = 2 * 1024 * 1024 * 1024


def yedekten_geri_yukle(zip_yolu, data_dir) -> tuple:
    """ZIP'i data_dir'e açar → (ok, ileti, geri_yüklenen_dosya_sayısı).

    Manifestsiz arşiv reddedilir (yanlış dosya koruması); 'user/' öneksiz
    veya kullanıcı klasörü dışına çıkan girdiler sessizce atlanır.
    """
    data_dir = Path(data_dir)
    try:
        zf = zipfile.ZipFile(zip_yolu)
    except (OSError, zipfile.BadZipFile) as e:
        return (False, f"Yedek açılamadı: {e}", 0)
    with zf:
        adlar = zf.namelist()
        if _MANIFEST not in adlar:
            return (False, "Geçersiz yedek: manifest yok.", 0)
        # aday-53 (G9): manifest İÇERİĞİ doğrulanır (uygulama/sürüm/dosya sayısı).
        try:
            manifest = json.loads(zf.read(_MANIFEST))
        except (OSError, ValueError) as e:
            return (False, f"Geçersiz yedek: manifest okunamadı ({e}).", 0)
        if not isinstance(manifest, dict) or manifest.get("uygulama") != "pdf-chat":
            return (False, "Geçersiz yedek: uygulama kimliği uyuşmuyor.", 0)
        if manifest.get("surum") != _YEDEK_SURUMU:
            return (False,
                    f"Geçersiz yedek: sürüm uyumsuz ({manifest.get('surum')!r}).", 0)
        _uye_sayisi = sum(1 for b in zf.infolist()
                          if (not b.is_dir() and b.filename != _MANIFEST
                              and _gvenli_hedef(data_dir, b.filename) is not None))
        _kayit = manifest.get("dosya_sayisi")
        if isinstance(_kayit, bool) or not isinstance(_kayit, int) \
                or _kayit != _uye_sayisi:
            return (False, f"Geçersiz yedek: manifest dosya sayısı uyuşmuyor "
                           f"(manifest={_kayit!r}, arşiv={_uye_sayisi}).", 0)
        sayi = 0
        toplam = 0
        try:
            data_dir.mkdir(parents=True, exist_ok=True)
            for bilgi in zf.infolist():
                if bilgi.is_dir() or bilgi.filename == _MANIFEST:
                    continue
                hedef = _gvenli_hedef(data_dir, bilgi.filename)
                if hedef is None:
                    continue
                # aday-55 (Y1): bu yollar geri YÜKLENMEZ — kullanıcının güncel
                # ayarları/anahtarları ve önbellekleri yedektekiyle ezilmez.
                if (bilgi.filename == _ONEK + _AYAR_ADI
                        or "/index_cache/" in bilgi.filename
                        or bilgi.filename.endswith(".pkl")):
                    continue
                if bilgi.file_size > _GERI_YUKLEME_UYE_UST_BAYT:
                    return (False, "Güvenli olmayan yedek: üye çok büyük "
                            f"({bilgi.filename[:60]})", sayi)
                toplam += bilgi.file_size
                if toplam > _GERI_YUKLEME_TOPLAM_UST_BAYT:
                    return (False, "Güvenli olmayan yedek: toplam boyut üst "
                            "sınırı aşıldı", sayi)
                if _oturum_toml_mu(bilgi.filename) and hedef.exists():
                    try:
                        if not _oturum_dosyasini_birlestir(hedef, zf.read(bilgi)):
                            return (False, "Oturum dosyası birleştirilemedi: "
                                    f"{bilgi.filename[:60]}", sayi)
                    except (OSError, zipfile.BadZipFile) as exc:
                        return (False, f"Oturum dosyası okunamadı: {exc}", sayi)
                    sayi += 1
                    continue
                hedef.parent.mkdir(parents=True, exist_ok=True)
                # aday-54 (Y4): dosya-başı atomik yerleştirme — yarım dosya
                # kalmaz (CRC doğrulaması zf.open okuması sırasında yapılır).
                _gecici = hedef.with_name(hedef.name + ".geri.tmp")
                try:
                    with zf.open(bilgi) as kaynak, open(_gecici, "wb") as cikti:
                        shutil.copyfileobj(kaynak, cikti, length=1024 * 1024)
                    os.replace(_gecici, hedef)
                except BaseException:
                    try:
                        _gecici.unlink()
                    except OSError:
                        pass
                    raise
                sayi += 1
        except (OSError, zipfile.BadZipFile) as e:
            return (False, f"Geri yükleme yarıda kesildi: {e} "
                           f"({sayi} dosya yazıldı)", sayi)
    return (True, str(data_dir), sayi)


def son_yedek_yaz(data_dir, yol, zaman: str, sayi: int) -> None:
    """'Son yedek' bilgisini veri klasörüne işler (yedeklemeye girmez)."""
    try:
        (Path(data_dir) / _ISARET).write_text(json.dumps({
            "yol": str(yol), "zaman": zaman, "dosya": int(sayi),
        }, ensure_ascii=False), encoding="utf-8")
    except OSError as exc:
        # aday-66 (dr9-S1): işaret-yazılamazsa UI bayat "son yedek" gösterir.
        log.warning("Son yedek işareti yazılamadı: %s", exc)


def son_yedek_oku(data_dir) -> dict | None:
    try:
        return json.loads((Path(data_dir) / _ISARET).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
