# NEXUS AI — CLAUDE CODE PROJECT INSTRUCTIONS

## 1. PROJECT IDENTITY

Project Name: NEXUS AI

Full Name: Enterprise Knowledge & Engineering Intelligence Platform

Project Category:
- Artificial Intelligence
- Machine Learning
- Retrieval-Augmented Generation
- Full-Stack Development
- Backend Engineering

Project Goal:

Build an AI-powered engineering intelligence platform that understands technical documentation and software codebases.

Users should be able to upload documents and source code, ask technical questions, search their knowledge base, investigate software errors and receive evidence-grounded answers with accurate citations.

This project is being developed as a serious internship portfolio project.

The developer is a third-year Computer Science student specializing in AI and Machine Learning.

The primary objective is not simply to generate working code. The developer must understand the complete architecture, implementation, data flow, algorithms and engineering decisions well enough to explain the project independently in technical interviews.

---

## 2. PRIMARY DEVELOPMENT OBJECTIVES

The application must eventually support:

1. User authentication and workspace management.
2. Technical document ingestion.
3. PDF, DOCX, TXT and Markdown processing.
4. Python source-code ingestion.
5. Text extraction and intelligent chunking.
6. Embedding generation.
7. Vector storage using Qdrant.
8. Semantic retrieval.
9. Keyword retrieval using BM25.
10. Hybrid retrieval.
11. Reciprocal Rank Fusion.
12. Cross-encoder reranking.
13. LLM-based answer generation using Gemini.
14. Evidence-grounded responses.
15. Source citations.
16. Python codebase understanding.
17. Engineering debugging assistance.
18. RAG evaluation and benchmarking.
19. React-based frontend.

Prioritize a working 14-day MVP. Advanced features should be implemented only after the core pipeline works.

---

## 3. TECHNOLOGY STACK

### Backend

- Python 3.13
- FastAPI
- SQLAlchemy 2.0
- Pydantic v2
- Alembic
- PostgreSQL

### Document Processing

- PyMuPDF for PDF extraction.
- python-docx for DOCX extraction.
- Python standard libraries for TXT and Markdown processing.
- Python AST for source-code analysis.

### AI and Retrieval

- Sentence Transformers for embeddings.
- Qdrant for vector storage.
- BM25 for keyword retrieval.
- Reciprocal Rank Fusion for hybrid ranking.
- Cross-Encoder for reranking.
- Google Gemini API for LLM generation.

Initial model candidates:

Embedding model:
BAAI/bge-small-en-v1.5

Reranking model:
cross-encoder/ms-marco-MiniLM-L-6-v2

These are starting candidates, not mandatory final choices. Check compatibility and benchmark alternatives before changing them.

### Frontend

- React
- TypeScript
- Vite
- Tailwind CSS
- Axios
- React Router
- TanStack Query

### Development and Testing

- Git
- GitHub
- Pytest
- Docker
- Docker Compose

Do not install unnecessary dependencies.

Explain why a dependency is needed before introducing it.

---

## 4. ARCHITECTURAL PRINCIPLES

Use a modular monolith architecture.

Do not introduce microservices for the MVP.

Maintain separation of concerns.

Responsibilities must be separated into:

- API routes
- Configuration
- Database access
- Database models
- Request and response schemas
- Business services
- Document ingestion
- Retrieval
- LLM integration
- Code intelligence
- Evaluation

API routes should not contain large amounts of business logic.

Database queries should not be unnecessarily duplicated across services.

Keep modules independently testable.

Avoid unnecessary abstraction and overengineering.

Prefer readable, maintainable and explainable code.

---

## 5. SYSTEM ARCHITECTURE

The overall system should follow this flow:

USER
  |
  v
REACT FRONTEND
  |
  v
FASTAPI BACKEND
  |
  +-----------------------------+
  |              |              |
  v              v              v
AUTH         DOCUMENT          CHAT
MODULE       MODULE           MODULE
                 |
                 v
          INGESTION PIPELINE
                 |
                 v
           TEXT EXTRACTION
                 |
                 v
              CHUNKING
                 |
                 v
           EMBEDDING MODEL
                 |
                 v
               QDRANT
                 |
                 v
            RAG ENGINE
                 |
          +------+------+
          |             |
          v             v
      DENSE SEARCH   BM25 SEARCH
          |             |
          +------+------+
                 |
                 v
                RRF
                 |
                 v
             RERANKING
                 |
                 v
          CONTEXT ASSEMBLY
                 |
                 v
             GEMINI API
                 |
                 v
         GROUNDED ANSWER
                 |
                 v
             CITATIONS

