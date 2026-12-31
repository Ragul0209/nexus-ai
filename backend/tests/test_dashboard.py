from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update

from app.models import Conversation, Document, DocumentVersion, RetrievalLog, User
from tests.test_documents import upload, workspace_id  # noqa: F401  (fixture)

URL = "/api/v1/dashboard"
START = datetime(2026, 1, 1, tzinfo=UTC)


def load(api, user):
    response = api.get(URL, headers=user)
    assert response.status_code == 200
    return response.json()


def owner_id(db):
    return db.scalar(select(User.id).where(User.email == "alice@example.com"))


def add_search(db, workspace_id, query, minute):
    db.add(
        RetrievalLog(
            workspace_id=workspace_id,
            user_id=owner_id(db),
            query=query,
            retrieval_method="keyword",
            retrieved_chunk_ids=[],
            latency_ms=1,
            created_at=START + timedelta(minutes=minute),
        )
    )
    db.commit()


def test_new_user_has_nothing(api, alice):
    assert load(api, alice) == {
        "workspaces": 0,
        "documents": 0,
        "indexed": 0,
        "waiting": 0,
        "failed": 0,
        "recent_conversations": [],
        "recent_activity": [],
    }


def test_each_document_is_counted_once(api, db, alice, workspace_id):
    for name in ("a.txt", "b.txt", "c.txt", "d.txt"):
        assert upload(api, alice, workspace_id, name, name.encode()).status_code == 201
    upload(api, alice, workspace_id, "a.txt", b"new content")  # a second version
    statuses = {"b.txt": "indexed", "c.txt": "failed", "d.txt": "indexing"}
    for name, status in statuses.items():
        document = select(Document.id).where(Document.file_name == name)
        db.execute(
            update(DocumentVersion)
            .where(DocumentVersion.document_id.in_(document))
            .values(status=status)
        )

    numbers = load(api, alice)
    assert numbers["workspaces"] == 1
    assert numbers["documents"] == 4
    assert (numbers["indexed"], numbers["waiting"], numbers["failed"]) == (1, 2, 1)


def test_activity_mixes_uploads_and_searches(api, db, alice, workspace_id):
    document = upload(api, alice, workspace_id, "a.txt").json()
    db.execute(update(DocumentVersion).values(created_at=START + timedelta(minutes=5)))
    for minute in (1, 2, 3, 4, 6, 7, 8, 9):
        add_search(db, workspace_id, f"q{minute}", minute)

    activity = load(api, alice)["recent_activity"]
    texts = [item["text"] for item in activity]
    assert texts == ["q9", "q8", "q7", "q6", "a.txt", "q4", "q3", "q2"]
    assert activity[4]["kind"] == "upload"
    assert activity[4]["document_id"] == document["id"]
    assert (activity[0]["kind"], activity[0]["document_id"]) == ("search", None)
    assert activity[0]["workspace_id"] == workspace_id


def test_last_used_conversations_come_first(api, db, alice, workspace_id):
    for number in range(7):
        db.add(
            Conversation(
                workspace_id=workspace_id,
                user_id=owner_id(db),
                title=f"c{number}",
                updated_at=START + timedelta(minutes=number),
            )
        )
    db.commit()
    recent = load(api, alice)["recent_conversations"]
    assert [item["title"] for item in recent] == ["c6", "c5", "c4", "c3", "c2"]
    assert recent[0]["workspace_name"]


def test_other_users_see_none_of_it(api, db, alice, bob, workspace_id):
    upload(api, alice, workspace_id, "a.txt")
    add_search(db, workspace_id, "secret", 1)
    user_id = owner_id(db)
    db.add(Conversation(workspace_id=workspace_id, user_id=user_id, title="secret"))
    db.commit()

    mine, theirs = load(api, alice), load(api, bob)
    assert len(mine["recent_activity"]) == 2 and len(mine["recent_conversations"]) == 1
    assert not any(theirs.values())  # only zeros and empty lists


def test_needs_a_login(api):
    assert api.get(URL).status_code == 401
