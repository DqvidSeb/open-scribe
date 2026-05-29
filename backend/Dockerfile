FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    # Docling stores models here by default
    DOCLING_MODELS_PATH=/root/.cache/docling \
    # EasyOCR stores models here
    EASYOCR_MODULE_PATH=/root/.cache/easyocr

WORKDIR /app

# System dependencies required by Docling, EasyOCR, and asyncpg
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    # PDF rendering (poppler)
    poppler-utils \
    libpoppler-cpp-dev \
    # Image processing
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    # Tesseract (fallback OCR, also required by some Docling deps)
    tesseract-ocr \
    tesseract-ocr-eng \
    tesseract-ocr-spa \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies first (layer cache)
COPY pyproject.toml .
RUN pip install -e .

# ── Pre-download Docling + EasyOCR models at build time ───────────────────────
# This keeps runtime predictable at the cost of a larger image (~2-3 GB).
# Models are baked into the image layer; mount docling_models volume to share
# them across api and worker containers without re-downloading.
RUN python - <<'EOF'
import os
# Trigger Docling model download (layout + table detection models)
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.datamodel.pipeline_options import PdfPipelineOptions, EasyOcrOptions
from docling.datamodel.base_models import InputFormat

pipeline_options = PdfPipelineOptions()
pipeline_options.do_ocr = True
pipeline_options.ocr_options = EasyOcrOptions(lang=["en", "es"])
pipeline_options.do_table_structure = True

# Instantiating the converter triggers model download
DocumentConverter(
    format_options={
        InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
    }
)
print("Docling models pre-downloaded successfully.")
EOF

COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
