"""The language model is always replaced by a fake here."""

import json
from types import SimpleNamespace

import pytest
from sqlalchemy import delete, func, select

from app.llm import generator
from app.llm.generator import GeneratedAnswer, GeneratedQuestion, LanguageModelError
from app.models import Conversation, Message, Workspace
from app.services import conversation_service
from app.services.chat_service import NOT_ENOUGH_INFORMATION
from tests.test_chat import fast_reranker  # noqa: F401  (fixture)
from tests.test_documents import upload, workspace_id  # noqa: F401  (fixture)
from tests.test_search import fast_embeddings  # noqa: F401  (fixture)

URL = "/api/v1/conversations"

pytestmark = pytest.mark.usefixtures("qdrant", "fast_embeddings", "fast_reranker")


@pytest.fixture
def model(monkeypatch):
    fake = SimpleNamespace(
        rewrite_prompts=[],
        answer_prompts=[],
        rewritten="What does a cat eat?",
        answer="An animal.",
        meanwhile=lambda: None,  # happens while the model is thinking
    )

    def generate(instructions, prompt, form):
        if form is GeneratedQuestion:
            fake.rewrite_prompts.append(json.loads(prompt))
            return GeneratedQuestion(question=fake.rewritten)
        fake.answer_prompts.append(json.loads(prompt))
        fake.meanwhile()
        if isinstance(fake.answer, Exception):
            raise fake.answer
        return GeneratedAnswer(
            answered=True, quotes=["cat is an animal"], answer=fake.answer
        )

    monkeypatch.setattr(generator, "generate", generate)
    return fake


@pytest.fixture
def ask(api, alice, workspace_id):
    """Ask as Alice, about a document that says what a cat is."""
    upload(api, alice, workspace_id, "pets.md", b"A cat is an animal.")

    def send(question="What is a cat?", conversation_id=None, user=alice):
        body = {
            "workspace_id": workspace_id,
            "question": question,
            "conversation_id": conversation_id,
        }
        return api.post("/api/v1/chat", json=body, headers=user)

    return send


def list_all(api, user, workspace_id, **params):
    params["workspace_id"] = workspace_id
    return api.get(URL, params=params, headers=user)


def test_question_and_answer_are_saved(api, alice, workspace_id, model, ask):
    body = ask("  What is\n a cat? ").json()

    [listed] = list_all(api, alice, workspace_id).json()
    assert listed["id"] == body["conversation_id"]
    assert listed["title"] == "What is a cat?"

    saved = api.get(f"{URL}/{listed['id']}", headers=alice).json()
    question, answer = saved["messages"]
    assert (question["role"], question["content"]) == ("user", "What is\n a cat?")
    assert (question["answered"], question["citations"]) == (None, [])
    assert (answer["role"], answer["content"]) == ("assistant", "An animal.")
    assert answer["answered"] is True
    assert answer["citations"] == body["citations"]
    assert model.rewrite_prompts == []  # the first question needs no rewriting


def test_follow_up_is_understood_from_the_history(api, alice, model, ask):
    first = ask().json()["conversation_id"]
    body = ask("What does it eat?", first).json()

    assert body["conversation_id"] == first
    assert body["standalone_question"] == "What does a cat eat?"
    assert model.rewrite_prompts == [
        {
            "earlier": [{"question": "What is a cat?", "answer": "An animal."}],
            "question": "What does it eat?",
        }
    ]
    # The answer comes from the documents; the model does not see old answers.
    assert set(model.answer_prompts[1]) == {"question", "passages"}
    assert model.answer_prompts[1]["question"] == "What does a cat eat?"

    messages = api.get(f"{URL}/{first}", headers=alice).json()["messages"]
    assert [m["role"] for m in messages] == ["user", "assistant"] * 2
    assert messages[2]["content"] == "What does it eat?"  # as it was typed
    assert messages[3]["standalone_question"] == "What does a cat eat?"

    ask("And where does it live?", first)
    earlier = model.rewrite_prompts[1]["earlier"]
    assert [turn["question"] for turn in earlier] == [
        "What is a cat?",
        "What does a cat eat?",  # not "it"
    ]


@pytest.mark.parametrize("rewritten", ["Is a dog a cat?", "  ", "x" * 1001])
def test_unusable_or_unchanged_rewriting_keeps_the_question(model, ask, rewritten):
    first = ask().json()["conversation_id"]
    model.rewritten = rewritten
    body = ask("Is a dog a cat?", first).json()
    assert body["standalone_question"] is None
    assert model.answer_prompts[-1]["question"] == "Is a dog a cat?"


