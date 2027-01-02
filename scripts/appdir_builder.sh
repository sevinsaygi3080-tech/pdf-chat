#!/usr/bin/env bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
[ "$(uname -m)" = x86_64 ] || { echo 'Yalnızca x86_64 AppImage destekleniyor.' >&2; exit 1; }
APP_VERSION=${APP_VERSION:-$(sed -n 's/^APP_VERSION = "\(.*\)"/\1/p' /app/src/pdfchat_version.py | head -n 1)}
[[ "$APP_VERSION" =~ ^[a-zA-Z0-9._-]+$ ]] || { echo 'Geçersiz APP_VERSION' >&2; exit 1; }
APPIMAGETOOL_URL=${APPIMAGETOOL_URL:-https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage}
APPIMAGETOOL_SHA256=${APPIMAGETOOL_SHA256:-ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0}
RUNTIME_URL=${RUNTIME_URL:-https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64}
RUNTIME_SHA256=${RUNTIME_SHA256:-2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d}
# İkinci kaynak (Drive aynası): GitHub kesintilerinde (ör. 2026-11-09 504 serisi)
# devreye girer. İçerik SHA-256 ile pinli olduğundan hangi kaynaktan inerse
# insin birebir doğrulanır; kaynak değişimi içerik değişimi anlamına gelemez.
APPIMAGETOOL_MIRROR_URL=${APPIMAGETOOL_MIRROR_URL:-https://drive.google.com/uc?export=download&id=1j7i84_2ZaLLsti9gDBpITRyIhCkRBeBi}
RUNTIME_MIRROR_URL=${RUNTIME_MIRROR_URL:-https://drive.google.com/uc?export=download&id=1XjY60dGwSSIVa-e2vsa8t9ID0KO4TtGT}
[[ "$APPIMAGETOOL_SHA256" =~ ^[a-fA-F0-9]{64}$ && "$RUNTIME_SHA256" =~ ^[a-fA-F0-9]{64}$ ]] || { echo 'Geçersiz SHA-256' >&2; exit 1; }
# Geniş AppDir ve AppImage açma alanı /tmp tmpfs yerine çıktı diskinde.
mkdir -p /output
work=$(mktemp -d /output/.pdf-chat-build.XXXXXX)
export TMPDIR="$work/tmp"
mkdir -p "$TMPDIR"
export PDFCHAT_AUTO_DOWNLOAD=0
trap 'rm -rf "$work"' EXIT
app="$work/AppDir"
mkdir -p "$app/usr/bin" "$app/usr/lib/python3.12" "$app/usr/share" "$app/usr/src" /output
cp -a /usr/local/bin/python3.12 "$app/usr/bin/python3.12"
ln -s python3.12 "$app/usr/bin/python3"
cp -a /usr/local/lib/python3.12/. "$app/usr/lib/python3.12/"
# Derleme/test ortamına ait paketler ve bayt-kod önbellekleri AppImage'a girmez.
find "$app/usr/lib/python3.12" -type d -name __pycache__ -prune -exec rm -rf {} +
find "$app/usr/lib/python3.12" -type f -name '*.pyc' -delete
# numpy/scipy çalışma zamanında kendi test yardımcılarını import edebilir; test
# dizinlerini topluca silmek yerine yalnızca test ortamı paketlerini kaldır.
rm -rf "$app/usr/lib/python3.12/site-packages/pip" \
       "$app/usr/lib/python3.12/site-packages/setuptools" \
       "$app/usr/lib/python3.12/site-packages/_distutils_hack" \
       "$app/usr/lib/python3.12/site-packages/pkg_resources" \
       "$app/usr/lib/python3.12/site-packages/pytest" \
       "$app/usr/lib/python3.12/site-packages/_pytest" \
       "$app/usr/lib/python3.12/site-packages/pluggy" \
       "$app/usr/lib/python3.12/site-packages/iniconfig" \
       "$app/usr/lib/python3.12/site-packages"/pytest-*.dist-info \
       "$app/usr/lib/python3.12/site-packages/distutils-precedence.pth"
cp -L /usr/local/lib/libpython3.12.so.1.0 "$app/usr/lib/"
cp -a /app/src/. "$app/usr/src/"
# MIT lisansı ve üçüncü taraf bildirimleri AppImage ile birlikte dağıtılır.
mkdir -p "$app/usr/share/doc/pdf-chat"
install -m 0644 /app/notices/LICENSE /app/notices/THIRD_PARTY_NOTICES.md "$app/usr/share/doc/pdf-chat/"
# Doğrulama amaçlı izole Zeyrek 1.1 modülü ürün çalışma zamanında kullanılmaz.
rm -rf "$app/usr/src/__pycache__" "$app/usr/src/resources_zeyrek_v1"
rm -f "$app/usr/src/zeyrek_v1_combined.py"
# FastEmbed ONNX modeli AppImage'a gömülmez; ilk kullanımda mevcut model
# indirme akışıyla data/system altına alınır (slim paket).
mkdir -p "$app/usr/share/tiktoken"
cp -a /usr/local/share/pdfchat/tiktoken/. "$app/usr/share/tiktoken/"
# İmajda gömülü NLTK verisi AppImage'a da taşınır (çalışma anı indirmesi yok).
mkdir -p "$app/usr/share/pdfchat/nltk-data"
cp -a /usr/local/share/pdfchat/nltk-data/. "$app/usr/share/pdfchat/nltk-data/"
# AppImage ilk açılışında eski veri düzenini data/ altına taşıyan betik.
mkdir -p "$app/usr/share/pdfchat"
install -m 0755 /app/scripts/migrate-data-dirs.sh "$app/usr/share/pdfchat/migrate-data-dirs"
cp -a /usr/share/tcltk "$app/usr/share/"
cp -a /usr/share/fonts "$app/usr/share/"
# İsteğe bağlı OCR kuruluysa araçlar ve dil verileri de taşınır.
if command -v tesseract >/dev/null && command -v pdftoppm >/dev/null && command -v pdfinfo >/dev/null; then
  for tool in tesseract pdftoppm pdfinfo; do cp -L "$(command -v "$tool")" "$app/usr/bin/$tool"; done
  tessdata=$(find /usr/share/tesseract-ocr -type d -name tessdata -print -quit)
  [[ -n "$tessdata" && -f "$tessdata/tur.traineddata" && -f "$tessdata/eng.traineddata" ]] || { echo 'OCR dil verisi eksik' >&2; exit 1; }
  cp -a "$tessdata" "$app/usr/share/tessdata"
  [[ ! -d /usr/share/poppler ]] || cp -a /usr/share/poppler "$app/usr/share/"
fi
# Sadece uygulamanın bağımlılıklarını topla. glibc ve dinamik yükleyiciyi hosta bırak.
find "$app/usr/lib/python3.12" -type f \( -name '*.so' -o -name '*.so.*' \) -print0 > "$work/so-files"
printf '%s\0' /usr/local/bin/python3.12 >> "$work/so-files"
for tool in tesseract pdftoppm pdfinfo; do
  if [[ -x "$app/usr/bin/$tool" ]]; then printf '%s\0' "$(command -v "$tool")" >> "$work/so-files"; fi
done
while IFS= read -r -d '' target; do
  while IFS= read -r lib; do
    case "$(basename "$lib")" in
      libc.so.*|libm.so.*|libpthread.so.*|libdl.so.*|librt.so.*|libresolv.so.*|libutil.so.*|ld-linux*) continue ;;
    esac
    [ -f "$lib" ] && cp -nL "$lib" "$app/usr/lib/" || true
  done < <(ldd "$target" 2>/dev/null | awk '$2 == "=>" && $3 ~ /^\// {print $3}')
done < "$work/so-files"
# Tk ve X11'in dlopen ile yüklediği kütüphaneler
for pattern in libX11.so.6 libXext.so.6 libXrender.so.1 libXft.so.2 libfontconfig.so.1 libfreetype.so.6 libGL.so.1 libglib-2.0.so.0 libgomp.so.1; do
  lib="/usr/lib/x86_64-linux-gnu/$pattern"
  [ ! -f "$lib" ] || cp -nL "$lib" "$app/usr/lib/"
done
if find "$app/usr" -type d -name __pycache__ -print -quit | grep -q .; then
  echo 'HATA: AppDir içinde __pycache__ kaldı' >&2
  exit 1
fi
cat > "$app/AppRun" <<'RUN'
#!/usr/bin/env bash
set -e
HERE="$(dirname "$(readlink -f "$0")")"
export LD_LIBRARY_PATH="$HERE/usr/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export PYTHONHOME="$HERE/usr"
export PYTHONPATH="$HERE/usr/src:$HERE/usr/lib/python3.12/site-packages"
if [[ -x "$HERE/usr/bin/tesseract" ]]; then
  export PATH="$HERE/usr/bin:$PATH"
  export TESSDATA_PREFIX="$HERE/usr/share/tessdata"
fi
export TIKTOKEN_CACHE_DIR="$HERE/usr/share/tiktoken"
export PDFCHAT_BUNDLED_NLTK_DATA="$HERE/usr/share/pdfchat/nltk-data"
export TCL_LIBRARY="$HERE/usr/share/tcltk/tcl8.6" TK_LIBRARY="$HERE/usr/share/tcltk/tk8.6"
# Eski veri düzeninden (~/.local/share/pdf-chat/{user,system}) data/ altına
# tek yönlü geçiş; eski dizinler yoksa işlem yapmaz, hatada uygulama açılır.
"$HERE/usr/share/pdfchat/migrate-data-dirs" || true
export PDFCHAT_DATA_DIR="${PDFCHAT_DATA_DIR:-${XDG_DATA_HOME:-$HOME/.local/share}/pdf-chat/data/user}"
export PDFCHAT_SYSTEM_DIR="${PDFCHAT_SYSTEM_DIR:-${XDG_DATA_HOME:-$HOME/.local/share}/pdf-chat/data/system}"
mkdir -p "$PDFCHAT_DATA_DIR" "$PDFCHAT_SYSTEM_DIR"
CALLER_PWD="$(pwd -P)"
cd "$HERE/usr/src"
if [ "${1:-}" = --offline-data-yukle ] || [ "${1:-}" = --offline-data-import ]; then
  if [ -z "${2:-}" ]; then
    echo "Kullanım: $0 --offline-data-yukle <veri-paketi.tar.xz|.zip>" >&2
    exit 2
  fi
  ARSIV="$2"
  case "$ARSIV" in
    /*) ;;
    *) ARSIV="$CALLER_PWD/$ARSIV" ;;
  esac
  exec "$HERE/usr/bin/python3" "$HERE/usr/src/pdfchat_offline_pack.py" --yukle "$ARSIV"
fi
if [ "${1:-}" = --offline-data-durum ] || [ "${1:-}" = --offline-data-status ]; then
  exec "$HERE/usr/bin/python3" "$HERE/usr/src/pdfchat_offline_pack.py" --durum
fi
if [ "${1:-}" = --models ]; then
  exec "$HERE/usr/bin/python3" "$HERE/usr/src/pdfchat_models.py"
fi
if [ "${1:-}" = --models-offline ]; then
  exec "$HERE/usr/bin/python3" "$HERE/usr/src/pdfchat_models.py" --offline
fi
if [ "${1:-}" = --self-test ]; then
  # fitz uyum katmanı self-test'te de İLK çağrılır; aksi halde ham `import fitz`
  # deprecation uyarısı basar ve v44 compat'ı "atlandı" loglar (2026-11-09).
  # aday-176: tokenize pini katlamalı kök uzayında (iç→ic, müdür→mudur).
  exec "$HERE/usr/bin/python3" -c 'import pdfchat_fitz_compat; pdfchat_fitz_compat.uygula(); import tkinter, fitz, pypdf, customtkinter, nltk, spacy, fastembed, xx_sent_ud_sm, bm25s, tiktoken, ctranslate2, sentencepiece, tkinterweb, cohere, mistune, zeyrek, vnlp_patch, pdfchat_layout_repair, pdfchat_table_evidence, pdfchat_document_compare, pdfchat_extraction_audit, pdfchat_page_numbering, pdfchat_citation_inventory, pdfchat_note_context, pdfchat_navigation_audit, pdfchat_crossrefs, pdfchat_text_quality, pdfchat_ocr_compare, pdfchat_ocr_search, pdfchat_ocr_index, pdfchat_ocr_index_compare, pdfchat_ocr_index_audit, pdfchat_ocr_index_map, pdfchat_ocr_index_reset_range, pdfchat_ocr_rank, pdfchat_ocr_page_windows, pdf_chat_app_v44 as a; assert a.COHERE_AVAILABLE and hasattr(cohere,"ClientV2") and callable(getattr(cohere.ClientV2,"chat_stream",None)); assert tiktoken.get_encoding("cl100k_base").encode("test"); assert vnlp_patch.detect_script_type("مرحبا") == "arabic"; import pdfchat_models; pdfchat_models.ensure_spacy(); assert pdfchat_models.ensure_nltk(True).startswith(("kopyalandı", "yüklü")) and pdfchat_models.ensure_stopwords(True).startswith(("kopyalandı", "yüklü")); assert not a.check_required_packages(), a.check_required_packages(); assert not a._run_startup_regression_guards(); assert a._lemmatizer.get_stem("kitabı") == "kitap" and a._lemmatizer.is_active; i=a.BM25PageIndex(type("Echo", (), {"get_stem":lambda self,w:w})()); i.build("kitap ansiklopedi " * 8 + "\f" + "deniz mercan " * 8); assert i.get_stats()["engine"] == "bm25s" and i.get_top_pages("kitap", 10) == [0]; j=a.BM25PageIndex(a._lemmatizer); j.build("kitap ansiklopedi " * 8 + "\f" + "denizde mercan " * 8 + "\f" + "suyun ırmak " * 8); assert j._tokenize("deniz denizde su şunu iç için il ile mı mu mü müdür müdürler") == ["denib","denib","su","ic","il","mudur","mudur"]  # aday-196: z→b (deniz→denib); assert not j.get_top_pages("için ile mu mü",10); assert j.get_top_pages("deniz",10) == [1]; d=a._serialize_index(j,"bm25"); assert d["_ver"]==5 and a._deserialize_index(d,"bm25",a._lemmatizer).is_ready; import merged_auxiliary_modules as _m; _bak=_m.BM25S_AVAILABLE; _m.BM25S_AVAILABLE=False; r=a.BM25PageIndex(type("Echo",(),{"get_stem":lambda self,w:w})()); r.build("deniz kıyısı uzundur. "*8+"\f"+"deniz dalgası seslidir. "*8); assert r.get_stats()["engine"]=="rank_bm25_fallback"; _rows=r.get_top_chunks("deniz",5); assert {x[0] for x in _rows}=={0,1} and all(x[2]>0 for x in _rows); assert r.get_top_chunks("deniz indekslenmemişbirtterim",5); assert not r.get_top_chunks("yalnızbilinmeyenterim",5); _m.BM25S_AVAILABLE=_bak; print("AppImage import, Zeyrek, BM25 önbellek kimliği, yedek motor idf ve başlangıç kontrolleri OK")'
fi
if [ "${1:-}" = --ocr-self-test ]; then
  exec "$HERE/usr/bin/python3" -c 'import subprocess, pytesseract, pdf2image; langs=pytesseract.get_languages(); assert "tur" in langs and "eng" in langs, langs; subprocess.run(["pdfinfo", "-v"], check=True, capture_output=True); subprocess.run(["pdftoppm", "-v"], check=True, capture_output=True); print("OCR araclari ve Turkce/Ingilizce dil verisi OK")'
fi
if [ "${1:-}" = --gui-self-test ]; then
  exec "$HERE/usr/bin/python3" -c 'import pdf_chat_app_v44 as a; import customtkinter as c; a.App._async_preload_system_data=lambda self: None; root=a.App(); assert a.parse_local_action("2. sayfayı göster").value == "2"; assert a.parse_local_action("bu belgeyi özetle") is None; assert a.parse_local_action("tarihleri listele").kind == "candidates"; assert a.parse_local_action("yerel yardım").kind == "help"; assert a.parse_local_action("basılı sayfa: 207").kind == "folio_printed"; assert a.parse_local_action("pdf etiketi: iv").kind == "folio_label"; assert a.parse_local_action("dipnot ara: 18").kind == "note_context"; assert a.parse_local_action("içindekiler adayları").kind == "navigation_contents"; assert a.parse_local_action("gönderme ara: Şekil 1-1").kind == "crossrefs"; assert a.parse_local_action("karakter denetimi").kind == "text_quality"; assert a.parse_local_action("OCR karşılaştır: 22").kind == "ocr_compare"; assert a.parse_local_action("OCR ara: 22-24 | kadın").kind == "ocr_search"; assert a.parse_local_action("OCR sor: 22 | Soru?").kind == "ocr_question"; assert a.parse_local_action("OCR dizini oluştur").kind == "ocr_index_build"; assert hasattr(root, "yalniz_yerel_var") and hasattr(root, "btn_yalniz_yerel"); assert hasattr(root, "key_status_lbl") and hasattr(root, "key_check_btn"); assert a._load_api_key_secure("ollama", {"ollama_key_source":"settings", "ollama_key":"test-correct"}) == "test-correct"; root._add_msg("assistant", "Kısa özet: " + "Örnek metin. " * 20 + "\n\n---\n\n", _scroll=False); root.update(); outer=root.msg_area._msg_widgets[-1]; boxes=[child for b in outer.winfo_children() for child in b.winfo_children() if hasattr(child, "_textbox")]; assert len(boxes)==1; t=boxes[0]._textbox; p=t.count("1.0", "end", "update", "ypixels"); p=p if isinstance(p,int) else p[0]; assert t.get("1.0", "end-1c").endswith("---"); assert 0 <= t.winfo_height()-p < 60; root._add_msg("assistant", "Önce\n| A | B |\n| --- | --- |\n| TABLO | 42 |\n\n" + "Metin yanıtı. " * 30 + "SON", _scroll=False); root.update(); outer=root.msg_area._msg_widgets[-1]; boxes=[child for b in outer.winfo_children() for child in b.winfo_children() if hasattr(child, "_textbox")]; assert len(boxes)==2 and boxes[-1]._textbox.get("1.0", "end-1c").endswith("SON"); t=boxes[-1]._textbox; p=t.count("1.0", "end", "update", "ypixels"); p=p if isinstance(p,int) else p[0]; assert t.winfo_height() >= p and t.dlineinfo("end-1c") is not None; root.active_pdf_path=None; root._add_msg("assistant", "Normal yanıt." + "\n" * 100, [], "", _scroll=False); root.update(); outer=root.msg_area._msg_widgets[-1]; assert outer.winfo_height() < 180; boxes=[child for b in outer.winfo_children() for child in b.winfo_children() if hasattr(child, "_textbox")]; assert len(boxes)==1 and boxes[0]._textbox.get("1.0", "end-1c")=="Normal yanıt."; root._add_msg("user", "Bu belge ne hakkında?", _scroll=False); root._add_msg("assistant", "Giriş\n| Ad | Değer |\n| --- | --- |\n| Deniz | 42 |\nSonuç", _scroll=False); root.update(); outer=root.msg_area._msg_widgets[-1]; boxes=[child for b in outer.winfo_children() for child in b.winfo_children() if hasattr(child, "_textbox")]; assert len(boxes)==2; text=boxes[-1]._textbox.get("1.0", "end-1c"); walk=lambda w: [w]+[x for child in w.winfo_children() for x in walk(child)]; labs=[x.cget("text") for x in walk(outer) if isinstance(x,c.CTkLabel)]; assert "Deniz" in labs and "42" in labs and text.endswith("Sonuç"); from tkinterweb import HtmlFrame; web=HtmlFrame(root, messages_enabled=False); web.grid(row=50, column=0); web.load_html("<html><body>PDF HTML test</body></html>"); root.update(); web.destroy(); import tkinter.font as _tf; assert _tf.Font.__del__.__module__=="pdf_chat_app_v44"; _f=_tf.Font(root=root, family="Helvetica", size=9); _n=str(_f); assert _n in root.tk.call("font","names"); a._queue_tk_deletion("font", _f); assert _n in root.tk.call("font","names"); assert a.flush_pending_tk_deletions()>=1; assert _n not in root.tk.call("font","names"); root.destroy(); print("Uygulama penceresi, normal yanıt, tkinterweb ve Tk yıkıcı kuyruğu testleri OK")'
fi
exec "$HERE/usr/bin/python3" "$HERE/usr/src/pdf_chat_app_v44.py" "$@"
RUN
chmod +x "$app/AppRun"
# aday-162: Hakkında/--version icin kisa commit (AppImage icinde .git yok).
if [[ -n "${PDFCHAT_BUILD_COMMIT:-}" ]]; then
  printf '%s\n' "$PDFCHAT_BUILD_COMMIT" > "$app/usr/src/BUILD-COMMIT"
fi
cat > "$app/pdf-chat.desktop" <<'DESKTOP'
[Desktop Entry]
Name=PDF Chat
Comment=PDF ve belge sohbet uygulaması
Exec=pdf-chat
Icon=pdf-chat
Terminal=false
Type=Application
Categories=Office;
DESKTOP
mkdir -p "$app/usr/share/metainfo"
cat > "$app/usr/share/metainfo/pdf-chat.appdata.xml" <<'APPDATA'
<?xml version="1.0" encoding="UTF-8"?>
<component type="desktop-application">
  <id>pdf-chat</id>
  <metadata_license>FSFAP</metadata_license>
  <project_license>LicenseRef-Proprietary</project_license>
  <name>PDF Chat</name>
  <summary>PDF ve belge sohbet uygulaması</summary>
  <description>
    <p>Yerel PDF okuma, arama, OCR dizini, belge karşılaştırma ve isteğe bağlı çevrimiçi sohbet; Docker ile üretilen taşınabilir AppImage.</p>
  </description>
  <launchable type="desktop-id">pdf-chat.desktop</launchable>
  <provides>
    <binary>pdf-chat</binary>
  </provides>
  <content_rating type="oars-1.1"/>
</component>
APPDATA
python - "$app/pdf-chat.png" <<'PY'
import sys
from PIL import Image, ImageDraw
im = Image.new('RGBA', (256, 256), '#6849d9')
draw = ImageDraw.Draw(im)
draw.rounded_rectangle((55, 35, 200, 220), 12, fill='white')
draw.text((93, 112), 'PDF', fill='#6849d9', stroke_width=1)
im.save(sys.argv[1])
PY
# AppDir testi paketleme öncesinde çalışır; salt okunur veri alanı kullanılmaz.
PDFCHAT_DATA_DIR="$work/test/user" PDFCHAT_SYSTEM_DIR="$work/test/system" "$app/AppRun" --self-test
if [[ -x "$app/usr/bin/tesseract" ]]; then "$app/AppRun" --ocr-self-test; fi
PDFCHAT_DATA_DIR="$work/test/user" PDFCHAT_SYSTEM_DIR="$work/test/system" xvfb-run -a "$app/AppRun" --gui-self-test
echo "Paketleme aracı ve AppImage runtime indiriliyor ve SHA-256 doğrulanıyor..."
# Dayanıklı indirme (2026-11-09 koşum dersi): GitHub geçici 504 pencereleri
# tek 'curl --retry' penceresinden (~8 sn) uzun sürebildiği için çok denemeli,
# kaldığı yerden devam eden ve doğrulanmış kopyayı /output altında önbelleğe
# alan indirme kullanılır; sonraki derlemeler önbellekten doğrular, indirmez.
cache=/output/.pdf-chat-cache
mkdir -p "$cache"
indir_dayanikli() {
  local url="$1" hedef="$2" sha="$3" ad="$4" yedek="$5"
  local onbellek="$cache/$(basename "$url")"
  local deneme
  local bekle=2
  if [[ -s "$onbellek" ]] && printf '%s  %s\n' "$sha" "$onbellek" | sha256sum -c - >/dev/null 2>&1; then
    cp -f "$onbellek" "$hedef"
    echo "$ad önbellekten doğrulandı (indirme yok)."
    return 0
  fi
  # 2) Paket içi kopya (scripts/prebuilt — projeyle taşınır, ağ gerekmez;
  #    scripts/ host'tan mount edildiği için imaj yeniden kurulumu gerektirmez).
  local paketici="/app/scripts/prebuilt/$(basename "$url")"
  if [[ -s "$paketici" ]] && printf '%s  %s\n' "$sha" "$paketici" | sha256sum -c - >/dev/null 2>&1; then
    cp -f "$paketici" "$hedef"
    cp -f "$paketici" "$onbellek" 2>/dev/null || true
    echo "$ad paket içi kopyadan doğrulandı (indirme yok); önbelleğe yazıldı."
    return 0
  fi
  # 3) Ana kaynak: GitHub (6 deneme, artan bekleme, kaldığı yerden devam).
  for deneme in 1 2 3 4 5 6; do
    echo "$ad indiriliyor (deneme $deneme/6)..."
    curl --fail --location --retry 2 --retry-delay 2 --continue-at - -o "$hedef" "$url" || true
    if [[ -s "$hedef" ]] && printf '%s  %s\n' "$sha" "$hedef" | sha256sum -c - >/dev/null 2>&1; then
      cp -f "$hedef" "$onbellek" 2>/dev/null || true
      echo "$ad indirildi ve SHA-256 doğrulandı."
      return 0
    fi
    if (( deneme < 6 )); then
      echo "$ad bu denemede doğrulanamadı; ${bekle} sn sonra yeniden denenecek."
      sleep "$bekle"
      bekle=$(( bekle < 15 ? bekle * 2 : 15 ))
      if (( deneme == 3 )); then
        rm -f "$hedef"  # sunucu aralık (devam) desteklemiyorsa temiz başla
      fi
    fi
  done
  # 4) Yedek kaynak: Drive aynası (3 deneme; aynı SHA pini — içerik garantisi
  #    kaynaktan bağımsız). GitHub uzun kesintilerde (2026-11-09 dersi) kurtarır.
  if [[ -n "$yedek" ]]; then
    echo "$ad: GitHub erişilemedi; yedek kaynağı deneniyor..."
    bekle=2
    rm -f "$hedef"
    for deneme in 1 2 3; do
      echo "$ad yedek kaynaktan indiriliyor (deneme $deneme/3)..."
      curl --fail --location --retry 2 --retry-delay 2 --continue-at - -o "$hedef" "$yedek" || true
      if [[ -s "$hedef" ]] && printf '%s  %s\n' "$sha" "$hedef" | sha256sum -c - >/dev/null 2>&1; then
        cp -f "$hedef" "$onbellek" 2>/dev/null || true
        echo "$ad yedek kaynaktan indirildi ve SHA-256 doğrulandı."
        return 0
      fi
      if (( deneme < 3 )); then
        echo "$ad yedek kaynaktan doğrulanamadı; ${bekle} sn sonra yeniden denenecek."
        sleep "$bekle"
        bekle=$(( bekle < 15 ? bekle * 2 : 15 ))
        if (( deneme == 2 )); then
          rm -f "$hedef"  # aralık desteklemeyen kaynakta temiz başlangıç
        fi
      fi
    done
  fi
  echo "HATA: $ad hiçbir kaynaktan (GitHub + yedek ayna) indirilemedi/doğrulanamadı." >&2
  echo "Elle koyma: doğrulanmış bir kopyayı aşağıdaki yola yerleştirin; sonraki" >&2
  echo "derleme önbellekten kullanır (SHA-256: $sha):" >&2
  echo "  $onbellek" >&2
  echo "Bu koşumda testler zaten yeşildi; --test'i yeniden koşmanız gerekmez." >&2
  return 1
}
indir_dayanikli "$APPIMAGETOOL_URL" "$work/appimagetool" "$APPIMAGETOOL_SHA256" "appimagetool" "$APPIMAGETOOL_MIRROR_URL" &
pid_appimagetool=$!
indir_dayanikli "$RUNTIME_URL" "$work/runtime" "$RUNTIME_SHA256" "AppImage runtime" "$RUNTIME_MIRROR_URL" &
pid_runtime=$!
indirme_rc=0
wait "$pid_appimagetool" || indirme_rc=1
wait "$pid_runtime" || indirme_rc=1
(( indirme_rc == 0 )) || exit 1
chmod +x "$work/appimagetool"
(cd "$work" && ./appimagetool --appimage-extract > /dev/null)
# Geçici dosya doğrulanana kadar önceki çıktıyı koru.
out="/output/pdf-chat-$APP_VERSION-x86_64.AppImage"
tmpout="/output/.pdf-chat-$APP_VERSION-$$.AppImage"
trap 'rm -rf "$work"; rm -f "$tmpout"' EXIT
ARCH=x86_64 "$work/squashfs-root/AppRun" --runtime-file "$work/runtime" "$app" "$tmpout"
chmod +x "$tmpout"
# Aday 16: açma-alanı da çıktı diskinde olduğundan, testten önce yer denetle;
# yoksa çalışma zamanının şifreli 'mkdir_p error'ı yerine net Türkçe mesaj ver.
bos_kb=$(df -Pk /output 2>/dev/null | awk 'NR==2{print $4}')
if [ -n "$bos_kb" ] && [ "$bos_kb" -lt 2621440 ]; then
  echo "HATA: AppImage açma-duman testi için /output diskinde en az 2,5 GB boş alan gerekli (mevcut ~$((bos_kb / 1024 / 1024)) GB)." >&2
  echo 'Temizlik: dist içindeki .pdf-chat-build.* klasörleri, eski *.AppImage kopyaları, "docker builder prune".' >&2
  exit 1
fi
# FUSE gerekmeden, doğrudan üretilen AppImage üzerinde duman testleri.
APPIMAGE_EXTRACT_AND_RUN=1 PDFCHAT_DATA_DIR="$work/test/user" PDFCHAT_SYSTEM_DIR="$work/test/system" "$tmpout" --self-test
if [[ -x "$app/usr/bin/tesseract" ]]; then APPIMAGE_EXTRACT_AND_RUN=1 "$tmpout" --ocr-self-test; fi
APPIMAGE_EXTRACT_AND_RUN=1 PDFCHAT_DATA_DIR="$work/test/user" PDFCHAT_SYSTEM_DIR="$work/test/system" xvfb-run -a "$tmpout" --gui-self-test
mv -f "$tmpout" "$out"
(cd /output && sha256sum "$(basename "$out")" > "$(basename "$out").sha256")
echo "Oluşturuldu ve duman testleri geçti: $out"
