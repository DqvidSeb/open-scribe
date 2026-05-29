"""Converts uploaded files to Markdown using Docling with EasyOCR."""
from __future__ import annotations

import logging
from pathlib import Path

from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import EasyOcrOptions, PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption, WordFormatOption

logger = logging.getLogger(__name__)

# Supported formats — PDF and DOCX only
SUPPORTED_SUFFIXES: frozenset[str] = frozenset({".pdf", ".docx"})

# EasyOCR languages — extend as needed
_OCR_LANGUAGES: list[str] = ["en", "es"]


def _build_converter() -> DocumentConverter:
    """Build a Docling DocumentConverter configured for EasyOCR."""
    pdf_options = PdfPipelineOptions()
    pdf_options.do_ocr = True
    pdf_options.ocr_options = EasyOcrOptions(
        lang=_OCR_LANGUAGES,
        # use_gpu will auto-detect CUDA; falls back to CPU transparently
    )
    pdf_options.do_table_structure = True
    pdf_options.table_structure_options.do_cell_matching = True

    return DocumentConverter(
        allowed_formats=[InputFormat.PDF, InputFormat.DOCX],
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=pdf_options),
            InputFormat.DOCX: WordFormatOption(),
        },
    )


# Module-level singleton — the converter loads ML models once per process.
# The worker process keeps this alive across multiple job executions.
_converter: DocumentConverter | None = None


def get_converter() -> DocumentConverter:
    global _converter  # noqa: PLW0603
    if _converter is None:
        logger.info("Initializing Docling converter (models load once per process)")
        _converter = _build_converter()
    return _converter


class ConversionService:
    """
    Synchronous Docling conversion wrapped for use inside an ARQ worker task.

    Call convert_to_markdown() directly from the worker — it runs in its own
    process so blocking the event loop is not a concern.
    """

    def convert_to_markdown(self, file_path: str) -> str:
        """
        Convert a PDF or DOCX file to Markdown.

        Args:
            file_path: Absolute path to the source document.

        Returns:
            Markdown string.

        Raises:
            FileNotFoundError: If file_path does not exist.
            ValueError: If file type is not supported.
            RuntimeError: If Docling conversion fails.
        """
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        if path.suffix.lower() not in SUPPORTED_SUFFIXES:
            raise ValueError(
                f"Unsupported file type '{path.suffix}'. "
                f"Allowed: {', '.join(sorted(SUPPORTED_SUFFIXES))}"
            )

        logger.info("Converting '%s' to Markdown (%.1f MB)", path.name, path.stat().st_size / 1e6)

        try:
            converter = get_converter()
            result = converter.convert(str(path))

            if result.status.name not in ("SUCCESS", "PARTIAL_SUCCESS"):
                raise RuntimeError(
                    f"Docling conversion ended with status '{result.status.name}'"
                )

            if result.status.name == "PARTIAL_SUCCESS":
                logger.warning(
                    "Partial conversion for '%s' — some pages may be missing", path.name
                )

            markdown = result.document.export_to_markdown()
            logger.info("Conversion complete: %d characters of Markdown", len(markdown))
            return markdown

        except (FileNotFoundError, ValueError):
            raise
        except Exception as exc:
            logger.exception("Docling conversion failed for '%s'", path.name)
            raise RuntimeError(f"Conversion failed: {exc}") from exc
