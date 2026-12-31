"""One user's way through the whole application, from registration to deletion.

Everything is real (PostgreSQL, Qdrant, both search models, stored files) except
the language model, because its words are different every time.
"""

import uuid
from contextlib import nullcontext

import numpy as np
import pytest
from sqlalchemy import func, select

from app.llm import generator
from app.llm.generator import (
    GeneratedAnswer,
    GeneratedCause,
    GeneratedDiagnosis,
    GeneratedExplanation,
    GeneratedQuestion,
    GeneratedStep,
)
from app.models import (
    Chunk,
    Conversation,
    Document,
    DocumentVersion,
    Message,
    RetrievalLog,
    VectorDeletion,
    Workspace,
)
from app.retrieval.embeddings import VECTOR_SIZE
from app.retrieval.vector_store import search_vectors
from app.services import indexing_service

API = "/api/v1"
TOKENS = b'''"""Login tokens."""

LIFETIME_MINUTES = 60


def create_token(user):
    """Sign a token that is valid for one hour."""
    return sign(user.id, LIFETIME_MINUTES)
'''
GUIDE = b"# Backups\n\nThe database is saved every night at two o'clock.\n"
TRACEBACK = '''Traceback (most recent call last):
  File "/srv/shop/app/tokens.py", line 8, in create_token
    return sign(user.id, LIFETIME_MINUTES)
AttributeError: 'NoneType' object has no attribute 'id'
'''
CODE_LINE = "return sign(user.id, LIFETIME_MINUTES)"


@pytest.fixture
def model(monkeypatch):
    """Fills in each form as a good model would."""
    forms = {
        GeneratedAnswer: GeneratedAnswer(
            answered=True, quotes=["LIFETIME_MINUTES = 60"], answer="60 minutes."
        ),
        GeneratedQuestion: GeneratedQuestion(question="Which function makes the token?"),
        GeneratedDiagnosis: GeneratedDiagnosis(
            related=True,
            explanation="The user is missing.",
            possible_causes=[
                GeneratedCause(quotes=["this is nowhere"], cause="A guess"),
                GeneratedCause(quotes=[CODE_LINE], cause="user is None"),
            ],
            steps=["Check the caller"],
            missing_information=[],
        ),
        GeneratedExplanation: GeneratedExplanation(
            summary="Makes a token.",
            steps=[GeneratedStep(quote=CODE_LINE, explanation="Signs it")],
            result="The token.",
        ),
    }
    monkeypatch.setattr(generator, "generate", lambda _, prompt, form: forms[form])


@pytest.mark.usefixtures("qdrant", "model")
def test_from_registration_to_deletion(api, db, storage_dir):
    # 1. Register and log in, with the real password check.
    account = {"username": "Ada", "email": "ada@example.com", "password": "correct horse"}
    assert api.post(f"{API}/auth/register", json=account).status_code == 201
    login = {"username": "ADA@example.com", "password": account["password"]}
    token = api.post(f"{API}/auth/login", data=login).json()["access_token"]
    user = {"Authorization": f"Bearer {token}"}

    def get(path, **params):
        response = api.get(f"{API}{path}", params=params, headers=user)
        assert response.status_code == 200, response.text
        return response.json()

    def post(path, body):
        response = api.post(f"{API}{path}", json=body, headers=user)
        assert response.status_code in (200, 201), response.text
        return response.json()

    def upload(name, data, folder=""):
        response = api.post(
            f"{API}/documents/upload",
            params={"workspace_id": workspace, "folder": folder},
            files={"file": (name, data)},
            headers=user,
        )
        assert response.status_code == 201, response.text
        return response.json()["id"]

    def index():
        indexing_service.process_waiting(lambda: nullcontext(db))

    # 2. Fill a workspace and index it.
    workspace = post("/workspaces", {"name": "Shop"})["id"]
    tokens = upload("tokens.py", TOKENS, "shop/app")
    upload("guide.md", GUIDE)
    index()
    numbers = get("/dashboard")
    assert (numbers["documents"], numbers["indexed"]) == (2, 2)

    # 3. Every search method finds the right file.
    for method in ("dense", "keyword", "hybrid", "reranked"):
        question = "When is the database saved?"
        body = {"workspace_id": workspace, "question": question, "method": method}
        assert post("/search", body)["results"][0]["file_name"] == "guide.md", method
    assert len(get("/search/history", workspace_id=workspace)) == 4

    # 4. Ask, and follow the citation to its place in the file.
    first = {"workspace_id": workspace, "question": "How long is a login token valid?"}
    answer = post("/chat", first)
    [citation] = answer["citations"]
    assert (citation["file_name"], citation["start_line"]) == ("shop/app/tokens.py", 3)
    chunks = {chunk["id"]: chunk for chunk in get(f"/documents/{tokens}/chunks")}
    assert citation["quote"] in chunks[citation["chunk_id"]]["content"]
    assert TOKENS.decode().splitlines()[2] == citation["quote"]

    # 5. A follow-up question continues the same conversation.
    conversation = answer["conversation_id"]
    second = {"question": "Which function makes it?", "conversation_id": conversation}
    post("/chat", first | second)
    messages = get(f"/conversations/{conversation}")["messages"]
    assert [item["role"] for item in messages] == ["user", "assistant"] * 2
    assert messages[3]["standalone_question"] == "Which function makes the token?"

    # 6. The engineering tools find the same place.
    diagnosis = post(
        "/engineering/debug", {"workspace_id": workspace, "problem": TRACEBACK}
    )
    [place] = diagnosis["locations"]
    assert (place["file_name"], place["line"]) == ("shop/app/tokens.py", 8)
    causes = [(c["cause"], c["supported"]) for c in diagnosis["possible_causes"]]
    assert causes == [("user is None", True), ("A guess", False)]
    assert [symbol["name"] for symbol in get(f"/documents/{tokens}/symbols")] == [
        "create_token"
    ]
    explained = post(
        "/engineering/explain-code", {"document_id": tokens, "symbol": "create_token"}
    )
    assert explained["steps"][0]["start_line"] == 8

    # 7. A new version replaces the text, but the old answer keeps its quote.
    assert upload("tokens.py", TOKENS.replace(b"60", b"15"), "shop/app") == tokens
    index()
    body = {"workspace_id": workspace, "question": "LIFETIME_MINUTES", "limit": 20}
    found = "\n".join(item["content"] for item in post("/search", body)["results"])
    assert "LIFETIME_MINUTES = 15" in found and "= 60" not in found
    old = get(f"/conversations/{conversation}")["messages"][1]["citations"]
    assert old[0]["quote"] == "LIFETIME_MINUTES = 60"

    # 8. After deleting the workspace, nothing is left anywhere.
    question = np.ones(VECTOR_SIZE, dtype=np.float32)
    assert search_vectors(uuid.UUID(workspace), question, 10)
    deleted = api.delete(f"{API}/workspaces/{workspace}", headers=user)
    assert deleted.status_code == 204
    index()
    assert not search_vectors(uuid.UUID(workspace), question, 10)
    assert not [path for path in storage_dir.rglob("*") if path.is_file()]
    for table in (
        Workspace, Document, DocumentVersion, Chunk, Conversation, Message,
        RetrievalLog, VectorDeletion,
    ):
        assert db.scalar(select(func.count()).select_from(table)) == 0, table