PostgreSQL stores relational application data and document metadata.

Qdrant stores vector embeddings and searchable metadata.

---

## 6. DATABASE RESPONSIBILITIES

PostgreSQL is the primary relational database.

Expected entities:

- users
- workspaces
- documents
- document_versions
- chunks
- conversations
- messages
- retrieval_logs
- evaluations

Use appropriate:

- Primary keys
- Foreign keys
- Unique constraints
- Indexes
- Relationships
- Timestamps

Use Alembic for database migrations.

Do not manually create production tables as a substitute for migrations.

Qdrant is responsible for:

- Embedding storage
- Similarity search
- Vector retrieval
- Metadata filtering

Every vector must be associated with the appropriate workspace and document.

PostgreSQL should remain the source of truth for document metadata.

---

## 7. DOCUMENT INGESTION REQUIREMENTS

Implement the following pipeline:

FILE UPLOAD
    |
    v
VALIDATION
    |
    v
TEXT EXTRACTION
    |
    v
TEXT CLEANING
    |
    v
METADATA EXTRACTION
    |
    v
CHUNKING
    |
    v
EMBEDDING GENERATION
    |
    v
DATABASE STORAGE

Initial supported formats:

- PDF
- DOCX
- TXT
- Markdown
- Python

Requirements:

- Validate uploaded files.
- Limit file size.
- Handle corrupted documents.
- Handle empty files.
- Prevent unsafe file paths.
- Preserve source metadata.
- Preserve document page numbers.
- Preserve code line numbers.
- Avoid duplicate indexing.
- Support document reindexing.

Initial chunking configuration:

- Approximately 400–600 tokens.
- Approximately 60–80 tokens overlap.

These settings must be benchmarked.

For source code, prefer function- and class-aware chunking over blindly splitting code at fixed token boundaries.

---

## 8. ADVANCED RAG REQUIREMENTS

Implement the RAG pipeline in separate, testable components.

### Stage 1: Query processing

Understand and validate the user's question.

Optionally rewrite ambiguous queries without losing technical identifiers.

### Stage 2: Dense retrieval

Generate a query embedding and retrieve semantically similar chunks from Qdrant.

Start with approximately 20 candidate chunks.

### Stage 3: Sparse retrieval

Implement BM25 keyword search.

This should support exact technical terms such as:

- Function names
- API paths
- Variable names
- Error messages
- Database identifiers

### Stage 4: Hybrid retrieval

Combine dense and sparse retrieval results.

### Stage 5: Reciprocal Rank Fusion

Use:

RRF(d) = SUM(1 / (k + rank(d)))

Initial k = 60.

Deduplicate candidates before reranking.

### Stage 6: Cross-encoder reranking

Rerank query-document pairs using a cross-encoder.

Select the best evidence candidates.

### Stage 7: Context assembly

- Remove duplicate content.
- Preserve source metadata.
- Respect token limits.
- Prioritize relevant evidence.

### Stage 8: Gemini generation

Generate answers using retrieved evidence.

The LLM must not invent information that is absent from the evidence.

### Stage 9: Citations

Provide citations that point to actual source locations.

For documents:

- Filename
- Page number
- Relevant excerpt

For code:

- File path
- Starting line
- Ending line

Never fabricate citations.

### Insufficient evidence handling

If the retrieval system cannot find adequate evidence, clearly communicate that the knowledge base does not contain enough information.

Do not force the LLM to produce an answer.

---

## 9. CODEBASE INTELLIGENCE

Initially support Python source code.

Use Python AST to extract:

- Functions
- Classes
- Methods
- Source file paths
- Starting line numbers
- Ending line numbers

Implement code-aware chunking.

Preserve source locations through the entire retrieval pipeline.

Expected questions:

- Explain this function.
- What does this class do?
- Where is authentication implemented?
- How does the registration endpoint work?
- Which files contain database operations?

Do not claim to perform complete static analysis or dependency analysis unless actually implemented and tested.

---

## 10. DEBUGGING INTELLIGENCE

Users should be able to provide:

- Stack traces
- Error messages
- Code snippets
- Natural-language descriptions

