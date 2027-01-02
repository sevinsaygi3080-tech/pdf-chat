FROM python:3.12-slim-bookworm
ARG INSTALL_OPTIONAL=0
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    PDFCHAT_DATA_DIR=/data/user PDFCHAT_SYSTEM_DIR=/data/system HOME=/data/user \
    NLTK_DATA=/data/system/nltk_data FASTEMBED_CACHE_DIR=/data/system/fastembed \
    PDFCHAT_BUNDLED_FASTEMBED=/opt/pdfchat/fastembed-model \
    PDFCHAT_BUNDLED_NLTK_DATA=/usr/local/share/pdfchat/nltk-data \
    TIKTOKEN_CACHE_DIR=/usr/local/share/pdfchat/tiktoken
# aday-82: poppler-utils kaldırıldı; raster=pypdfium2 (pip, wheel-gömülü).
# NOT (aday-82a): Dockerfile'da satır-ortası "#" yorum DEĞİLDİR; devam-satırı
# ("\"-sonlu) sonrasına asla yorum yazılmaz — BuildKit "unknown instruction" hatası.
RUN apt-get update && apt-get install -y --no-install-recommends \
    tk libtk8.6 libtcl8.6 libx11-6 libxext6 libxrender1 libxft2 libfontconfig1 \
    libxcursor1 libxfixes3 \
    libfreetype6 libgl1 libglib2.0-0 libgomp1 libnss3 fonts-dejavu-core \
    xvfb xauth curl ca-certificates file desktop-file-utils squashfs-tools \
    && if [ "$INSTALL_OPTIONAL" = 1 ]; then apt-get install -y --no-install-recommends \
       tesseract-ocr tesseract-ocr-tur tesseract-ocr-eng; fi \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt requirements-optional.txt ./
RUN if [ "$INSTALL_OPTIONAL" = 1 ]; then pip install -r requirements-optional.txt; else pip install -r requirements.txt; fi \
    && pip install 'pytest>=9.0.3,<10' \
    && python -c "import ctranslate2, sentencepiece" # duman-kapısı: eksik/bozuk kurulum derlemeyi DÜŞÜRÜR (2026-11-09 koşum bulgusu)
# spaCy model sürümü kütüphane ile eşleşir; resmi yayım checksum kontrolü.
RUN (curl -fsSL --retry 3 -o /tmp/xx_sent_ud_sm-3.8.0-py3-none-any.whl \
    https://github.com/explosion/spacy-models/releases/download/xx_sent_ud_sm-3.8.0/xx_sent_ud_sm-3.8.0-py3-none-any.whl \
    || curl -fsSL --retry 2 -o /tmp/xx_sent_ud_sm-3.8.0-py3-none-any.whl \
    "https://drive.usercontent.google.com/download?id=1sfGGXH7wT9j3incBKODU1V46rGfNsvbB&export=download&confirm=t") \
    && echo '1b5fb9321723b395f76458d2a13b7a3673c537eb58c0a9df3778f4e0950180b4  /tmp/xx_sent_ud_sm-3.8.0-py3-none-any.whl' | sha256sum -c - \
    && pip install --no-deps /tmp/xx_sent_ud_sm-3.8.0-py3-none-any.whl \
    && rm /tmp/xx_sent_ud_sm-3.8.0-py3-none-any.whl
# cl100k_base token verisi imajda: ilk sorguda ağ indirmesi gerekmez.
RUN mkdir -p "$TIKTOKEN_CACHE_DIR" \
    && (curl -fsSL --retry 3 -o "$TIKTOKEN_CACHE_DIR/9b5ad71b2ce5302211f9c61530b329a4922fc6a4" \
       https://openaipublic.blob.core.windows.net/encodings/cl100k_base.tiktoken \
    || curl -fsSL --retry 2 -o "$TIKTOKEN_CACHE_DIR/9b5ad71b2ce5302211f9c61530b329a4922fc6a4" \
       "https://drive.usercontent.google.com/download?id=1hhl2eFpON08nYGOpSsAnIZlYxWwLjO5w&export=download&confirm=t") \
    && echo "223921b76ee99bde995b7ff738513eef100fb51d18c93597a113bcffe865b2a7  $TIKTOKEN_CACHE_DIR/9b5ad71b2ce5302211f9c61530b329a4922fc6a4" | sha256sum -c -
# NLTK punkt_tab + Türkçe stopwords imajda, sha256 sabitli zip'lerden: ilk
# açılışta indirilmek yerine PDFCHAT_BUNDLED_NLTK_DATA'dan data/system
# altına bir kez kopyalanır. AppImage üretimi aynı klasörü içine alır.
RUN set -e; d=/usr/local/share/pdfchat/nltk-data; mkdir -p "$d" /tmp/nltk-zip \
    && (curl -fsSL --retry 3 -o /tmp/nltk-zip/punkt_tab.zip \
       https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/tokenizers/punkt_tab.zip \
    || curl -fsSL --retry 2 -o /tmp/nltk-zip/punkt_tab.zip \
       "https://drive.usercontent.google.com/download?id=1GtBkJSV3MVKUMDFDJDfPksClL93olHBX&export=download&confirm=t") \
    && (curl -fsSL --retry 3 -o /tmp/nltk-zip/stopwords.zip \
       https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/stopwords.zip \
    || curl -fsSL --retry 2 -o /tmp/nltk-zip/stopwords.zip \
       "https://drive.usercontent.google.com/download?id=1Gxg8SjfADUyS1BKDGH4Xsmzvg0WpkMll&export=download&confirm=t") \
    && echo 'e57f64187974277726a3417ca6f181ec5403676c717672eef6a748a7b20e0106  /tmp/nltk-zip/punkt_tab.zip' | sha256sum -c - \
    && echo '48c0e52d8b52546e827f53761fb30300c0ab94f70660d28bd65ba0a86270946b  /tmp/nltk-zip/stopwords.zip' | sha256sum -c - \
    && python -c "import zipfile as z; z.ZipFile('/tmp/nltk-zip/punkt_tab.zip').extractall('$d/tokenizers'); z.ZipFile('/tmp/nltk-zip/stopwords.zip').extractall('$d/corpora')" \
    && rm -rf /tmp/nltk-zip \
    && test -f "$d/tokenizers/punkt_tab/turkish/ortho_context.tab" \
    && test -f "$d/corpora/stopwords/turkish"
# Tek yönetim betiği dosyaları SHA-256 kontrol ederek bu derleme alanına hazırlar.
COPY .fastembed-build/ /opt/pdfchat/fastembed-model/
COPY scripts/install_fastembed_model.py /tmp/pdfchat-verify-model.py
RUN python /tmp/pdfchat-verify-model.py --dir /opt/pdfchat/fastembed-model --verify-only \
    && python -c 'from fastembed import TextEmbedding; m=TextEmbedding(model_name="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", specific_model_path="/opt/pdfchat/fastembed-model", local_files_only=True, threads=2); assert len(next(m.embed(["Türkçe test"]))) == 384' \
    && rm /tmp/pdfchat-verify-model.py
COPY src/ /app/src/
COPY tests/ /app/tests/
COPY scripts/ /app/scripts/
COPY pdf-chat.sh Dockerfile /app/
COPY LICENSE THIRD_PARTY_NOTICES.md /app/
ENV PYTHONPATH=/app/src
RUN useradd --no-create-home --uid 1000 appuser
USER appuser
CMD ["python", "/app/src/pdf_chat_app_v44.py"]
