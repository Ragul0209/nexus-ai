import threading

import pymupdf

from app.ingestion.extractors.base import ExtractionError, Section

# PyMuPDF is not thread-safe, and FastAPI handles requests in several threads,
# so only one PDF is read at a time.
_pdf_lock = threading.Lock()

# Report problems through exceptions instead of printing them.
pymupdf.TOOLS.mupdf_display_errors(False)
pymupdf.TOOLS.mupdf_display_warnings(False)


def extract_pdf(data: bytes) -> list[Section]:
    # Check the content, because anything can be named "report.pdf".
    if b"%PDF-" not in data[:1024]:
        raise ExtractionError("The file is not a valid PDF.")

    with _pdf_lock:
        try:
            with pymupdf.open(stream=data, filetype="pdf") as pdf:
                if pdf.needs_pass:
                    raise ExtractionError("The PDF is password-protected.")
                if pdf.page_count == 0:
                    raise ExtractionError("The PDF is damaged and has no pages.")
                return [
                    Section(
                        text=page.get_text().replace("\x00", ""),
                        page_number=number,
                    )
                    for number, page in enumerate(pdf, start=1)
                ]
        except ExtractionError:
            raise
        # A damaged file can fail in many ways inside the library.
        except Exception as error:
            raise ExtractionError("The PDF is damaged and cannot be read.") from error
