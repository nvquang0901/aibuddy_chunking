"""PDF processing service with text extraction and OCR support."""

import re
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import List, Optional, Tuple

import fitz  # PyMuPDF

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class PDFType(str, Enum):
    """PDF type classification."""

    TEXT_BASED = "text_based"
    SCANNED = "scanned"
    MIXED = "mixed"


@dataclass
class PageContent:
    """Content extracted from a single page."""

    page_number: int
    text: str
    is_scanned: bool
    word_count: int


@dataclass
class PDFMetadata:
    """Metadata extracted from PDF."""

    title: Optional[str]
    author: Optional[str]
    total_pages: int
    file_size: int
    pdf_type: PDFType


@dataclass
class ExtractionResult:
    """Result of PDF extraction."""

    metadata: PDFMetadata
    pages: List[PageContent]
    full_text: str


class PDFProcessor:
    """PDF processor with auto-detection and OCR support."""

    def __init__(self):
        self.min_text_threshold = 50  # Minimum characters per page to consider text-based
        self.ocr_engine = None

    def _init_ocr(self):
        """Initialize OCR engine lazily."""
        if self.ocr_engine is None:
            try:
                from paddleocr import PaddleOCR

                self.ocr_engine = PaddleOCR(
                    use_angle_cls=True,
                    lang="vi",
                    use_gpu=False,
                    show_log=False,
                )
                logger.info("PaddleOCR initialized successfully")
            except ImportError:
                logger.warning("PaddleOCR not available, OCR will be disabled")
            except Exception as e:
                logger.error(f"Failed to initialize PaddleOCR: {e}")

    def detect_pdf_type(self, pdf_path: str) -> PDFType:
        """
        Detect if PDF is text-based, scanned, or mixed.

        Args:
            pdf_path: Path to PDF file

        Returns:
            PDFType indicating the type of PDF
        """
        doc = fitz.open(pdf_path)
        text_pages = 0
        scanned_pages = 0

        try:
            for page_num in range(min(doc.page_count, 5)):  # Check first 5 pages
                page = doc[page_num]
                text = page.get_text("text").strip()

                if len(text) > self.min_text_threshold:
                    text_pages += 1
                else:
                    scanned_pages += 1

            if scanned_pages == 0:
                return PDFType.TEXT_BASED
            elif text_pages == 0:
                return PDFType.SCANNED
            else:
                return PDFType.MIXED

        finally:
            doc.close()

    def extract_metadata(self, pdf_path: str) -> PDFMetadata:
        """
        Extract metadata from PDF.

        Args:
            pdf_path: Path to PDF file

        Returns:
            PDFMetadata with title, author, page count, etc.
        """
        path = Path(pdf_path)
        doc = fitz.open(pdf_path)

        try:
            metadata = doc.metadata or {}
            pdf_type = self.detect_pdf_type(pdf_path)

            return PDFMetadata(
                title=metadata.get("title") or None,
                author=metadata.get("author") or None,
                total_pages=doc.page_count,
                file_size=path.stat().st_size,
                pdf_type=pdf_type,
            )
        finally:
            doc.close()

    def extract_text_from_page(self, page: fitz.Page) -> str:
        """
        Extract text from a single page using PyMuPDF.

        Args:
            page: PyMuPDF page object

        Returns:
            Extracted text
        """
        # Try different extraction methods for best results
        text = page.get_text("text")

        if len(text.strip()) < self.min_text_threshold:
            # Try blocks extraction
            blocks = page.get_text("blocks")
            text = "\n".join(
                block[4] for block in blocks if block[6] == 0  # Text blocks only
            )

        return self._clean_text(text)

    def extract_text_with_ocr(self, page: fitz.Page) -> str:
        """
        Extract text from a scanned page using OCR.

        Args:
            page: PyMuPDF page object

        Returns:
            OCR-extracted text
        """
        self._init_ocr()

        if self.ocr_engine is None:
            logger.warning("OCR not available, returning empty text")
            return ""

        try:
            # Convert page to image
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # 2x zoom for better OCR
            img_data = pix.tobytes("png")

            # Save temporarily and run OCR
            import tempfile

            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
                tmp.write(img_data)
                tmp_path = tmp.name

            result = self.ocr_engine.ocr(tmp_path, cls=True)

            # Extract text from OCR result
            if result and result[0]:
                lines = []
                for line in result[0]:
                    if line[1]:
                        lines.append(line[1][0])
                return self._clean_text("\n".join(lines))

            return ""

        except Exception as e:
            logger.error(f"OCR failed: {e}")
            return ""

    def extract_all(self, pdf_path: str) -> ExtractionResult:
        """
        Extract all content from PDF.

        Args:
            pdf_path: Path to PDF file

        Returns:
            ExtractionResult with metadata, pages, and full text
        """
        logger.info(f"Starting extraction for: {pdf_path}")

        metadata = self.extract_metadata(pdf_path)
        doc = fitz.open(pdf_path)
        pages: List[PageContent] = []

        try:
            for page_num in range(doc.page_count):
                page = doc[page_num]

                # Extract text
                text = self.extract_text_from_page(page)
                is_scanned = len(text.strip()) < self.min_text_threshold

                # Use OCR for scanned pages
                if is_scanned and metadata.pdf_type in [PDFType.SCANNED, PDFType.MIXED]:
                    text = self.extract_text_with_ocr(page)

                pages.append(
                    PageContent(
                        page_number=page_num + 1,
                        text=text,
                        is_scanned=is_scanned,
                        word_count=len(text.split()),
                    )
                )

                if (page_num + 1) % 10 == 0:
                    logger.debug(f"Processed page {page_num + 1}/{doc.page_count}")

            full_text = "\n\n".join(page.text for page in pages if page.text)

            logger.info(
                f"Extraction complete: {len(pages)} pages, "
                f"{sum(p.word_count for p in pages)} words"
            )

            return ExtractionResult(
                metadata=metadata,
                pages=pages,
                full_text=full_text,
            )

        finally:
            doc.close()

    def _clean_text(self, text: str) -> str:
        """Clean extracted text."""
        # Remove excessive whitespace
        text = re.sub(r"\s+", " ", text)
        # Remove control characters
        text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", "", text)
        # Normalize line breaks
        text = re.sub(r"(\r\n|\r|\n)+", "\n", text)
        return text.strip()

    def parse_filename(self, filename: str) -> Tuple[Optional[str], Optional[int], Optional[str]]:
        """
        Parse filename to extract series, grade, and book type.

        Expected patterns:
        - TTNT/LT_01.pdf -> (TTNT, 1, LT)
        - HTLT/general_05.pdf -> (HTLT, 5, general)

        Args:
            filename: PDF filename or path

        Returns:
            Tuple of (series_code, grade_number, book_type)
        """
        path = Path(filename)
        name = path.stem  # Remove extension

        # Try to extract from path (e.g., "TTNT/LT_01.pdf")
        parts = path.parts
        series_code = None
        for part in parts:
            if part.upper() in ["HTLT", "SD", "TTNT", "VHNT"]:
                series_code = part.upper()
                break

        # Parse filename
        # Pattern: {type}_{grade}.pdf
        match = re.match(r"^(LT|TH|general)_(\d+)$", name, re.IGNORECASE)
        if match:
            book_type = match.group(1).upper() if match.group(1).lower() != "general" else "general"
            grade = int(match.group(2))
            return series_code, grade, book_type

        # Alternative pattern: just grade number
        match = re.match(r"^(\d+)$", name)
        if match:
            grade = int(match.group(1))
            return series_code, grade, "general"

        return series_code, None, None


# Singleton instance
pdf_processor = PDFProcessor()
