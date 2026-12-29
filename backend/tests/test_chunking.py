import pytest

from app.ingestion import tokenizer
from app.ingestion.chunker import (
    MAX_OVERLAP,
    MAX_TOKENS,
    MIN_OVERLAP,
    chunk_sections,
)
from app.ingestion.cleaner import clean_extracted_text
from app.ingestion.extractors import Section
from app.ingestion.tokenizer import find_tokens

MODEL_LIMIT = 512 - 2  # the model adds two tokens of its own


def split(text, keep_lines=True):
    return chunk_sections([Section(text=text)], keep_lines=keep_lines)


def token_count(text):
    return len(find_tokens(text)[0])


def numbered(count, pattern="Sentence {} explains one small thing. "):
    return "".join(pattern.format(number) for number in range(count))


def test_short_text_is_one_chunk():
    [chunk] = split("Tokens last 60 minutes.")
    assert chunk.text == "Tokens last 60 minutes."
    assert (chunk.start_line, chunk.end_line) == (1, 1)
    assert chunk.token_count == token_count(chunk.text)


def test_text_without_tokens_gives_no_chunks():
    assert split(" \n ") == []


SAMPLES = {
    "sentences": numbered(400),
    "lines": numbered(400, "log line {} status=ok\n"),
    "paragraphs": numbered(100, "Paragraph {}. It has a few sentences. Really.\n\n"),
    "code": numbered(200, "def function_{0}(value):\n    return value + {0}\n\n\n"),
    "no spaces": numbered(1500, "a{},"),
    "accents and symbols": numbered(300, "Größe {} café 日本語 ✓ naïve. "),
}


@pytest.mark.parametrize("text", SAMPLES.values(), ids=SAMPLES.keys())
def test_chunk_rules_hold_for_every_kind_of_text(text):
    chunks = split(text)
    assert len(chunks) > 1

    covered_to = previous_start = 0
    for index, chunk in enumerate(chunks):
        assert chunk.token_count <= MAX_TOKENS
        assert token_count(chunk.text) <= MODEL_LIMIT

        # An exact quote, found where its line number says it is.
        start = text.index(chunk.text, previous_start)
        assert text.count("\n", 0, start) + 1 == chunk.start_line
        end = start + len(chunk.text)
        assert text.count("\n", 0, end) + 1 == chunk.end_line

        # Nothing is lost between chunks, and each one repeats some text.
        if index > 0:
            assert start < covered_to
            overlap = token_count(text[start:covered_to])
            assert MIN_OVERLAP - 5 <= overlap <= MAX_OVERLAP + 5
        covered_to, previous_start = end, start + 1
    assert text[covered_to:].strip() == ""


def test_cuts_between_paragraphs_when_possible():
    chunks = split(SAMPLES["paragraphs"])
    assert all(chunk.text.startswith("Paragraph") for chunk in chunks)
    assert all(chunk.text.endswith("Really.") for chunk in chunks)


def test_cuts_between_sentences_when_there_are_no_lines():
    chunks = split(SAMPLES["sentences"])
    assert all(chunk.text.startswith("Sentence") for chunk in chunks)
    assert all(chunk.text.endswith(".") for chunk in chunks)


def test_first_line_keeps_its_indentation():
    code = "class A:\n" + numbered(200, "    value_{0} = {0}\n")
    assert all(chunk.text.startswith("    ") for chunk in split(code)[1:])


def test_chunks_never_cross_pages():
    page = numbered(100)
    sections = [Section(page, page_number=1), Section("Last page.", page_number=7)]
    chunks = chunk_sections(sections, keep_lines=False)

    assert {chunk.page_number for chunk in chunks[:-1]} == {1}
    assert (chunks[-1].text, chunks[-1].page_number) == ("Last page.", 7)
    assert all(chunk.start_line is chunk.end_line is None for chunk in chunks)


def test_long_text_is_not_cut_off():
    # Without no_truncation(), the tokenizer would stop at 512 tokens.
    assert token_count("word " * 2000) == 2000


@pytest.mark.parametrize("text", [SAMPLES["code"], SAMPLES["sentences"]])
def test_working_in_blocks_does_not_change_the_result(monkeypatch, text):
    whole = find_tokens(text)
    monkeypatch.setattr(tokenizer, "BLOCK_CHARACTERS", 999)
    assert find_tokens(text) == whole


def test_cleaner_tidies_extracted_text():
    messy = "  The ﬁrst\u00a0 con\u00adfiguration \n\n\n\n  uses   JWT_SECRET_KEY.  "
    assert clean_extracted_text(messy) == (
        "The first configuration\n\nuses JWT_SECRET_KEY."
    )
