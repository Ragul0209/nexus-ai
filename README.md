# NEXUS AI

Enterprise Knowledge & Engineering Intelligence Platform: upload technical
documents and source code, ask questions, and get answers with citations.

**Status:** early development. The FastAPI backend, the PostgreSQL connection,
registration, login, private workspaces, document upload, text extraction,
chunking, background indexing in Qdrant and search by meaning,
by keywords or both, and reranking work. Answers are written by a language model on this
computer (Ollama) or by Google Gemini.
See [NEXUS_AI_PROJECT_BLUEPRINT.md](NEXUS_AI_PROJECT_BLUEPRINT.md) for the plan.

## Run the backend (Windows PowerShell)

Requires Python 3.13, Docker Desktop, and PostgreSQL with two databases owned by
the app's user: `nexus_ai`, and `nexus_ai_test` for the tests.

Open Docker Desktop, then start Qdrant (the vector database) from the project root:

```powershell
docker compose up -d     # start
docker compose stop      # stop; the vectors are kept
```

`docker compose down -v` also deletes all vectors. Qdrant's own page is
http://localhost:6333/dashboard

Then start the backend:

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # first time only; then set your password and JWT key in .env
python -m alembic upgrade head   # create or update the tables
uvicorn app.main:app --reload
```

The first use downloads the embedding model (about 130 MB) and, for the
`reranked` search method, a reranking model (about 90 MB) from Hugging Face.
After that they work offline.

API documentation: http://localhost:8000/docs

| Endpoint | Meaning |
|---|---|
| `/health` | The process is running |
| `/db-health` | The database is reachable (503 if not) |
| `POST /api/v1/auth/register` | Create an account |
| `POST /api/v1/auth/login` | Get a token (put the email in the `username` field) |
| `GET /api/v1/auth/me` | The logged-in user (needs a token) |
| `POST`, `GET /api/v1/workspaces` | Create a workspace, or list your own |
| `GET`, `DELETE /api/v1/workspaces/{id}` | View or delete one of your own |
| `POST /api/v1/documents/upload?workspace_id=...` | Upload a PDF, DOCX, TXT, MD or PY file (max 20 MB). For code projects, add `&folder=app/services` |
| `GET /api/v1/documents?workspace_id=...` | List a workspace's documents |
| `GET`, `DELETE /api/v1/documents/{id}` | View or delete a document |
| `GET /api/v1/documents/{id}/chunks` | The searchable pieces of a document |
| `POST /api/v1/documents/{id}/reindex` | Index a document again, for example after it failed |
| `POST /api/v1/search` | Find passages. `method` is `hybrid` (default), `dense` (by meaning), `keyword`, or `reranked` (hybrid plus a slower second model) |
| `POST /api/v1/chat` | Answer a question from the documents, with checked citations |
| `POST /api/v1/engineering/debug` | Investigate an error message or traceback using the workspace's files |

`/chat` and `/engineering/debug` use [Ollama](https://ollama.com/download) by default, so your
text stays on this computer. Install it, then download the model once:

```powershell
ollama pull qwen3.5:4b
```

With `LLM_PROVIDER=gemini` and a `GEMINI_API_KEY` in `.env`, they instead
**send the question or error and the best passages (up to 10) to Google**. On Google's free tier
people may read them, so never use private documents with it. The app never
switches from Ollama to Gemini by itself.

Python files are split into functions, classes and methods, and search results
and citations name them. The code is only read, never run. A file with a syntax
error is split like ordinary text.

An upload is answered immediately and indexed in the background. The status of
its newest version goes from `chunked` (waiting) to `indexing` to `indexed`, or
to `failed`. Run only one server process, because each one starts an indexer.

## Change the database schema

Edit the models, then generate a migration, **review the file**, and apply it:

```powershell
python -m alembic revision --autogenerate -m "describe the change"
python -m alembic upgrade head
```

## Run the tests

The tests rebuild the tables in `nexus_ai_test` on every run, so never keep data there.
The same goes for the `nexus_knowledge_test` collection in Qdrant.

From `backend/`, with the virtual environment active, and PostgreSQL and Qdrant running:

```powershell
python -m pytest
```
