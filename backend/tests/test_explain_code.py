"""The language model is always replaced by a fake here. Qdrant is not needed."""

import json
from types import SimpleNamespace

import pytest

from app.code_intelligence.outline import NotPythonError, PythonFile, Reference
from app.core.config import settings
from app.llm import generator
from app.llm.generator import GeneratedExplanation, GeneratedStep, LanguageModelError
from app.services import explain_service
from tests.test_documents import upload, workspace_id  # noqa: F401  (fixture)

URL = "/api/v1/engineering/explain-code"

SHOP = '''\
import json
from app.prices import load_prices as load
from app import mail

LIMIT = 3


def check(count):
    return count <= LIMIT


class Order(Base, table="orders"):
    """One order."""

    @property
    def total(self) -> int:
        return self._sum

    @total.setter
    def total(self, value):
        self._sum = value

    @staticmethod
    async def send(address: str, *, text="Hi") -> None:
        mail.send(address, text)

    def finish(self, items):
        if not check(len(items)):
            raise ValueError("too many")
        self.total = load("a.json")
        print(self.total)
        self.send("x")
        print(self.total)
'''
PRICES = "def load_prices(path):\n    return 7\n"
MAIL = "def send(address, text):\n    connect()\n\n\ndef connect():\n    pass\n"


def test_outline_has_signatures_and_lines():
    symbols = PythonFile(SHOP).symbols
    assert [(s.name, s.kind, s.start_line, s.end_line) for s in symbols] == [
        ("check", "function", 8, 9),
        ("Order", "class", 12, 33),
        ("Order.total", "method", 15, 17),
        ("Order.total", "method", 19, 21),
        ("Order.send", "method", 23, 25),
        ("Order.finish", "method", 27, 33),
    ]
    assert symbols[1].signature == "class Order(Base, table='orders')"
    assert symbols[1].docstring == "One order."
    assert symbols[4].signature == "async def send(address: str, *, text='Hi') -> None"


def test_definitions_inside_if_and_try_are_found_but_not_inside_functions():
    text = (
        "try:\n    import x\nexcept ImportError:\n    def a(): pass\n"
        "if x:\n    class B:\n        def c(self):\n            def hidden(): pass\n"
    )
    assert [s.name for s in PythonFile(text).symbols] == ["a", "B", "B.c"]


def test_references_follow_imports_and_self():
    file = PythonFile(SHOP)
    [finish] = file.find("Order.finish")
    assert file.references(finish) == [
        Reference(None, "check"),
        Reference(None, "Order.total"),
        Reference("app/prices", "load_prices"),
        Reference(None, "Order.send"),
    ]
    [send] = file.find("Order.send")
    # "mail" could be a function in app.py or the file app/mail.py. Try both.
    assert set(file.references(send)) == {
        Reference("app", "mail"),
        Reference("app/mail", "send"),
    }


def test_a_parameter_hides_a_function():
    file = PythonFile("def f(): pass\n\ndef g(f):\n    return f()\n")
    assert file.references(file.find("g")[0]) == []


@pytest.mark.parametrize("text", ["def broken(:", "a\x00b", "(" * 100_000])
def test_invalid_python(text):
    with pytest.raises(NotPythonError):
        PythonFile(text)


@pytest.fixture
def model(monkeypatch):
    fake = SimpleNamespace(
        prompts=[],
        result=GeneratedExplanation(summary=" Finishes. ", steps=[], result="Nothing."),
    )

    def generate(instructions, prompt, form):
        assert form is GeneratedExplanation
        fake.prompts.append(json.loads(prompt))
        if isinstance(fake.result, Exception):
            raise fake.result
        return fake.result

    monkeypatch.setattr(generator, "generate", generate)
    return fake


@pytest.fixture
def shop(api, alice, workspace_id):
    def send(name, text):
        response = upload(api, alice, workspace_id, name, text.encode(), folder="app")
        assert response.status_code == 201
        return response.json()["id"]

    send("prices.py", PRICES)
    send("mail.py", MAIL)
    return send("shop.py", SHOP)


def explain(api, user, document_id, symbol):
    body = {"document_id": document_id, "symbol": symbol}
    return api.post(URL, json=body, headers=user)


def test_explanation_with_exact_lines(api, alice, shop, model):
    def step(quote, explanation="Something happens."):
        return GeneratedStep(quote=quote, explanation=explanation)

    model.result.steps = [
        step("if not check(len(items)):"),
        step("print(self.total)"),
        step('self.send("x")'),
        step("print(self.total)"),  # the same line again, further down
        step("delete_everything()"),  # invented
        step("raise ValueError", "  "),  # says nothing
    ]
    body = explain(api, alice, shop, "Order.finish").json()

    assert (body["file_name"], body["start_line"], body["end_line"]) == (
        "app/shop.py", 27, 33,
    )
    assert body["symbol"]["signature"] == "def finish(self, items)"
    assert body["code"] == "\n".join(SHOP.split("\n")[26:33])
    assert (body["summary"], body["is_complete"]) == ("Finishes.", True)
    lines = [step["start_line"] for step in body["steps"]]
    assert lines == [28, 31, 32, 33, None]


