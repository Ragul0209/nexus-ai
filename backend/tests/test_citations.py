import uuid

import pytest

from app.ingestion.chunker import MAX_TOKENS
from app.llm.citations import find_citations
from app.llm.ollama import CONTEXT_TOKENS, MAX_ANSWER_TOKENS
from app.models import Chunk
from app.retrieval.context import assemble_passages
from app.retrieval.results import RetrievedChunk
from app.services.chat_service import PASSAGE_COUNT

DOCUMENT = uuid.uuid4()
SHARED = "This sentence is in both chunks because neighbours overlap."


def result(text, file_name="a.md", document_id=DOCUMENT, **place):
    chunk = Chunk(id=uuid.uuid4(), document_id=document_id, content=text, **place)
    return RetrievedChunk(chunk, file_name, 1.0)


def cite(quotes, *results):
    return find_citations(quotes, assemble_passages(results))


def texts(*results):
    return [passage.text for passage in assemble_passages(results)]


def test_exact_lines_of_a_quote():
    chunk = result("one\ntwo\nfirst part\nsecond part\nlast", start_line=10, end_line=14)
    [citation] = cite(["First part second   part"], chunk)
    assert citation.quote == "first part\nsecond part"
    assert (citation.start_line, citation.end_line) == (12, 13)
    assert citation.source is chunk


def test_pdf_quote_has_a_page_but_no_lines():
    [citation] = cite(["some words here"], result("Some words here.", page_number=4))
    assert citation.source.chunk.page_number == 4
    assert citation.start_line is citation.end_line is None


@pytest.mark.parametrize(
    "quote",
    [
        "Passwords are hashed with bcrypt",  # one word changed
        "Passwords Argon2",  # words left out
        "the",  # proves nothing
        "",
        "   ",
        ".*",
    ],
)
def test_invented_or_useless_quotes_are_dropped(quote):
    assert cite([quote], result("the Passwords are hashed with Argon2")) == []


def test_special_characters_are_ordinary_text():
    [citation] = cite(["RRF(d) = Σ 1 / (k + rank(d))"], result("x RRF(d) = Σ 1 / (k + rank(d))"))
    assert citation.quote == "RRF(d) = Σ 1 / (k + rank(d))"


def test_same_quote_is_cited_once_and_order_is_kept():
    first, second = result("alpha beta gamma"), result("delta epsilon", "b.md")
    citations = cite(["delta epsilon", "alpha beta", "Delta Epsilon"], first, second)
    assert [c.source.file_name for c in citations] == ["b.md", "a.md"]


def test_overlap_is_removed_whichever_chunk_comes_first():
    before = "Start of the text. " + SHARED
    after = SHARED + " End of the text."
    assert texts(result(before), result(after)) == [before, " End of the text."]
    assert texts(result(after), result(before)) == [after, "Start of the text. "]


def test_quote_from_removed_text_is_still_found():
    chunks = result("Start. " + SHARED), result(SHARED + " End.")
    [citation] = cite([SHARED + " End."], *chunks)
    assert citation.source is chunks[1]


def test_only_real_repetitions_are_removed():
    other = uuid.uuid4()
    assert texts(result("cat dog"), result("dog cat")) == ["cat dog", "dog cat"]
    same_words = result("A " + SHARED), result(SHARED + " B", document_id=other)
    assert texts(*same_words) == ["A " + SHARED, SHARED + " B"]
    copies = result("same"), result("same", "copy.md", document_id=other)
    assert texts(*copies) == ["same"]


def test_the_longest_possible_prompt_fits():
    """Doubled, because JSON escapes quotes and the model splits words its own way."""
    longest_question = 1000  # at worst one token per character
    rules = 500
    needed = 2 * PASSAGE_COUNT * MAX_TOKENS + longest_question + rules
    assert needed + MAX_ANSWER_TOKENS <= CONTEXT_TOKENS
