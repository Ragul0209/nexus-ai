import json

import pytest

from app.code_intelligence.traceback_parser import parse_error
from app.llm import generator
from app.llm.generator import GeneratedCause, GeneratedDiagnosis, LanguageModelError
from app.retrieval import vector_store
from app.services import debug_service
from app.services.debug_service import make_query
from tests.test_chat import fast_reranker  # noqa: F401  (fixture)
from tests.test_documents import workspace_id  # noqa: F401  (fixture)
from tests.test_search import fast_embeddings  # noqa: F401  (fixture)

URL = "/api/v1/engineering/debug"
CODE = """\
PRICES = {"apple": 3}


def price_of(name):
    return PRICES[name]


def total(names):
    return sum(price_of(name) for name in names)
"""
TRACEBACK = """\
It fails since yesterday.
Traceback (most recent call last):
  File "C:\\shop\\main.py", line 3, in <module>
    total(["pear"])
  File "C:\\shop\\app\\orders.py", line 9, in total
    return sum(price_of(name) for name in names)
           ~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\\Python313\\Lib\\site-packages\\tool\\orders.py", line 5, in wrap
    return function()
  File "C:\\shop\\app\\orders.py", line 5, in price_of
    return PRICES[name]
           ~~~~~~^^^^^^
KeyError: 'pear'
"""


def test_traceback_is_understood():
    error = parse_error(TRACEBACK.replace("\n", "\r\n"))
    assert (error.error_type, error.message) == ("KeyError", "'pear'")
    assert error.description == "It fails since yesterday."
    assert [(f.path, f.line, f.function) for f in error.frames][1:] == [
        ("C:/shop/app/orders.py", 9, "total"),
        ("C:/Python313/Lib/site-packages/tool/orders.py", 5, "wrap"),
        ("C:/shop/app/orders.py", 5, "price_of"),
    ]
    assert error.frames[-1].code == "return PRICES[name]"
    assert [f.is_library for f in error.frames] == [False, False, True, False]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("sqlalchemy.exc.OperationalError: no server", ("sqlalchemy.exc.OperationalError", "no server")),
        ("12:01 ERROR ValueError: bad input\nmore", ("ValueError", "bad input")),
        ("I get a TypeError when I save", ("TypeError", None)),
        ("The page stays empty", (None, None)),
        ('  File "a.py", line 1\n    x = (\n        ^\nSyntaxError: \'(\' was never closed', ("SyntaxError", "'(' was never closed")),
        ('File "a.py", line 1, in f\nAssertionError', ("AssertionError", None)),
        ('File "a.py", line 1, in f\nKeyError: 1\n\nDuring handling of the above exception, another exception occurred:\n\nFile "b.py", line 2, in g\nValueError: 2', ("ValueError", "2")),
        ('File "a.py", line 1, in f', (None, None)),
    ],
)
def test_other_kinds_of_errors(text, expected):
    error = parse_error(text)
    assert (error.error_type, error.message) == expected


def test_search_uses_the_error_and_not_the_whole_traceback():
    query = make_query(parse_error(TRACEBACK), TRACEBACK)
    assert query == (
        "It fails since yesterday. KeyError 'pear' return PRICES[name] "
        "<module> total price_of"
    )
    assert make_query(parse_error("Why so slow?"), "Why so slow?") == "Why so slow?"


@pytest.fixture
def fake_model(monkeypatch):
    fake = {
        "prompts": [],
        "result": GeneratedDiagnosis(
            related=True,
            explanation="The key does not exist.",
            possible_causes=[
                GeneratedCause(cause="The network may be slow.", quotes=["invented line"]),
                GeneratedCause(cause="pear may be missing.", quotes=['PRICES = {"apple": 3}']),
            ],
            steps=["Print PRICES.", " "],
            missing_information=["The order"],
        ),
    }

    def generate(instructions, prompt, form):
        fake["prompts"].append(json.loads(prompt))
        return fake["result"]

    monkeypatch.setattr(generator, "generate", generate)
    return fake


def upload(api, user, workspace_id, code=CODE, name="orders.py", folder="app"):
    response = api.post(
        "/api/v1/documents/upload",
        params={"workspace_id": workspace_id, "folder": folder},
        files={"file": (name, code.encode())},
        headers=user,
    )
    assert response.status_code == 201


def debug(api, user, workspace_id, problem=TRACEBACK):
    body = {"workspace_id": workspace_id, "problem": problem}
    return api.post(URL, json=body, headers=user)


def places(response):
    return [(x["file_name"], x["line"], x["symbol"]) for x in response.json()["locations"]]


