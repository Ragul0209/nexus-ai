"""Find the tokens in a text, exactly as the embedding model will see them."""

from array import array
from functools import lru_cache

from tokenizers import Tokenizer

# The embedding model. app/retrieval/embeddings.py uses the same name and
# revision, so chunks are measured with the tokenizer that will read them.
MODEL_NAME = "BAAI/bge-small-en-v1.5"
# A fixed revision: a change to the model online cannot change our chunks.
MODEL_REVISION = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"

# Long texts are processed in blocks to keep memory use low.
BLOCK_CHARACTERS = 100_000


@lru_cache(maxsize=1)
def _load_tokenizer() -> Tokenizer:
    """Downloaded from Hugging Face the first time, then read from disk."""
    tokenizer = Tokenizer.from_pretrained(MODEL_NAME, revision=MODEL_REVISION)
    # We need every token, so never cut the text short or fill it up.
    tokenizer.no_truncation()
    tokenizer.no_padding()
    return tokenizer


def find_tokens(text: str) -> tuple[array, array]:
    """Return where each token starts and ends, as positions in the text."""
    tokenizer = _load_tokenizer()
    starts, ends = array("L"), array("L")
    position = 0
    while position < len(text):
        block_end = _block_end(text, position)
        encoding = tokenizer.encode(
            text[position:block_end], add_special_tokens=False
        )
        for start, end in encoding.offsets:
            starts.append(position + start)
            ends.append(position + end)
        position = block_end
    return starts, ends


def _block_end(text: str, start: int) -> int:
    """End a block after a line break or space, so that no word is split.

    A block with neither (100,000 characters in a row) is cut anyway.
    """
    limit = start + BLOCK_CHARACTERS
    if limit >= len(text):
        return len(text)
    for separator in ("\n", " "):
        found = text.rfind(separator, start, limit)
        if found != -1:
            return found + 1
    return limit