def test_only_recent_and_short_history_is_sent(model, ask):
    model.answer = "long " * 500
    first = ask("Cat 0?").json()["conversation_id"]
    for number in range(1, 6):
        model.rewritten = f"Cat {number}?"
        ask(f"Cat {number}?", first)
    earlier = model.rewrite_prompts[-1]["earlier"]
    assert [turn["question"] for turn in earlier] == [
        "Cat 2?", "Cat 3?", "Cat 4?",
    ]
    limit = conversation_service.HISTORY_ANSWER_CHARACTERS
    assert all(len(turn["answer"]) == limit for turn in earlier)


def test_refusals_are_saved_too(api, alice, model, ask):
    model.answer = " "
    first = ask().json()["conversation_id"]
    answer = api.get(f"{URL}/{first}", headers=alice).json()["messages"][1]
    assert (answer["answered"], answer["content"]) == (False, NOT_ENOUGH_INFORMATION)


def test_nothing_is_saved_if_the_model_fails(api, alice, workspace_id, model, ask):
    model.answer = LanguageModelError("Something is wrong")
    assert ask().status_code == 503
    assert list_all(api, alice, workspace_id).json() == []

    model.answer = "Fine"
    first = ask().json()["conversation_id"]
    model.answer = LanguageModelError("Something is wrong")
    assert ask("And now?", first).status_code == 503
    assert len(api.get(f"{URL}/{first}", headers=alice).json()["messages"]) == 2


def test_other_users_get_404(api, alice, bob, workspace_id, model, ask):
    first = ask().json()["conversation_id"]
    path = f"{URL}/{first}"
    assert list_all(api, bob, workspace_id).status_code == 404
    assert api.get(path, headers=bob).status_code == 404
    assert api.patch(path, json={"title": "Mine"}, headers=bob).status_code == 404
    assert api.delete(path, headers=bob).status_code == 404
    assert api.get(path).status_code == 401

    # Bob cannot use Alice's conversation in his own workspace either.
    bobs = api.post("/api/v1/workspaces", json={"name": "Bob"}, headers=bob).json()
    body = {"workspace_id": bobs["id"], "question": "?", "conversation_id": first}
    assert api.post("/api/v1/chat", json=body, headers=bob).status_code == 404
    assert api.get(path, headers=alice).json()["title"] == "What is a cat?"


def test_conversation_belongs_to_one_workspace(api, alice, workspace_id, model, ask):
    first = ask().json()["conversation_id"]
    other = api.post("/api/v1/workspaces", json={"name": "Other"}, headers=alice)
    other_id = other.json()["id"]
    body = {"workspace_id": other_id, "question": "?", "conversation_id": first}
    assert api.post("/api/v1/chat", json=body, headers=alice).status_code == 404
    assert list_all(api, alice, other_id).json() == []


def test_deleted_while_the_model_is_thinking(db, workspace_id, model, ask):
    first = ask().json()["conversation_id"]

    def delete_conversation():
        db.execute(delete(Conversation))
        db.commit()

    model.meanwhile = delete_conversation
    assert ask("And now?", first).status_code == 404

    def delete_workspace():
        db.execute(delete(Workspace))
        db.commit()

    model.meanwhile = delete_workspace
    assert ask().status_code == 404
    assert db.scalar(select(func.count()).select_from(Message)) == 0


def test_rename_and_delete(api, db, alice, model, ask):
    path = f"{URL}/{ask().json()['conversation_id']}"
    response = api.patch(path, json={"title": " Cats "}, headers=alice)
    assert (response.status_code, response.json()["title"]) == (200, "Cats")
    assert api.patch(path, json={"title": "  "}, headers=alice).status_code == 422

    assert api.delete(path, headers=alice).status_code == 204
    assert api.get(path, headers=alice).status_code == 404
    assert db.scalar(select(func.count()).select_from(Message)) == 0


def test_conversation_survives_a_deleted_document(
    api, alice, workspace_id, model, ask
):
    body = ask().json()
    document_id = body["citations"][0]["document_id"]
    api.delete(f"/api/v1/documents/{document_id}", headers=alice)
    saved = api.get(f"{URL}/{body['conversation_id']}", headers=alice).json()
    assert saved["messages"][1]["citations"] == body["citations"]


def test_long_questions_get_a_short_title(api, alice, workspace_id, model, ask):
    ask("word " * 100)
    [listed] = list_all(api, alice, workspace_id).json()
    assert len(listed["title"]) <= conversation_service.TITLE_CHARACTERS
    assert listed["title"].endswith("word…")


def test_list_can_be_read_in_parts(api, alice, workspace_id, model, ask):
    ids = {ask(f"Question {n}?").json()["conversation_id"] for n in range(3)}
    first = list_all(api, alice, workspace_id, limit=2).json()
    rest = list_all(api, alice, workspace_id, limit=2, offset=2).json()
    assert (len(first), len(rest)) == (2, 1)
    assert {item["id"] for item in first + rest} == ids
    assert list_all(api, alice, workspace_id, limit=0).status_code == 422