@pytest.mark.usefixtures("qdrant", "fast_embeddings", "fast_reranker", "fake_model")
class TestEndpoint:
    def test_facts_and_guesses_are_kept_apart(
        self, api, alice, workspace_id, fake_model
    ):
        upload(api, alice, workspace_id)
        response = debug(api, alice, workspace_id)
        body = response.json()

        assert response.status_code == 200
        assert (body["error_type"], body["error_message"]) == ("KeyError", "'pear'")
        # Closest to the error first, and not the library file of the same name.
        assert places(response) == [
            ("app/orders.py", 5, "price_of"),
            ("app/orders.py", 9, "total"),
        ]
        supported, guess = body["possible_causes"]
        assert supported["supported"] and "pear" in supported["cause"]
        [citation] = supported["citations"]
        assert (citation["file_name"], citation["start_line"]) == ("app/orders.py", 1)
        assert not guess["supported"] and guess["citations"] == []
        assert body["steps"] == ["Print PRICES."]
        assert body["missing_information"] == ["The order"]

        [prompt] = fake_model["prompts"]
        assert prompt["error_locations"][0] == {
            "file_name": "app/orders.py", "line": 5, "code": "return PRICES[name]",
        }
        assert prompt["passages"][0]["symbol"] == "price_of"

    def test_file_changed_after_the_error(self, api, alice, workspace_id):
        upload(api, alice, workspace_id, "# new line\n\n" + CODE)
        assert places(debug(api, alice, workspace_id))[0] == ("app/orders.py", 7, "price_of")

    def test_code_that_is_gone_is_not_reported(self, api, alice, workspace_id):
        upload(api, alice, workspace_id, CODE.replace("PRICES[name]", "PRICES.get(name)"))
        assert places(debug(api, alice, workspace_id)) == [("app/orders.py", 9, "total")]

    def test_the_most_exact_path_wins(self, api, alice, workspace_id):
        upload(api, alice, workspace_id, CODE + "x = 1\n", folder="")
        upload(api, alice, workspace_id)
        assert places(debug(api, alice, workspace_id))[0][0] == "app/orders.py"

    def test_similar_file_name_does_not_match(self, api, alice, workspace_id):
        upload(api, alice, workspace_id, name="ders.py", folder="")
        assert places(debug(api, alice, workspace_id)) == []

    def test_only_your_own_workspace_is_used(
        self, api, alice, bob, workspace_id, fake_model
    ):
        upload(api, alice, workspace_id)
        bobs = api.post("/api/v1/workspaces", json={"name": "Bob"}, headers=bob)
        response = debug(api, bob, bobs.json()["id"])
        assert places(response) == []
        assert response.json()["diagnosed"] is False
        assert fake_model["prompts"] == []  # nothing to read, so nothing asked
        assert debug(api, bob, workspace_id).status_code == 404

    def test_unrelated_files_give_facts_but_no_causes(
        self, api, alice, workspace_id, fake_model
    ):
        upload(api, alice, workspace_id)
        fake_model["result"] = fake_model["result"].model_copy(update={"related": False})
        body = debug(api, alice, workspace_id).json()
        assert body["diagnosed"] is False
        assert body["explanation"] == debug_service.NOTHING_FOUND
        assert body["possible_causes"] == body["steps"] == []
        assert body["error_type"] == "KeyError"

    def test_very_long_error_is_shortened(self, api, alice, workspace_id, fake_model):
        upload(api, alice, workspace_id)
        problem = "start " + "price_of " * 2000 + "ValueError: the end"
        assert debug(api, alice, workspace_id, problem).status_code == 200
        sent = fake_model["prompts"][0]["problem"]
        assert len(sent) < 3100
        assert sent.startswith("start") and sent.endswith("the end")

    def test_failures(self, api, alice, workspace_id, monkeypatch):
        upload(api, alice, workspace_id)
        assert debug(api, None, workspace_id).status_code == 401
        assert debug(api, alice, workspace_id, "  ").status_code == 422
        assert debug(api, alice, workspace_id, "x" * 20_001).status_code == 422

        def model_off(*args):
            raise LanguageModelError("Ollama is not running")

        monkeypatch.setattr(generator, "generate", model_off)
        response = debug(api, alice, workspace_id)
        assert (response.status_code, response.json()["detail"]) == (503, "Ollama is not running")

        def qdrant_off(*args):
            raise vector_store.VectorStoreError

        monkeypatch.setattr(vector_store, "search_vectors", qdrant_off)
        assert debug(api, alice, workspace_id).status_code == 503