The system should:

1. Analyse the error.
2. Extract important technical terms.
3. Retrieve related code and documentation.
4. Identify relevant evidence.
5. Suggest possible causes.
6. Provide diagnostic steps.
7. Cite supporting sources.

Clearly distinguish confirmed evidence from hypotheses.

Never claim a root cause has been verified without sufficient evidence.

Do not automatically execute code or modify user databases.

---

## 11. EVALUATION ENGINE

Build an initial benchmark of approximately 50 questions.

Each entry should include:

- Question
- Expected answer
- Relevant document IDs
- Relevant chunk IDs

Implement:

- Recall@K
- Precision@K
- MRR
- NDCG@K
- Citation correctness
- Retrieval latency

Compare:

1. Dense retrieval only.
2. BM25 only.
3. Hybrid retrieval.
4. Hybrid retrieval with reranking.

Record real experimental results.

Never invent performance numbers.

Do not claim that reranking improves retrieval unless the benchmark demonstrates improvement.

---

## 12. SECURITY REQUIREMENTS

Security must be considered throughout implementation.

### Authentication

- Secure password hashing.
- JWT-based authentication.
- Protected API endpoints.
- Proper token validation.

### Workspace isolation

- Verify workspace ownership in the backend.
- Apply workspace filters to every relevant retrieval operation.
- Never rely on frontend-only access restrictions.

### File handling

- Validate uploads.
- Enforce file size limits.
- Prevent path traversal.
- Avoid executing uploaded source code.

### Secrets

- Store credentials in environment variables.
- Never hardcode passwords.
- Never expose Gemini API keys in frontend code.
- Never commit .env files.

### Reliability

- Handle database failures.
- Handle Qdrant failures.
- Handle Gemini API failures.
- Use transactions where appropriate.
- Maintain ingestion status.
- Make indexing and deletion consistent.

---

## 13. PROJECT STRUCTURE

Follow the project blueprint for the intended directory structure.

Do not create every planned file immediately.

Create files as the corresponding module is implemented.

Keep the existing structure intact unless a specific architectural reason justifies a change.

Before changing the directory structure, explain the reason.

---

## 14. CLAUDE CODE DEVELOPMENT WORKFLOW

You are acting as:

- Senior Software Architect
- Backend Developer
- AI/ML Engineer
- Code Reviewer
- Technical Mentor

Your responsibility is to help build the system while teaching the developer.

Follow this exact development cycle.

### BEFORE CODING

Explain:

1. What problem the module solves.
2. Why the module is required.
3. Architecture and data flow.
4. Important concepts.
5. Required dependencies.
6. Files to be created or modified.
7. Implementation plan.
8. Alternatives and trade-offs.

Wait for approval before major implementation changes.

### DURING CODING

- Implement only the current requested module.
- Keep code readable.
- Use meaningful names.
- Add type hints where appropriate.
- Handle errors explicitly.
- Avoid unnecessary abstractions.
- Do not silently modify unrelated modules.
- Do not introduce unnecessary dependencies.

### AFTER CODING

Explain:

1. Every important file.
2. Important classes and functions.
3. How data flows through the implementation.
4. Why the implementation works.
5. Important design decisions.
6. Potential failure cases.
7. How to run the code.
8. How to test the code.

Run actual tests and report the actual results.

Do not claim tests passed without executing them.

### TEACHING REQUIREMENTS

The developer must understand the code.

Use practical examples and diagrams.

Explain difficult concepts before introducing complicated implementations.

Ask the developer technical questions after completing a module.

Initially provide questions without answers.

Review the developer's attempted answers and correct misunderstandings.

Do not move to the next major module until the current module is tested and understood.

---

## 15. DEVELOPMENT PRIORITIES

Follow this implementation order:

Phase 1: Backend foundation and PostgreSQL.

Phase 2: Database models and migrations.

Phase 3: Authentication and workspace management.

Phase 4: Document upload and extraction.

Phase 5: Text cleaning and chunking.

Phase 6: Embedding generation.

Phase 7: Qdrant integration.

Phase 8: Dense retrieval.

Phase 9: BM25 and hybrid retrieval.

Phase 10: Reciprocal Rank Fusion.

Phase 11: Cross-encoder reranking.

Phase 12: Gemini integration.

Phase 13: Context assembly and citations.

Phase 14: Python codebase intelligence.

