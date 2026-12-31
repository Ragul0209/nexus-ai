# NEXUS AI

Enterprise Knowledge & Engineering Intelligence Platform: upload technical
documents and source code, ask questions, and get answers with citations.

- **Search** by meaning (Qdrant), by words (BM25), both together, and with reranking.
- **Chat** whose sources are checked: a quote that is not in the documents is removed, and
  without evidence the answer is "not enough information".
- **Engineering tools**: investigate errors, explain Python code, analyse database schemas.
- **Measured quality**: a benchmark with 50 questions, see [below](#benchmark).
- **Private by default**: workspaces are closed to other users, and the language model
  runs on your own computer with Ollama. Google Gemini is optional.

Built with Python, FastAPI, PostgreSQL, Qdrant, Sentence Transformers, React and TypeScript.

| Read more | |
|---|---|
| [Architecture](docs/ARCHITECTURE.md) | The parts, diagrams, decisions, security and limits |
| [Demonstration](docs/DEMO.md) | A way through the application in 10 minutes |
| [Interview questions](docs/INTERVIEW.md) | 23 questions with answers |
| [Blueprint](NEXUS_AI_PROJECT_BLUEPRINT.md) | The original plan |

## Start everything with Docker

The quickest way to try the application. It needs [Docker Desktop](https://www.docker.com/products/docker-desktop/)
and [Ollama](https://ollama.com/download) with its model (`ollama pull qwen3.5:4b`).

```powershell
Copy-Item .env.example .env      # first time only; then fill in both values in .env
docker compose -f docker-compose.full.yml up -d --build
```

Then open http://localhost:3000. The first start takes several minutes, because Docker
downloads and builds everything. The first upload downloads the search models (about 220 MB).

```powershell
docker compose -f docker-compose.full.yml logs -f backend   # what the backend is doing
docker compose -f docker-compose.full.yml down              # stop; your data is kept
```

`down -v` also deletes the data. This setup has its own database, so accounts and documents
from development are not in it. Only this computer can open it. Before putting it on
the internet, read the limits in [Architecture](docs/ARCHITECTURE.md#limits).

The rest of this page is about development, without Docker for our own code.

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
| `GET`, `DELETE /api/v1/search/history?workspace_id=...` | List your searches in a workspace, newest first, or clear them |
| `POST /api/v1/chat` | Answer a question from the documents, with checked citations, and save both. Send the returned `conversation_id` with the next question to continue |
| `GET /api/v1/conversations?workspace_id=...` | List your conversations in a workspace, the last used first |
| `GET`, `PATCH`, `DELETE /api/v1/conversations/{id}` | View one with its messages, change its title, or delete it |
| `POST /api/v1/engineering/debug` | Investigate an error message or traceback using the workspace's files |
| `GET /api/v1/documents/{id}/symbols` | The functions, classes and methods of a Python file |
| `POST /api/v1/engineering/explain-code` | Explain one of them step by step, with line numbers |
| `POST /api/v1/engineering/analyse-schema` | Find tables, relationships and possible problems in `CREATE TABLE` statements (PostgreSQL, MySQL, SQLite) |
| `GET /api/v1/evaluation/results` | The newest benchmark results |
| `GET /api/v1/dashboard` | Numbers, recent conversations and recent activity of all your workspaces |

`/chat` and `/engineering/debug` use [Ollama](https://ollama.com/download) by default, so your
text stays on this computer. Install it, then download the model once:

```powershell
ollama pull qwen3.5:4b
```

With `LLM_PROVIDER=gemini` and a `GEMINI_API_KEY` in `.env`, they instead
**send the question or error and the best passages (up to 10) to Google**. On Google's free tier
people may read them, so never use private documents with it. The app never
switches from Ollama to Gemini by itself.

In a conversation, the model first rewrites a follow-up question such as "How long
is it valid?" so that search can understand it. `standalone_question` shows the
result. With Gemini, up to 3 earlier questions and answers are also sent to Google
for this. Citations are saved as copies, so a conversation keeps its quotes after
the document is deleted. Delete the conversation too if the text must be gone.

An explanation has two parts. The signature, lines and used code are read by
Python's parser. The text is written by the language model and can be wrong; its line
numbers come from our own code. Used code is found through the imports, `self` and
names in the same file, so this is not a complete dependency analysis. With Gemini,
the code and the code it uses are sent to Google.

The schema analysis finds everything with fixed rules in our own code; the language
model only describes the tables. Set `describe` to `false` to skip it and get the
result at once. The SQL is never executed or saved. For PostgreSQL, paste the output
of `pg_dump --schema-only`, **without the data**. Statements that were not understood
are listed in `ignored`. It is not an SQL checker: some small mistakes are accepted.

Python files are split into functions, classes and methods, and search results
and citations name them. The code is only read, never run. A file with a syntax
error is split like ordinary text.

An upload is answered immediately and indexed in the background. The status of
its newest version goes from `chunked` (waiting) to `indexing` to `indexed`, or
to `failed`. Run only one server process, because each one starts an indexer.

## Run the frontend

Requires Node.js 22.12 or newer. The backend must be running on port 8000. In a
second terminal:

```powershell
cd frontend
npm install     # only the first time, or after package.json changed
npm run dev
```

Then open http://localhost:5173. It has registration, login, workspaces and:

- Documents: upload files or a whole project folder, follow the indexing, read the
  pieces that search works with, reindex and delete.
- Chat: ask questions, continue saved conversations and click a source to see it in
  its document. An answer takes about 40 seconds on a laptop CPU.
- Search: compare the four search methods and repeat earlier searches.
- Debug: paste a traceback; see where it is in your files, possible causes and steps.
- Explain: choose a function of an uploaded Python file and have it explained.
- Schema (in the header): find relationships and possible problems in SQL tables.
- Benchmark (in the header): the measured quality of the search methods and answers.
- Home: your workspaces, the number of documents, recent conversations and activity.

- `npm test` runs the tests, without a backend.
- `npm run build` checks the types and makes the files for production in `dist/`.
  They need a web server that passes `/api` on to the backend.

The login token is kept in the browser's `sessionStorage` until the tab is closed.

## Benchmark

`evaluation/benchmark.json` has 50 questions about this project's blueprint and
backend code, each with the text that proves its answer. Six have no answer in
the files. A run always searches the files of one fixed commit, so results from
different days can be compared. From `backend/`, with PostgreSQL and Qdrant running:

```powershell
python -m app.evaluation.runner              # compare the search methods, 90 seconds
python -m app.evaluation.runner --answers 3  # answer 3 questions of each kind, slow
```

It does not touch your documents. Results are saved in `evaluation/results/`.

Results of 2026-12-31 for the 44 questions with an answer, on a laptop CPU:

| Method | First result correct | Correct one in top 5 | Recall@5 | Precision@5 | MRR@10 | NDCG@10 | Median time |
|---|---|---|---|---|---|---|---|
| Dense | 43% | 70% | 0.57 | 0.21 | 0.55 | 0.52 | 35 ms |
| Keyword | 45% | 66% | 0.53 | 0.23 | 0.54 | 0.52 | 3 ms |
| Hybrid | 45% | 77% | 0.59 | 0.23 | 0.59 | 0.58 | 39 ms |
| Reranked | 55% | 82% | 0.72 | 0.28 | 0.65 | 0.65 | 1029 ms |

Reranking was better than hybrid search on 13 questions, equal on 26 and worse
on 5. That is a good sign but not proof: 44 questions are few, one person wrote
them, and correct passages that nobody marked count as wrong.

With 15 of the questions (3 of each kind), `qwen3.5:4b`
answered 10 of the 12 that have an answer and refused all 3 that have none. 19 of its
23 citations point to a marked passage. The median time was 38 seconds per
question. The answers are in `evaluation/results/answers.json`, to be read by a
person: the automatic check only looks for expected words.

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
