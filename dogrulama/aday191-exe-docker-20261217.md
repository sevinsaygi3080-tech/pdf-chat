# aday-191 — Windows-EXE hattı: wine-altında pip'in ölümü ve konak-site-packages mimarisi (2026-12-17)

## Hedef
aday-100'de tasarlanan PBS-zip tabanlı EXE hattı (`Dockerfile.exe` + `scripts/pdfchat_exe.spec`)
hiç uçtan-uca koşmamıştı. Bu aday hattı ilk kez derleyip çalıştırdı ve kırılan her halkayı
kanıtla onardı.

## Kanıt-zinciri (loglar: `/home/elma/e5_indir/`, `dist/`)

### 1. wine-altında pip tamamen ölü — SSL (aday-100'ün ana varsayımı çürüdü)
- `PIP_USE_DEPRECATED=ssl` modern pip'te geçersiz-değer → rc=3 (`exe_pipenv1.log`).
- Asıl sorun: truststore, TLS oturumunu Windows-sertifika-deposundan açmaya çalışıyor;
  wine-altında winsock/TLS her el sıkışmasında `[SSL] unknown error (_ssl.c:3094)`.
  `--no-index` ile bile pip **başlangıçta** oturum açmaya çalışıp ölüyor (`exe_pipenv2.log`).
- **Sonuç: pip wine'dan tamamen çıkarıldı.**

### 2. Konak-tarafı site-packages mimarisi
- `uv pip install --target build/py-site --python-version 3.12 --python-platform windows
  --find-links build/py-wheels -r requirements.txt -r requirements-exe.txt` (468 MB;
  `py_site_kur.log`).
- Neden uv: `pip --target` marker'ları **konak-3.13'e göre** değerlendirip fastembed'in
  py3.13-dalı numpy>=2'sini devreye alıyordu; uv hedef-marker'ları doğru değerlendirir.
  numpy==1.26.4 pini (aday-100) korundu: `SITE-OK 1.26.4 83.0` (matmul wine-altında OK,
  `exe_npsmoke.log`).
- Saf-python sdist'leri konakta tekerlendi: odfpy 1.4.1, rank-bm25 0.2.2, zeyrek 0.2.0
  → `build/py-wheels` (`win_wheels_download.log`).

### 3. bookworm → trixie (bcryptprimitives.dll)
- wine 8.0'da `bcryptprimitives.dll` yok; Rust-std'ye bağlı pyo3 paketleri (tokenizers,
  pydantic-core) `DLL load failed` ile ölüyordu (`exe_envdiagn*.log`). onnxruntime /
  PyInstaller / CTK etkilenmedi. Eski "trixie'de msiexec rc=1" kaydı MSI-hattına aitti,
  geçersiz. `FROM debian:trixie-slim` (wine 10).

### 4. Spec üç düzeltme (ilk kez koşulduğu için ilk kez görüldü)
- `kok = SPECPATH/..` — spec `scripts/` altından koştuğu için `src/... not found`
  (`exe_pyinstaller1.log`).
- excludes += `darkdetect._mac_detect`, `keyring.backends.macOS` — PyInstaller 6.22
  taraması macOS modüllerinde RuntimeError atıyordu (`exe_pyinstaller2/3.log`).
- `datas += collect_data_files("zeyrek")` — `turkish-letter-names.txt` eksikliği açılışı
  öldürüyordu (`exe_pyinstaller4.log`).

### 5. EXE derlendi ve ÇALIŞTI
- `dist/pdfchat_exe/pdf-chat.exe` + `_internal` = **383 MB**; `Building EXE ... completed
  successfully`, SONUC=0 (`exe_pyinstaller5.log`).
- **EXE-ÇALIŞMA** (aday-100 standardı): kapsayıcıda xvfb+wine dumanı — **58 INFO satırı**,
  ConfigManager → preloader → **"Zeyrek hazır"** → preloader-tamamlandı (`/tmp/exe_duman.log`,
  DUMAN=0). Günlük `dist/` dışına yazılır; `dist/` içindeki dosya tazelik kapısını kırar. Görünen "başarısız/yok" satırları isteğe-bağlı paketlerin tasarım-davranışı
  (NLTK-data, FastEmbed-modeli, GGUF, Argos — kapsayıcıda ağ yok, kullanıcı-onaylı indirmeler).

## Yapı-pinleri
`tests/test_aday191.py` (5 test): trixie+bcryptprimitives-notu, COPY py-site+SITE-OK,
ENV-PIP_USE_DEPRECATED-iz-yokluğu, spec kok+".." ve zeyrek-datas, macOS-exclude'lar,
.dockerignore. `tests/test_aday100.py` excludes-pini güncellendi. Toplam: aday100 (5)
+ aday191 (5) = 10 passed; 187/188/189/190 pinleri de yeşil (28+10).

## Etki
- EXE engeli (kullanıcı kararı, "en zor" iş) ilk kez **çalışır** durumda: yeni EXE
  istendiğinde `docker build -f Dockerfile.exe` + spec koşumu yeterli.
- Aday-100'ün "pip wine-altında kurulabilir" varsayımı yanlıştı; mimari belgelendi.

## Ertelenen / not
- EXE-dumanını ci_yerel'e koşullu bağlama (imaj 4 GB) ayrı kullanıcı kararı.
- `pdf-chat.sh --exe` sarmalayıcısının uçtan-uca denemesi ayrı iş.
- Temizlik: Dockerfile.nptest/.npdiag, diag betikleri, requirements-filtreli.txt silindi;
  `build/` .gitignore'a alındı (py-site 468 MB, dist 383 MB repoya girmez).