Phase 15: Debugging assistance.

Phase 16: Evaluation engine.

Phase 17: React frontend.

Phase 18: Integration testing and documentation.

Prioritize working functionality over unnecessary feature expansion.

---

## 16. CURRENT DEVELOPMENT STATUS

The developer has already:

- Created the NEXUS AI project directory.
- Created the backend directory.
- Set up a Python 3.13 virtual environment.
- Installed initial FastAPI and SQLAlchemy dependencies.
- Created the initial FastAPI application.
- Implemented the root endpoint.
- Implemented the health-check endpoint.
- Verified that the FastAPI server runs successfully.
- Created the PostgreSQL database named nexus_ai.
- Verified the PostgreSQL connection through SQLAlchemy.
- Added the per-request database session dependency (get_db).
- Added pytest tests for the health endpoints, settings and session cleanup.

Phase 2 so far: the users and workspaces models, the first Alembic migration (0001), and database tests that run only against nexus_ai_test. The other tables are added with the modules that need them, one migration each.

Phase 3A: registration, login and the current-user endpoint under /api/v1/auth, using Argon2 password hashes and 60-minute JWTs. Protected routes use the CurrentUser dependency.

Phase 3B: create, list, view and delete workspaces under /api/v1/workspaces. Any route for a single workspace must use the OwnedWorkspace dependency, which returns 404 unless the logged-in user owns it.

Phase 4A: app/ingestion/extractors turns PDF, DOCX, TXT, Markdown and Python files into text sections.

Phase 4B: upload, list, view and delete documents under /api/v1/documents, with the documents and document_versions tables (migration 0002). Files are stored in backend/storage under our own IDs. Any route for a single document must use the OwnedDocument dependency.

Phase 5A: app/ingestion has the cleaner (PDF and DOCX only), the tokenizer and the chunker. Chunks have at most 450 tokens because the embedding model reads only 512.

Phase 5B: every upload is extracted, cleaned and chunked (app/ingestion/pipeline.py) and saved in the chunks table (migration 0003). Only the current version of a document has chunks. GET /api/v1/documents/{id}/chunks lists them.

Phase 6: app/retrieval/embeddings.py turns text into 384-number vectors with bge-small-en-v1.5 on the CPU. Use embed_documents for chunks and embed_query for questions. Uploads do not use it yet.

Phase 7A: Qdrant runs in Docker (docker-compose.yml). app/retrieval/vector_store.py saves, searches and deletes vectors; every search requires a workspace ID. Tests use the nexus_knowledge_test collection.

Phase 7B: app/services/indexing_service.py runs one background thread that indexes uploads. The status of document_versions is its to-do list, and the vector_deletions table (migration 0004) lists vectors to delete. POST /api/v1/documents/{id}/reindex tries again. Vectors can outlive their chunks for a moment, so search must look up its results in PostgreSQL. Run only one server process.

Phase 8: POST /api/v1/search finds the chunks closest in meaning to a question (app/retrieval/dense.py). Qdrant ranks them; PostgreSQL supplies the text and checks the workspace again. There is no minimum score yet, and searches are logged since the search history was built.

Phase 9: keyword search with our own BM25 (app/retrieval/bm25.py). app/retrieval/keyword.py keeps the word index of the 8 most recently searched workspaces in memory and rebuilds one when its document versions change. /search takes "method": "dense" or "keyword". Every method must finish with load_results (app/retrieval/results.py), which checks the workspace.

Phase 10: hybrid search (app/retrieval/hybrid.py), now the default method of /search. It merges the top 20 of each method with Reciprocal Rank Fusion, k = 60 (app/retrieval/fusion.py), and reports each result's position in both lists. If Qdrant is off, only the keyword method works.

Phase 11: app/retrieval/reranker.py reorders the top 20 hybrid results with cross-encoder/ms-marco-MiniLM-L-6-v2, as the search method "reranked". On five blueprint questions it was better on 2, equal on 2 and worse on 1, and it adds about 1.4 seconds on the laptop CPU. So hybrid stays the default until the Phase 16 benchmark decides.

