import uuid

import pymupdf
import pytest

from app.core.config import settings
from app.models import Chunk, Document, DocumentVersion, User, Workspace
from app.services import document_service

URL = "/api/v1/documents"


@pytest.fixture
def workspace_id(api, alice):
    response = api.post("/api/v1/workspaces", json={"name": "Docs"}, headers=alice)
    return response.json()["id"]


def upload(api, user, workspace_id, name="notes.txt", data=b"hello", folder=""):
    return api.post(
        f"{URL}/upload",
        params={"workspace_id": workspace_id, "folder": folder},
        files={"file": (name, data)},
        headers=user,
    )


def list_documents(api, user, workspace_id):
    return api.get(URL, params={"workspace_id": workspace_id}, headers=user)


def list_chunks(api, user, document, **params):
    return api.get(f"{URL}/{document['id']}/chunks", params=params, headers=user)


def make_text(word, lines=200):
    return "".join(f"{word} line {n} is here.\n" for n in range(1, lines + 1)).encode()


def stored_files(storage_dir):
    return [path for path in storage_dir.rglob("*") if path.is_file()]


def test_upload_list_view_and_delete(api, alice, workspace_id, storage_dir):
    response = upload(api, alice, workspace_id)
    assert response.status_code == 201
    document = response.json()
    assert document["file_name"] == "notes.txt"
    assert document["file_type"] == "txt"
    [version] = document["versions"]
    assert version["version_number"] == 1
    assert version["status"] == "chunked"
    assert version["file_size"] == version["character_count"] == 5
    assert "storage_path" not in version

    [file] = stored_files(storage_dir)
    assert file.read_bytes() == b"hello"

    assert list_documents(api, alice, workspace_id).json() == [document]
    one = f"{URL}/{document['id']}"
    assert api.get(one, headers=alice).json() == document

    assert api.delete(one, headers=alice).status_code == 204
    assert api.get(one, headers=alice).status_code == 404
    assert stored_files(storage_dir) == []


def test_pdf_page_count(api, alice, workspace_id):
    with pymupdf.open() as pdf:
        for _ in range(2):
            pdf.new_page().insert_text((72, 72), "text")
        data = pdf.tobytes()

    [version] = upload(api, alice, workspace_id, "a.pdf", data).json()["versions"]
    assert version["text_page_count"] == 2


def test_same_name_with_new_content_adds_a_version(
    api, alice, workspace_id, storage_dir
):
    first = upload(api, alice, workspace_id, data=b"one").json()
    second = upload(api, alice, workspace_id, data=b"two").json()

    assert second["id"] == first["id"]
    assert [v["version_number"] for v in second["versions"]] == [2, 1]
    assert {f.read_bytes() for f in stored_files(storage_dir)} == {b"one", b"two"}

    api.delete(f"{URL}/{first['id']}", headers=alice)
    assert stored_files(storage_dir) == []  # every version's file is gone


def test_same_content_is_rejected_even_with_another_name(
    api, alice, workspace_id, storage_dir
):
    upload(api, alice, workspace_id, "a.txt")
    response = upload(api, alice, workspace_id, "b.txt")

    assert response.status_code == 409
    assert "a.txt" in response.json()["detail"]
    assert len(stored_files(storage_dir)) == 1


def test_older_content_can_be_uploaded_again(api, alice, workspace_id):
    for data in (b"one", b"two", b"one"):
        response = upload(api, alice, workspace_id, data=data)
        assert response.status_code == 201
    assert response.json()["versions"][0]["version_number"] == 3


@pytest.mark.parametrize(
    "name", ["../../notes.txt", r"..\..\notes.txt", "/etc/notes.txt", r"C:\notes.txt"]
)
def test_unsafe_file_name_cannot_choose_the_location(
    api, alice, workspace_id, storage_dir, name
):
    response = upload(api, alice, workspace_id, name)

    assert response.json()["file_name"] == "notes.txt"
    [file] = stored_files(storage_dir)
    assert file.parent == storage_dir / workspace_id
    assert uuid.UUID(file.name)  # our own ID, not the user's name


@pytest.mark.parametrize(
    ("name", "data", "expected"),
    [
        ("virus.exe", b"data", 415),
        ("empty.txt", b"", 422),
        ("fake.pdf", b"not a pdf", 422),
        ("x" * 252 + ".txt", b"data", 422),
        ("large.txt", b"x" * 101, 413),
    ],
)
def test_bad_uploads_leave_nothing_behind(
    api, db, alice, workspace_id, storage_dir, monkeypatch, name, data, expected
):
    monkeypatch.setattr(settings, "MAX_UPLOAD_BYTES", 100)

    assert upload(api, alice, workspace_id, name, data).status_code == expected
    assert db.query(Document).count() == 0
    assert stored_files(storage_dir) == []


def test_file_of_exactly_the_maximum_size_is_accepted(
    api, alice, workspace_id, monkeypatch
):
    monkeypatch.setattr(settings, "MAX_UPLOAD_BYTES", 100)
    assert upload(api, alice, workspace_id, data=b"x" * 100).status_code == 201


def test_failed_save_removes_the_file(
    api, db, alice, workspace_id, storage_dir, monkeypatch
):
    user_id = db.query(User).one().id
    file_existed = []

    def broken_commit():
        file_existed.append(len(stored_files(storage_dir)) == 1)
        raise RuntimeError("database failed")

    monkeypatch.setattr(db, "commit", broken_commit)
    with pytest.raises(RuntimeError):
        document_service.upload_document(
            db, uuid.UUID(workspace_id), user_id, "notes.txt", b"hello"
        )

    assert file_existed == [True]
    assert stored_files(storage_dir) == []


