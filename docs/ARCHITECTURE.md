# Architecture of NEXUS AI

NEXUS AI answers technical questions from a team's own documents and Python code. Every
answer has citations that our own code has checked. This page explains the parts, the
way of the data, the main decisions and the limits.

## The parts

```mermaid
flowchart TD
    Browser["Browser: React app"] -->|"/api"| API["FastAPI backend, one process"]
    API --> PG[("PostgreSQL: users, documents, text, conversations")]
    API --> QD[("Qdrant: vectors")]
    API --> FS[("Disk: uploaded files")]
    API --> MODELS["Two small search models, inside the backend"]
    API --> LLM["Language model: Ollama on this computer, or Gemini"]
```

The backend is a **modular monolith**: one program with separated modules.

| Folder in `backend/app` | Job |
|---|---|
| `api` | Addresses, input checks, error codes. No business rules |
| `core` | Settings, passwords, tokens, and the checks who owns what |
| `services` | The business rules, such as uploading, chatting and debugging |
| `ingestion` | File to clean text to chunks |
| `retrieval` | Embeddings, Qdrant, BM25, rank fusion, reranking |
| `llm` | Prompts, Ollama or Gemini, and the check of quotes |
| `code_intelligence` | Reads Python code, tracebacks and SQL without executing them |
| `evaluation` | The benchmark |
| `models`, `schemas`, `db` | Tables, shapes of requests and replies, database connection |

PostgreSQL is the **source of truth**. Qdrant only holds vectors, which can be computed
again from PostgreSQL at any time.

## From a file to searchable text

```mermaid
flowchart LR
    U[Upload] --> V[Check type, size, name] --> E[Extract text with pages or lines]
    E --> C[Clean PDF and DOCX] --> S[Split into chunks] --> DB[("PostgreSQL: status chunked")]
    DB -.->|background thread| M[Embed 8 chunks at a time] --> Q[("Qdrant: status indexed")]
```

- A chunk has at most 450 tokens, because the embedding model reads only 512. Neighbouring
  chunks of ordinary text overlap by 40 to 80 tokens.
- Python files are split at functions, classes and methods, using Python's own parser.
- The upload answers before the slow embedding. The status in PostgreSQL is the to-do list,
  so a restart loses no work.

## From a question to an answer

```mermaid
flowchart TD
    Q[Question] --> R{Follow-up?}
    R -->|yes| W["Language model rewrites it so that it stands alone"] --> S
    R -->|no| S[Search in this workspace only]
    S --> D["Dense: 20 closest in meaning"] --> F
    S --> K["BM25: 20 best by words"] --> F
    F["Reciprocal Rank Fusion, k = 60"] --> X["Cross-encoder reorders the best 20"]
    X --> C["Context: up to 10 passages, 1,350 tokens, repeated text removed"]
    C --> L["Language model: quotes first, then the answer"]
    L --> P{"Is a quote really in the passages?"}
    P -->|yes| A["Answer with file, page or lines"]
    P -->|no| N["Not enough information"]
```

The language model never tells us a file name or a line number. It returns
**word-for-word quotes**, and our code searches for them. So a citation can never point to
text that does not exist.

## The tables

```mermaid
erDiagram
    users ||--o{ workspaces : owns
    workspaces ||--o{ documents : contains
    documents ||--|{ document_versions : has
    document_versions ||--o{ chunks : "current version only"
    workspaces ||--o{ conversations : contains
    conversations ||--o{ messages : has
    workspaces ||--o{ retrieval_logs : "search history"
```

`vector_deletions` has no relationships on purpose: it remembers which vectors must still be
deleted after their document is gone.

## Main decisions

| Decision | Why | Price |
|---|---|---|
| One backend instead of microservices | One developer; easy to run, test and explain | Parts cannot be scaled separately |
| Dense search and BM25 | Meaning finds other words; BM25 finds exact names and error texts | Two indexes to keep correct |
| Fusion by rank, not by score | The scores of the two methods cannot be compared | Ignores how clear a lead was |
| Reranking for chat, not for ordinary search | Recall@5 rose from 0.59 to 0.72 in our benchmark | About 1 second instead of 0.04 |
| Own BM25 in memory | No extra server, and it can be explained line by line | Built again after a change; limited by memory |
| Background thread, no Celery or Redis | Enough for one server | Only one server process is allowed |
| Ollama by default | Private documents stay on the computer | About 40 seconds for an answer without a graphics card |
| Fixed rules before the language model | Places in a traceback, SQL relationships and line numbers are facts | More code of our own |

## Security

- Passwords are hashed with Argon2. Logins are JWTs that are valid for 60 minutes.
- Every address with an ID checks the owner in the backend. "Not yours" and "does not
  exist" give the same answer. `tests/test_access.py` checks **every** address, and fails if
  a new one was forgotten.
- Search filters by workspace in Qdrant, and checks it again in PostgreSQL.
- Uploaded files are stored under our own IDs, so a file name cannot choose a path.
  Uploaded code is read, never executed.
- Text of documents and of the model is never inserted as HTML. In the Docker setup, a
  Content Security Policy is a second barrier.
- The application never switches from Ollama to Gemini by itself.

## How it is tested

- **Backend:** each module has its own tests, against a real PostgreSQL and Qdrant. The
  language model is replaced, because its words change every time.
- **Complete workflow:** `tests/test_complete_workflow.py` follows one user from registration
  to deletion, with the real search models, and then checks that nothing is left behind.
- **Frontend:** the tests use the real pages with an imitated network.
- **Quality:** the benchmark measures search and answers with 50 questions. The results are
  in the [README](../README.md#benchmark).

## Limits

- A checked quote proves that the text exists, **not** that the answer follows from it.
- The benchmark is small, was written by one person, and is about this project only.
- The code analysis does not know which function calls which across the whole project.
- Scanned PDFs without text cannot be read.
- Before a public launch it would need HTTPS, a limit on login attempts and requests,
  backups, and a way to reset passwords and end sessions early.