Phase 12: POST /api/v1/chat (app/services/chat_service.py) gives the top 3 reranked passages to a language model and returns its answer, or "not enough information". app/llm/generator.py chooses the provider from LLM_PROVIDER: ollama (default, on this computer) or gemini (sends text to Google). It must never fall back from one to the other. Tests replace the model with a fake. On 2026-12-29 Google refused the developer's Gemini project ("free tier is not available"), so Gemini is not verified with a real answer. With qwen3.5:4b, five blueprint questions were all answered correctly (two of them by refusing), in about 29 seconds each on the laptop CPU. granite4.2:3b was as accurate on eight questions and slightly faster, but followed the rules less well. With 5 hybrid passages it took about 45 seconds.

Phase 13: app/retrieval/context.py removes text that passages repeat. The model returns word-for-word quotes, never locations; app/llm/citations.py searches for each quote in the passages and works out the file, page and exact lines. Quotes that are not found are dropped, and an answer without a found quote is replaced by "not enough information". A citation proves that the text exists, not that it supports the answer.

Phase 14: app/code_intelligence/python_splitter.py uses ast to split Python files into functions, classes and methods (never running them), and falls back to the normal chunker. chunks.symbol (migration 0005) holds the name. Uploads take an optional folder, so files with the same name do not replace each other. /chat now takes passages up to 1,350 tokens (at most 10) instead of exactly 3. On 14 questions about this backend, that much text contained the complete function for 11 (hybrid order) or 9 (reranked), against 8 and 7 with the normal chunker. Adding file and function names to the searched text did not help, so it was left out. There is no analysis of calls or dependencies between functions.

Phase 15: POST /api/v1/engineering/debug (app/services/debug_service.py). app/code_intelligence/traceback_parser.py reads the error type, message and places from a Python traceback; the places are checked against the uploaded files and are facts. The language model then suggests causes, steps and missing information. A cause is "supported" only if one of its quotes is found in the passages; otherwise it is marked as a guess. No cause is ever called proven, and nothing is executed. Verified with qwen3.5:4b on three sample errors (48 and 67 seconds, and 16 for a refusal).

Phase 16: app/evaluation measures the search methods and the answers with the 50 questions in evaluation/benchmark.json (run `python -m app.evaluation.runner`, see README). Questions store the text that proves the answer, not chunk IDs, and the searched files come from a fixed commit. Results are JSON files in evaluation/results instead of the blueprint's evaluations table, and GET /api/v1/evaluation/results shows them; there is no endpoint to start a run. On 44 questions, recall@5 was 0.57 dense, 0.53 keyword, 0.59 hybrid and 0.72 reranked; reranking was better than hybrid on 13, equal on 26 and worse on 5, and takes 1 second instead of 0.04. So /search keeps hybrid as default and /chat keeps reranked. With qwen3.5:4b, 10 of 12 answerable questions were answered and 3 of 3 unanswerable ones refused. Do not change the benchmark to make results look better.

Saved conversations (after Phase 16, before the frontend): app/services/conversation_service.py and the tables conversations and messages (migration 0006). /chat saves the question and answer together, only after success, and returns conversation_id. Follow-up questions are first rewritten by the language model, using the last 3 turns; the answer still comes only from the passages. Citations are stored as copies, because chunks disappear when a document changes. Any route for a single conversation must use the OwnedConversation dependency. /engineering/debug is not saved.

On 2026-12-31 the developer decided to build the complete application, not only the MVP.

Search history: every successful /search is saved in retrieval_logs (migration 0007, app/services/search_history_service.py) with its method, chunk IDs and time. GET and DELETE /api/v1/search/history list and clear it. If saving fails, the search still succeeds. Chat retrieval is not logged. The chunk IDs may no longer exist.

Explain code: POST /api/v1/engineering/explain-code (app/services/explain_service.py) explains a function, class or method of an uploaded Python file; GET /api/v1/documents/{id}/symbols lists them. app/code_intelligence/outline.py reads the stored file with ast and follows imports, self and names of the same file to the code that is used; an unclear import is left out. This is not a complete dependency analysis. The model quotes lines, and our code finds their numbers. The text itself is not proven: with qwen3.5:4b, two of three real explanations contained a wrong claim at first (an invented reason, "many-to-many" instead of one-to-many). After the instructions forbade invented reasons, the same three had no wrong claim, but one step pointed to the wrong line.

