import pytest

from app.code_intelligence import python_splitter
from app.code_intelligence.python_splitter import chunk_python
from app.ingestion.chunker import MAX_TOKENS
from app.ingestion.pipeline import process_file
from app.models import Chunk
from tests.test_chat import chat, fake_model, reply  # noqa: F401  (fixture)
from tests.test_documents import list_chunks, upload, workspace_id  # noqa: F401
from tests.test_search import ask, fast_embeddings, index  # noqa: F401  (fixtures)

CODE = '''\
"""Accounts."""
import os

# Explains the function.
@cache
@log(level=1)
def load(name):
    def inner():
        return name
    return inner

LIMIT = 5

class User:
    """A person."""

    def greet(self):
        return "hi"

async def main():
    pass
'''


def places(code):
    return [(c.symbol, c.start_line, c.end_line) for c in chunk_python(code)]


def long_body(lines=60, indent=8):
    return "".join(f"{' ' * indent}value_{n} = compute({n})\n" for n in range(lines))


def test_functions_classes_and_other_code():
    assert places(CODE) == [
        (None, 1, 2),
        ("load", 4, 10),  # with its comment and decorators
        (None, 12, 12),
        ("User", 14, 18),  # small, so it stays whole
        ("main", 20, 21),
    ]


def test_long_class_is_split_into_methods():
    code = (
        "class Service:\n    limit = 1\n\n"
        f"    def first(self):\n{long_body(40)}\n"
        f"    @property\n    def second(self):\n{long_body(40)}"
    )
    assert places(code) == [
        ("Service", 1, 2),
        ("Service.first", 4, 44),
        ("Service.second", 46, 87),
    ]


def test_very_long_function_keeps_its_name_and_real_lines():
    code = "import os\n\n" + "def big():\n" + long_body(300, 4)
    chunks = [c for c in chunk_python(code) if c.symbol == "big"]
    assert len(chunks) > 1
    assert (chunks[0].start_line, chunks[-1].end_line) == (3, 303)


@pytest.mark.parametrize(
    "code",
    [
        CODE,
        "class A:\n" + "".join(f"    def m{n}(self):\n{long_body(9)}\n" for n in range(9)),
        "def a(): pass; x = 1\ndef b(): pass\n",
        "x = 1; y = 2\nif x:\n    def hidden():\n        pass\n",
        'text = """\n# not a comment"""\ndef a():\n    return "é"\n',
        "\n\n\ndef a():\n\tpass\n\n\n",
    ],
)
def test_nothing_is_lost_repeated_or_changed(code):
    lines = code.split("\n")
    covered = []
    for chunk in chunk_python(code):
        assert chunk.token_count <= MAX_TOKENS
        assert chunk.text == "\n".join(lines[chunk.start_line - 1 : chunk.end_line])
        covered += range(chunk.start_line, chunk.end_line + 1)
    assert len(covered) == len(set(covered))
    missing = set(range(1, len(lines) + 1)) - set(covered)
    assert all(not lines[number - 1].strip() for number in missing)


@pytest.mark.parametrize(
    "code",
    ["def broken(:\n    pass", "print 'python 2'", "x = " + "(" * 100_000 + "1"],
)
def test_code_that_cannot_be_parsed_is_split_like_text(code):
    assert chunk_python(code) is None
    chunks = process_file("a.py", code.encode()).chunks
    assert chunks[0].start_line == 1
    assert all(chunk.symbol is None for chunk in chunks)


def test_huge_files_are_not_parsed(monkeypatch):
    monkeypatch.setattr(python_splitter, "MAX_CHARACTERS", 10)
    assert chunk_python(CODE) is None


def test_code_is_never_executed(tmp_path):
    target = tmp_path / "executed"
    code = f"open({str(target)!r}, 'w')\n\n@open({str(target)!r}, 'w')\ndef f(): pass\n"
    assert chunk_python(code)
    assert not target.exists()


def test_only_python_files_are_parsed():
    assert all(c.symbol is None for c in process_file("a.md", CODE.encode()).chunks)


@pytest.mark.usefixtures("qdrant", "fast_embeddings")
class TestEndpoints:
    def test_symbol_reaches_chunks_search_prompt_and_citation(
        self, api, alice, workspace_id, index, fake_model
    ):
        document = upload(api, alice, workspace_id, "user.py", CODE.encode()).json()
        index()
        symbols = [c["symbol"] for c in list_chunks(api, alice, document).json()]
        assert symbols == [None, "load", None, "User", "main"]

        found = ask(api, alice, workspace_id, "greet", method="keyword").json()
        [result] = found["results"]
        assert (result["symbol"], result["start_line"]) == ("User", 14)

        fake_model.result = reply("It says hi.", 'return "hi"')
        body = chat(api, alice, workspace_id, "What does greet do?").json()
        [citation] = body["citations"]
        assert citation["symbol"] == "User"
        assert (citation["start_line"], citation["end_line"]) == (18, 18)
        sent = {p.get("symbol") for p in fake_model.prompts[0]["passages"]}
        assert "User" in sent

    def test_same_name_in_different_folders(self, api, db, alice, workspace_id):
        def upload_to(folder, data):
            return api.post(
                "/api/v1/documents/upload",
                params={"workspace_id": workspace_id, "folder": folder},
                files={"file": ("__init__.py", data)},
                headers=alice,
            )

        a = upload_to("app/models", b"a = 1").json()
        b = upload_to(r"\app\.\services" + "\\", b"b = 1").json()
        again = upload_to("app/models/", b"a = 2").json()

        assert a["file_name"] == "app/models/__init__.py"
        assert b["file_name"] == "app/services/__init__.py"
        assert again["id"] == a["id"] != b["id"]
        assert {c.content for c in db.query(Chunk)} == {"a = 2", "b = 1"}

        for bad in ("../secret", "a/../b", "x" * 250, "a\nb"):
            assert upload_to(bad, b"c = 1").status_code == 422