def test_a_call_over_several_lines_is_found(api, alice, workspace_id, model):
    code = b"def f():\n    a = 1\n    return call(\n        a,\n        2,\n    )\n"
    document = upload(api, alice, workspace_id, "f.py", code).json()["id"]
    model.result.steps = [
        GeneratedStep(quote="return call(a, 2,)", explanation="Calls."),
        GeneratedStep(quote="return call(a, 3,)", explanation="Wrong number."),
    ]
    steps = explain(api, alice, document, "f").json()["steps"]
    assert [(s["start_line"], s["end_line"]) for s in steps] == [(3, 6), (None, None)]


def test_the_model_reads_the_code_that_is_used(api, alice, shop, model):
    body = explain(api, alice, shop, "Order.finish").json()
    used = [(item["file_name"], item["name"], item["start_line"]) for item in body["used"]]
    assert used == [
        ("app/shop.py", "check", 8),
        ("app/shop.py", "Order.total", 15),
        ("app/shop.py", "Order.total", 19),
        ("app/prices.py", "load_prices", 1),
        ("app/shop.py", "Order.send", 23),
    ]
    [prompt] = model.prompts
    assert prompt["used_code"][3]["text"] == PRICES.strip()


def test_a_property_and_its_setter_are_explained_together(api, alice, shop, model):
    body = explain(api, alice, shop, "Order.total").json()
    assert (body["start_line"], body["end_line"]) == (15, 21)


def test_unclear_imports_are_left_out(api, alice, workspace_id, model):
    ids = {}
    for folder in ("a", "b", "c"):
        code = f"def user():\n    return '{folder}'\n"
        upload(api, alice, workspace_id, "models.py", code.encode(), folder=folder)
        code = f"from .models import user\n\ndef show_{folder}():\n    return user()\n"
        response = upload(api, alice, workspace_id, "view.py", code.encode(), folder=folder)
        ids[folder] = response.json()["id"]
    # The file in the same folder is clear.
    body = explain(api, alice, ids["b"], "show_b").json()
    assert [item["file_name"] for item in body["used"]] == ["b/models.py"]

    code = b"from models import user\n\ndef guess():\n    return user()\n"
    other = upload(api, alice, workspace_id, "x.py", code, folder="d").json()["id"]
    assert explain(api, alice, other, "guess").json()["used"] == []


def test_very_long_code_is_cut_at_a_line(api, alice, workspace_id, model, monkeypatch):
    monkeypatch.setattr(explain_service, "MAX_CODE_TOKENS", 20)
    code = "def f():\n" + "    call(1, 2)\n" * 50
    document = upload(api, alice, workspace_id, "long.py", code.encode()).json()["id"]
    body = explain(api, alice, document, "f").json()
    assert body["is_complete"] is False
    assert body["code"] == code.strip()  # the user still sees everything
    shown = model.prompts[0]["code"]
    assert shown["is_complete"] is False
    assert 1 < len(shown["text"].split("\n")) < 10
    assert code.startswith(shown["text"] + "\n")


def test_symbols_endpoint(api, alice, bob, shop):
    path = f"/api/v1/documents/{shop}/symbols"
    names = [item["name"] for item in api.get(path, headers=alice).json()]
    assert names[:2] == ["check", "Order"]
    assert api.get(path, headers=bob).status_code == 404
    assert api.get(path).status_code == 401


def test_clear_errors(api, alice, bob, workspace_id, shop, model):
    assert explain(api, bob, shop, "check").status_code == 404
    assert explain(api, None, shop, "check").status_code == 401
    assert explain(api, alice, shop, "missing").status_code == 404
    assert explain(api, alice, shop, " ").status_code == 422

    text = upload(api, alice, workspace_id, "a.md", b"text").json()["id"]
    response = explain(api, alice, text, "x")
    assert (response.status_code, "Only Python" in response.text) == (422, True)

    broken = upload(api, alice, workspace_id, "b.py", b"def broken(:").json()["id"]
    response = explain(api, alice, broken, "x")
    assert (response.status_code, "not valid Python" in response.text) == (422, True)
    assert model.prompts == []

    model.result = LanguageModelError("Something is wrong")
    assert explain(api, alice, shop, "check").status_code == 503
    model.result = GeneratedExplanation(summary=" ", steps=[], result="")
    assert explain(api, alice, shop, "check").status_code == 503


def test_the_newest_version_is_explained(api, alice, workspace_id, shop, model):
    code = b"def check(count):\n    return True\n"
    upload(api, alice, workspace_id, "shop.py", code, folder="app")
    assert explain(api, alice, shop, "check").json()["code"] == code.decode().strip()


def test_missing_file_on_disk(api, alice, shop, model):
    for path in settings.STORAGE_DIR.rglob("*"):
        if path.is_file():
            path.unlink()
    response = explain(api, alice, shop, "check")
    assert (response.status_code, "Upload it again" in response.text) == (422, True)