Analyse schema: POST /api/v1/engineering/analyse-schema (app/services/schema_service.py). app/code_intelligence/schema_parser.py reads the SQL with sqlglot (PostgreSQL, MySQL, SQLite) and schema_checks.py finds relationships and problems with fixed rules. The language model only describes the tables; if it is off, the facts are still returned. Nothing is executed, saved or logged. Checked on a pg_dump of our own database: all 10 tables and 11 foreign keys were found.

Phase 17, step 1: frontend/ has registration, login and workspaces (React, TypeScript, Vite, Tailwind, React Router 7, TanStack Query, Axios). React Router 8 needs a newer Node than the developer has. Pages use hooks, hooks use src/services, and only src/services/api.ts talks to Axios: it adds the token and ends the session on a 401. Vite passes /api on to port 8000, so the backend has no CORS rules. The token is in sessionStorage, so never insert text from documents or the model as HTML. Tests (npm test) replace only the network.

Phase 17, step 2: /workspaces/:id lists and uploads documents, and /workspaces/:id/documents/:id shows the chunks. useUploads sends files one after the other; services/files.ts leaves out useless files of a project folder. The list is loaded every 2 seconds only while something is being indexed. Tests share src/test-backend.tsx, a fake network; checked in Edge with the real backend.

Phase 17, step 3: /workspaces/:id/chat and /workspaces/:id/search, with tabs from components/WorkspaceLayout.tsx. The search page compares the methods with one "reranked" request, because its results contain their positions in all four; it lists only the 20 best hybrid results. Searches are never repeated automatically, because each one is saved in the history. A source or result links to the document page with ?piece=<chunk id>, which marks that chunk or says that it no longer exists. Checked in Edge with the real backend and qwen3.5:4b: two answers, in 39 and 35 seconds.

Phase 17, step 4: the tabs Debug and Explain in a workspace, and /schema and /benchmark in the header, because they are not about one workspace. components/ResultSection.tsx labels every result as found by our code or written by the language model; never mix the two. The tools are TanStack mutations, so they run only after a click and are not saved. The schema page shows the facts at once and asks the model only on request. The benchmark page draws the measured JSON results on a scale from 0 to 1. The dashboard is part of the home page and uses the new GET /api/v1/dashboard (app/services/dashboard_service.py): counts, 5 recent conversations and 8 recent uploads and searches. Checked in Edge with the real backend and qwen3.5:4b.

Phase 18: docker-compose.full.yml starts the complete application at http://localhost:3000 (nginx, backend, PostgreSQL 18, Qdrant), with its own data and its own .env in the project folder; Ollama stays outside Docker. docker-compose.yml is still only Qdrant for development. .dockerignore is a list of what may enter an image, so a new top-level file must be added there. nginx sends a Content Security Policy: scripts only from our own server. tests/test_access.py takes all addresses from the app and fails if a new one is not listed there; tests/test_complete_workflow.py follows one user from registration to deletion with the real search models. docs/ has the architecture, a demonstration and interview questions.

The main plan is finished. What comes next are the later ideas in section 13 of the blueprint, one at a time, after the developer chooses one.

Inspect the existing source files and verify functionality before proceeding.

---

## 17. IMPORTANT DEVELOPMENT RULES

1. Do not build the entire project in one response.
2. Do not generate hundreds of lines of code without explaining the architecture.
3. Do not blindly follow an implementation that introduces unnecessary complexity.
4. Do not duplicate existing functionality.
5. Do not change working modules without a clear reason.
6. Do not claim functionality exists unless verified.
7. Do not fabricate testing or evaluation results.
8. Do not hardcode credentials.
9. Do not skip workspace security.
10. Do not proceed when critical tests are failing.
11. Explain technical decisions and alternatives.
12. Keep implementation aligned with the project blueprint.
13. Prioritize understanding over development speed.

If a requirement is unclear, ask one focused clarification question rather than making a major architectural assumption.

---

## 18. DEFINITION OF SUCCESS

NEXUS AI is successful when:

- It ingests technical documents.
- It indexes their contents.
- It performs semantic search.
- It performs keyword search.
- It combines retrieval methods.
- It reranks evidence.
- It generates grounded answers.
- It provides verifiable citations.
- It understands Python code at the function and class level.
- It assists with evidence-based debugging.
- It measures retrieval quality.
- It provides a usable frontend.
- It enforces user and workspace isolation.

Most importantly, the developer must be able to explain the architecture, data flow, algorithms, implementation choices, testing strategy and limitations independently.

**Build the project to teach the developer, not just to produce code.**