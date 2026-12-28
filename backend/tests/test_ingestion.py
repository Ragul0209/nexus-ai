import zipfile
from io import BytesIO

import pymupdf
import pytest
from docx import Document

from app.ingestion.extractors import (
    ExtractionError,
    Section,
    UnsupportedFileTypeError,
    docx_extractor,
    extract,
)


def make_pdf(*pages: str, **save_options) -> bytes:
    with pymupdf.open() as pdf:
        for text in pages:
            page = pdf.new_page()
            if text:
                page.insert_text((72, 72), text)
        return pdf.tobytes(**save_options)


def make_docx(build) -> bytes:
    document = Document()
    build(document)
    output = BytesIO()
    document.save(output)
    return output.getvalue()


def test_pdf_keeps_real_page_numbers():
    sections = extract("guide.pdf", make_pdf("Login guide", "", "Error codes"))

    # Page 2 is blank and dropped; page 3 must not become page 2.
    assert [(s.page_number, s.text.strip()) for s in sections] == [
        (1, "Login guide"),
        (3, "Error codes"),
    ]


def test_docx_keeps_paragraphs_and_tables_in_order():
    def build(document):
        document.add_heading("Payment API")
        table = document.add_table(rows=2, cols=2)
        for cell, text in zip(
            [c for row in table.rows for c in row.cells],
            ["name", "type", "amount", "int"],
            strict=True,
        ):
            cell.text = text
        document.add_paragraph("All fields are required.")

    [section] = extract("api.docx", make_docx(build))

    assert section.page_number is None
    assert section.text.splitlines() == [
        "Payment API",
        "name | type",
        "amount | int",
        "All fields are required.",
    ]


def test_docx_merged_cell_appears_once():
    def build(document):
        table = document.add_table(rows=1, cols=3)
        table.cell(0, 0).merge(table.cell(0, 1)).text = "merged"
        table.cell(0, 2).text = "last"

    [section] = extract("table.docx", make_docx(build))
    assert section.text == "merged | last"


@pytest.mark.parametrize("name", ["notes.txt", "README.md", "main.py", "MAIN.PY"])
def test_text_files_are_read(name):
    assert extract(name, "héllo ✓".encode()) == [Section(text="héllo ✓")]


def test_python_line_numbers_are_kept():
    source = b"\r\n\r\ndef login():\r\n    return True\r\n"
    [section] = extract("auth.py", source)

    # Line 3 of the file is still line 3 of the text.
    assert section.text.split("\n")[2] == "def login():"


def test_python_code_is_never_executed(tmp_path):
    target = tmp_path / "executed.txt"
    source = f"open({str(target)!r}, 'w').write('ran')"

    assert extract("evil.py", source.encode())[0].text == source
    assert not target.exists()


@pytest.mark.parametrize("encoding", ["utf-8-sig", "utf-16"])
def test_windows_encodings_are_read(encoding):
    assert extract("notes.txt", "héllo".encode(encoding))[0].text == "héllo"


@pytest.mark.parametrize("name", ["virus.exe", "noextension", "archive.pdf.zip"])
def test_unsupported_types_are_rejected(name):
    with pytest.raises(UnsupportedFileTypeError):
        extract(name, b"data")


ENCRYPTED = {
    "encryption": pymupdf.PDF_ENCRYPT_AES_256,
    "owner_pw": "owner",
    "user_pw": "user",
}


@pytest.mark.parametrize(
    ("name", "data", "message"),
    [
        ("a.txt", b"", "empty"),
        ("a.txt", b"  \n\t ", "No text"),
        ("a.txt", b"\xe9\xff\xfa", "not readable text"),
        ("a.txt", b"abc\x00def", "binary"),
        ("fake.pdf", b"I am not a PDF", "not a valid PDF"),
        ("damaged.pdf", b"%PDF-1.7\ngarbage", "damaged"),
        ("scanned.pdf", make_pdf(""), "No text"),
        ("locked.pdf", make_pdf("secret", **ENCRYPTED), "password-protected"),
        ("fake.docx", b"I am not a DOCX", "not a valid DOCX"),
    ],
)
def test_bad_files_give_a_clear_error(name, data, message):
    with pytest.raises(ExtractionError, match=message):
        extract(name, data)


def test_zip_that_is_not_a_docx_is_rejected():
    output = BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr("hello.txt", "hi")

    with pytest.raises(ExtractionError, match="damaged"):
        extract("other.docx", output.getvalue())


def test_docx_that_unpacks_too_large_is_rejected(monkeypatch):
    data = make_docx(lambda document: document.add_paragraph("hello"))
    assert extract("ok.docx", data)

    monkeypatch.setattr(docx_extractor, "MAX_UNPACKED_BYTES", 1000)
    with pytest.raises(ExtractionError, match="too large"):
        extract("bomb.docx", data)