def test_other_users_cannot_reach_documents(
    api, alice, bob, workspace_id, storage_dir
):
    document = upload(api, alice, workspace_id).json()
    one = f"{URL}/{document['id']}"

    assert upload(api, bob, workspace_id, data=b"from bob").status_code == 404
    assert list_documents(api, bob, workspace_id).status_code == 404
    assert api.get(one, headers=bob).status_code == 404
    assert list_chunks(api, bob, document).status_code == 404
    assert api.delete(one, headers=bob).status_code == 404

    assert api.get(one, headers=alice).json() == document
    assert len(stored_files(storage_dir)) == 1


def test_deleting_a_workspace_deletes_only_its_documents(
    api, db, alice, workspace_id, storage_dir
):
    other = Workspace(name="Other", owner_id=db.query(User).one().id)
    db.add(other)
    db.commit()
    upload(api, alice, workspace_id)
    upload(api, alice, str(other.id), data=b"keep me")

    url = f"/api/v1/workspaces/{workspace_id}"
    assert api.delete(url, headers=alice).status_code == 204

    assert db.query(Document).count() == db.query(DocumentVersion).count() == 1
    assert [chunk.content for chunk in db.query(Chunk)] == ["keep me"]
    assert [f.read_bytes() for f in stored_files(storage_dir)] == [b"keep me"]


def test_every_endpoint_needs_a_token(api):
    one = f"{URL}/{uuid.uuid4()}"
    for method, path in [
        ("POST", f"{URL}/upload"), ("GET", URL), ("GET", one), ("DELETE", one),
        ("GET", f"{one}/chunks"),
    ]:
        assert api.request(method, path).status_code == 401


@pytest.mark.parametrize(("name", "kind"), [("a.md", "text"), ("a.py", "code")])
def test_chunks_point_to_the_right_lines(api, alice, workspace_id, name, kind):
    data = make_text("some")
    document = upload(api, alice, workspace_id, name, data).json()
    chunks = list_chunks(api, alice, document).json()

    assert len(chunks) > 1
    assert [chunk["chunk_index"] for chunk in chunks] == list(range(len(chunks)))
    lines = data.decode().split("\n")
    for chunk in chunks:
        assert chunk["chunk_type"] == kind
        assert chunk["page_number"] is None
        quoted = lines[chunk["start_line"] - 1 : chunk["end_line"]]
        assert chunk["content"] == "\n".join(quoted)


def test_pdf_chunks_have_pages_and_clean_text(api, alice, workspace_id):
    with pymupdf.open() as pdf:
        for text in ("First    page", "", "Third page"):
            pdf.new_page().insert_text((72, 72), text)
        data = pdf.tobytes()
    document = upload(api, alice, workspace_id, "a.pdf", data).json()

    chunks = list_chunks(api, alice, document).json()
    assert [(chunk["page_number"], chunk["content"]) for chunk in chunks] == [
        (1, "First page"),
        (3, "Third page"),
    ]
    assert all(chunk["start_line"] is None for chunk in chunks)


def test_new_version_replaces_the_old_chunks(api, db, alice, workspace_id):
    upload(api, alice, workspace_id, data=make_text("old"))
    document = upload(api, alice, workspace_id, data=b"new text").json()

    assert [c["content"] for c in list_chunks(api, alice, document).json()] == [
        "new text"
    ]
    assert db.query(Chunk).count() == 1


def test_failed_new_version_keeps_the_old_chunks(
    api, db, alice, workspace_id, storage_dir, monkeypatch
):
    document = upload(api, alice, workspace_id, data=b"old text").json()
    user_id = db.query(User).one().id

    def broken_commit():
        raise RuntimeError("database failed")

    with monkeypatch.context() as patch:
        patch.setattr(db, "commit", broken_commit)
        with pytest.raises(RuntimeError):
            document_service.upload_document(
                db, uuid.UUID(workspace_id), user_id, "notes.txt", b"new text"
            )

    assert [c["content"] for c in list_chunks(api, alice, document).json()] == [
        "old text"
    ]
    assert [f.read_bytes() for f in stored_files(storage_dir)] == [b"old text"]


def test_chunks_are_returned_in_pages(api, alice, workspace_id):
    data = make_text("some", 400)
    document = upload(api, alice, workspace_id, data=data).json()
    everything = list_chunks(api, alice, document).json()

    assert list_chunks(api, alice, document, limit=2).json() == everything[:2]
    page_two = list_chunks(api, alice, document, limit=2, offset=2).json()
    assert page_two == everything[2:4] != []
    assert list_chunks(api, alice, document, limit=201).status_code == 422


def test_deleting_a_document_deletes_its_chunks(api, db, alice, workspace_id):
    document = upload(api, alice, workspace_id).json()
    assert db.query(Chunk).count() == 1
    api.delete(f"{URL}/{document['id']}", headers=alice)
    assert db.query(Chunk).count() == 0


def test_file_with_only_invisible_characters_is_rejected(api, alice, workspace_id):
    data = "\u200b\u200b".encode()
    assert upload(api, alice, workspace_id, data=data).status_code == 422
