# ÜÇÜNCÜ TARAF BİLDİRİMLERİ (THIRD PARTY NOTICES)

Bu dosya kurulu Python paketlerinin meta verilerinden
`scripts/lisans_bildirimi_uret.py` ile üretilir. Yenilemek ve
doğrulamak için:

```bash
python3 scripts/lisans_bildirimi_uret.py
python3 scripts/lisans_bildirimi_uret.py --kontrol
```

## Zorunlu bağımlılıklar (requirements.txt)

### Doğrudan

| Paket | Lisans |
|---|---|
| beautifulsoup4 | MIT License |
| bm25s | MIT License |
| chardet | LGPL |
| cohere | MIT |
| ctranslate2 | MIT |
| customtkinter | Creative Commons Zero v1.0 Universal |
| diskcache | Apache 2.0 |
| fastembed | Apache License |
| keyring | MIT |
| Markdown | BSD-3-Clause |
| mistune | BSD-3-Clause |
| nltk | Apache License, Version 2.0 |
| numpy | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |
| odfpy | GNU Library or Lesser General Public License (LGPL) |
| pillow | MIT-CMU |
| pypdf | BSD-3-Clause |
| pypdfium2 | BSD-3-Clause, Apache-2.0, dependency licenses |
| python-docx | MIT |
| rank-bm25 | Apache2.0 |
| requests | Apache-2.0 |
| sentencepiece | Apache-2.0 |
| spacy | MIT |
| striprtf | BSD-3-Clause |
| tiktoken | MIT License |
| tkinterdnd2 | MIT License |
| tkinterweb | MIT |
| tomli_w | MIT License |
| zeyrek | MIT |

### Geçişli

| Paket | Lisans |
|---|---|
| annotated-doc | MIT |
| annotated-types | MIT |
| anyio | MIT |
| blis | BSD |
| catalogue | MIT |
| certifi | MPL-2.0 |
| cffi | MIT-0 |
| charset-normalizer | MIT |
| click | BSD-3-Clause |
| cloudpathlib | MIT License |
| cloudpickle | BSD-3-Clause |
| confection | MIT |
| cryptography | Apache-2.0 OR BSD-3-Clause |
| cymem | MIT |
| darkdetect | BSD-3-Clause |
| defusedxml | PSFL |
| fastavro | MIT |
| filelock | MIT |
| flatbuffers | Apache 2.0 |
| fsspec | BSD-3-Clause |
| h11 | MIT |
| hf-xet | Apache-2.0 |
| httpcore | BSD-3-Clause |
| httpcore2 | BSD-3-Clause |
| httpx | BSD-3-Clause |
| httpx2 | BSD-3-Clause |
| huggingface_hub | Apache-2.0 |
| idna | BSD-3-Clause |
| jaraco.classes | MIT License |
| jaraco.context | MIT |
| jaraco.functools | MIT |
| jeepney | MIT |
| Jinja2 | BSD License |
| joblib | BSD-3-Clause |
| loguru | MIT License |
| lxml | BSD-3-Clause |
| markdown-it-py | MIT License |
| MarkupSafe | BSD-3-Clause |
| mdurl | MIT License |
| mmh3 | MIT License |
| more-itertools | MIT |
| murmurhash | MIT |
| onnxruntime | MIT License |
| packaging | Apache-2.0 OR BSD-2-Clause |
| preshed | MIT |
| protobuf | BSD-3-Clause |
| py_rust_stemmers | MIT |
| pycparser | BSD-3-Clause |
| pydantic | MIT |
| pydantic_core | MIT |
| Pygments | BSD-2-Clause |
| PyYAML | MIT |
| regex | Apache-2.0 AND CNRI-Python |
| rich | MIT |
| scipy | BSD License |
| SecretStorage | BSD-3-Clause |
| setuptools | MIT |
| shellingham | ISC License |
| smart_open | MIT |
| soupsieve | MIT |
| spacy-legacy | MIT |
| spacy-loggers | MIT |
| srsly | MIT |
| thinc | MIT |
| tkinterweb-tkhtml | MIT |
| tokenizers | Apache Software License |
| tqdm | MPL-2.0 AND MIT |
| truststore | MIT |
| typer | MIT |
| types-requests | Apache-2.0 |
| typing_extensions | PSF-2.0 |
| typing-inspection | MIT |
| urllib3 | MIT |
| wasabi | MIT |
| weasel | MIT |
| wrapt | BSD-2-Clause |

## Paketlenen ikili bileşenler

| Bileşen | Lisans | Not |
|---|---|---|
| python | Python Software Foundation License (PSF-2.0) | Çalışma zamanı |
| tcl-tk | BSD benzeri (Tcl/Tk) | Tk arayüzü |
| dejavu-fonts | Bitstream Vera / DejaVu | Yazı tipleri |
| tesseract-ocr | Apache-2.0 | İsteğe bağlı OCR |
| poppler | GPL-2.0-or-later | İsteğe bağlı OCR araçları |

## İsteğe bağlı bağımlılıklar (requirements-optional.txt — yalnız istekle kurulur)

### Doğrudan

| Paket | Lisans |
|---|---|
| EbookLib | GNU Affero General Public License v3 or later (AGPLv3+) |
| fpdf2 | LGPL-3.0-only |
| pymupdf4llm | AGPL-3.0 (PyMuPDF bağımlılığı) |
| pypdfium2 | BSD-3-Clause, Apache-2.0, dependency licenses |
| pytesseract | Apache-2.0 |
| RapidFuzz | MIT |

### AGPL NOTU

İsteğe bağlı listede AGPL bileşen vardır ve bunlar yalnız kullanıcı
bilinçli olarak kurarsa ortamda bulunur: `pymupdf4llm` (kendi
bağımlılığı **PyMuPDF — AGPL-3.0**) ve `EbookLib` (**AGPLv3+**).
Zorunlu bağımlılık ağacında AGPL bileşen yoktur.
