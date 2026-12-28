# NEXUS AI
## Enterprise Knowledge & Engineering Intelligence Platform

**Project Type:** AI / Machine Learning / Backend Engineering / Full-Stack Development  
**Architecture:** Modular Monolith  
**Development Duration:** 14-day MVP  
**Primary Developer:** Solo Developer  
**Primary AI Coding Assistant:** Claude Code  
**Backend:** Python 3.13 + FastAPI  
**Frontend:** React + TypeScript  
**Relational Database:** PostgreSQL  
**Vector Database:** Qdrant  
**LLM:** Google Gemini API

---

# 1. PROJECT OVERVIEW

## 1.1 Project Vision

NEXUS AI is an AI-powered Enterprise Knowledge and Engineering Intelligence Platform designed to understand technical documentation, software repositories, API specifications, database schemas and engineering-related information.

The platform allows developers and engineering teams to upload technical knowledge and ask natural-language questions about their projects.

Instead of generating answers based only on an LLM's pre-trained knowledge, NEXUS AI retrieves relevant information from its knowledge base and uses that evidence to generate accurate, context-aware responses.

Every answer should provide references to the original source documents or source-code locations.

The platform will use an advanced Retrieval-Augmented Generation (RAG) architecture combining:

- Dense semantic retrieval.
- Sparse keyword retrieval using BM25.
- Hybrid retrieval.
- Reciprocal Rank Fusion.
- Cross-encoder reranking.
- Context-aware answer generation.
- Evidence-based citations.
- Retrieval and answer evaluation.

The ultimate goal is to create an engineering assistant that can understand a software project's knowledge and help developers investigate, understand and debug it.

## 1.2 Problem Statement

Software engineering projects contain large amounts of information distributed across:

- Technical documentation.
- API documentation.
- Source-code repositories.
- Database schemas.
- Configuration files.
- Error logs.
- Incident reports.
- Development notes.
- Architecture documents.

Developers often spend considerable time searching through these resources to understand how a system works or investigate a particular issue.

Traditional keyword search is insufficient when a developer asks a conceptual question using different terminology from the original documentation.

Generic LLM chatbots also have limitations:

- They may hallucinate information.
- They may not know the contents of a private project.
- They may provide answers without verifiable sources.
- They may miss exact technical identifiers.
- They may struggle to distinguish related but different code sections.

NEXUS AI addresses these limitations by building a searchable engineering knowledge base and using advanced retrieval techniques to generate evidence-grounded answers.

## 1.3 Proposed Solution

NEXUS AI will provide a unified interface where users can:

1. Create and manage knowledge workspaces.
2. Upload technical documents and source-code files.
3. Automatically extract and process their contents.
4. Search the knowledge base using semantic and keyword retrieval.
5. Ask questions about their technical resources.
6. Receive answers supported by source citations.
7. Investigate software errors using available project evidence.
8. Evaluate retrieval quality using measurable metrics.

---

# 2. PROJECT OBJECTIVES

The project has the following technical objectives:

1. Build a document ingestion pipeline capable of processing technical documents and source-code files.
2. Implement a vector-based semantic search system.
3. Implement keyword retrieval using BM25.
4. Combine dense and sparse retrieval using Reciprocal Rank Fusion.
5. Improve retrieval quality using cross-encoder reranking.
6. Integrate an LLM to generate answers from retrieved evidence.
7. Implement citations that reference original files and locations.
8. Develop basic Python codebase intelligence.
9. Build a debugging assistant that investigates errors using available project knowledge.
10. Develop an evaluation framework to measure RAG performance.
11. Build a usable React frontend.
12. Implement appropriate authentication and workspace-level data isolation.

## Primary success criteria

A successful MVP must demonstrate that:

- Documents can be uploaded and processed.
- Extracted content is divided into meaningful chunks.
- Embeddings are generated and stored.
- Relevant chunks can be retrieved.
- Hybrid retrieval works.
- Reranking improves or meaningfully changes the candidate ordering.
- Gemini produces answers using retrieved evidence.
- Citations point to actual source locations.
- Unsupported questions receive an honest insufficient-evidence response.
- Retrieval performance can be measured.
- The complete system works through a frontend.

---

# 3. TARGET USERS AND USE CASES

## Target users

- Software developers.
- Backend engineers.
- AI/ML engineers.
- Engineering students.
- Technical teams working with large documentation repositories.

## Main use cases

### Use Case 1: Technical documentation question answering

User uploads a technical PDF and asks:

"Explain the authentication mechanism described in this documentation."

Expected system behaviour:

- Retrieve relevant sections.
- Rank relevant passages.
- Generate a contextual answer.
- Display source citations.

### Use Case 2: Software code understanding

User uploads a Python codebase and asks:

"Explain how the user registration API works."

Expected behaviour:

- Retrieve relevant source files.
- Identify relevant functions and classes.
- Explain the execution flow.
- Cite file paths and line ranges.

### Use Case 3: API understanding

User asks:

"What parameters are required by the payment endpoint?"

Expected behaviour:

- Retrieve API specifications or source code.
- Identify required parameters.
- Explain request and response formats.
- Provide evidence references.

### Use Case 4: Debugging assistance

User provides:

"SQLAlchemy connection timeout error."

Expected behaviour:

- Analyse the supplied error message.
- Search relevant configuration and documentation.
- Identify potentially related code.
- Suggest diagnostic steps.
- Clearly distinguish confirmed evidence from hypotheses.

The system must not claim that it has verified a root cause when the available evidence does not establish one.

### Use Case 5: Knowledge search

User asks:

"Find all documents related to database connection management."

Expected behaviour:

- Retrieve relevant documents.
- Display ranked results.
- Show document names and relevant excerpts.

---

# 4. SYSTEM ARCHITECTURE

## 4.1 Architectural Approach

Use a modular monolith.

The application will have one backend deployment, but its code will be separated into independent modules with clear responsibilities.

Reasons:

- Easier development for a solo developer.
- Simpler debugging.
- Lower deployment complexity.
- Easier testing.
- Clear separation of business logic.
- Can be split into services later if necessary.

Do not introduce microservices, Kubernetes or complicated distributed infrastructure in the MVP.

## 4.2 High-Level Architecture

```text
                     USER
                       |
                       v
             REACT + TYPESCRIPT
                       |
                 HTTP / REST API
                       |
                       v
              FASTAPI BACKEND
                       |
          +------------+------------+
          |            |            |
          v            v            v
       AUTH        DOCUMENT       CHAT
       MODULE      MODULE        MODULE
                       |
                       v
              INGESTION PIPELINE
                       |
          +------------+------------+
          |            |            |
          v            v            v
       EXTRACT       CHUNK         METADATA
          |            |            |
          +------------+------------+
                       |
                       v
                EMBEDDING ENGINE
                       |
                       v
                   QDRANT
                       |
                       v
              ADVANCED RAG ENGINE
                       |
          +------------+------------+
          |            |            |
          v            v            v
       DENSE         BM25       QUERY
       SEARCH        SEARCH     PROCESSING
          |            |
          +------------+
                       |
                       v
              RECIPROCAL RANK FUSION
                       |
                       v
                CROSS ENCODER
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
               SOURCE CITATIONS
                       |
                       v
                  FRONTEND

       POSTGRESQL: RELATIONAL DATA AND METADATA
       QDRANT: VECTOR REPRESENTATIONS AND SEARCH
```

## 4.3 Major Architectural Components

### Frontend Layer

Responsible for:

- User interaction.
- Authentication screens.
- Document uploading.
- Workspace management.
- Chat interface.
- Search result display.
- Citation display.
- Evaluation dashboard.

### API Layer

FastAPI handles:

- HTTP requests.
- Input validation.
- Authentication.
- Request routing.
- Calling application services.
- Returning structured responses.

### Service Layer

Contains the main business logic:

- Document processing.
- Chunking.
- Embedding generation.
- Retrieval.
- Reranking.
- Answer generation.
- Code analysis.
- Evaluation.

### Database Layer

PostgreSQL stores structured information.

Qdrant stores vector embeddings and associated metadata.

These databases have different responsibilities and should not be treated as interchangeable.

---

# 5. TECHNOLOGY STACK

## 5.1 Backend

### Python 3.13

Main programming language.

Why:

- Strong AI and ML ecosystem.
- Extensive document-processing libraries.
- Good support for APIs and data processing.
- Readable implementation.

### FastAPI

Backend framework.

Responsibilities:

- REST API development.
- Request validation.
- Dependency injection.
- Authentication integration.
- API documentation.

### SQLAlchemy 2.0

Python ORM for PostgreSQL.

Responsibilities:

- Database models.
- Database sessions.
- Query execution.
- Relationships.
- Transaction management.

### Alembic

Database migration framework.

Responsibilities:

- Creating database schema migrations.
- Updating tables safely.
- Tracking schema versions.

### Pydantic

Data validation and serialization.

### PyMuPDF

PDF text extraction.

### python-docx

DOCX text extraction.

## 5.2 AI and Retrieval

### Sentence Transformers

Generates embeddings from text.

Initial candidate model:

`BAAI/bge-small-en-v1.5`

Use this as a starting configuration and verify its compatibility and retrieval performance.

### Qdrant

Vector database.

Responsibilities:

- Store embeddings.
- Perform similarity searches.
- Apply metadata filters.
- Retrieve relevant chunks.

### BM25

Keyword-based retrieval algorithm.

Initial implementation can use `rank-bm25`.

### Reciprocal Rank Fusion

Combines the rankings from dense and sparse retrieval.

Formula:

RRF(d) = Σ 1 / (k + rank(d))

Use k = 60 initially.

### Cross-Encoder

Initial candidate:

`cross-encoder/ms-marco-MiniLM-L-6-v2`

Reranks retrieved query-document pairs.

### Google Gemini API

Used for:

- Natural-language answer generation.
- Query rewriting where useful.
- Code explanation.
- Debugging assistance.

Keep the API key exclusively in the backend environment.

## 5.3 Frontend

- React.
- TypeScript.
- Vite.
- Tailwind CSS.
- Axios.
- React Router.
- TanStack Query.
- Lucide React.

Do not introduce every frontend library immediately. Add them when the implementation requires them.

## 5.4 Infrastructure

- PostgreSQL.
- Qdrant.
- Docker / Docker Compose.
- Git and GitHub.
- Environment variables.
- Pytest.
- GitHub Actions for basic CI when time permits.

---

# 6. CORE MODULES

# MODULE 1: AUTHENTICATION AND WORKSPACE MANAGEMENT

## Purpose

Provide secure user access and isolate each user's knowledge base.

## Features

- User registration.
- User login.
- Password hashing.
- JWT access authentication.
- Workspace creation.
- Workspace ownership.
- Workspace-specific document access.

## Security requirements

- Never store plain-text passwords.
- Validate authentication on protected endpoints.
- Verify workspace ownership in the backend.
- Do not trust workspace IDs supplied by the frontend.
- Do not allow one user to access another user's documents.

Use a suitable password hashing library such as Argon2 through a maintained Python package.

---

# MODULE 2: DOCUMENT INGESTION ENGINE

## Purpose

Convert uploaded files into structured information that can be searched.

## Supported MVP file types

- PDF.
- DOCX.
- TXT.
- Markdown.
- Python source files.

JavaScript, TypeScript and SQL can be added after the initial pipeline works.

## Ingestion pipeline

```text
FILE UPLOAD
    |
    v
FILE VALIDATION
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
DOCUMENT CHUNKING
    |
    v
EMBEDDING GENERATION
    |
    v
POSTGRESQL + QDRANT STORAGE
```

## Responsibilities

### File validation

Check:

- File extension.
- Actual file content where possible.
- File size.
- Empty files.
- Corrupted documents.

### Text extraction

Extract text using the appropriate parser.

### Text cleaning

Remove irrelevant formatting and normalize extracted text without destroying meaningful code or technical identifiers.

### Chunking

Divide extracted text into smaller meaningful units.

Initial configuration:

- Chunk size: approximately 400–600 tokens.
- Overlap: approximately 60–80 tokens.

These values are starting hypotheses, not guaranteed optimal settings.

Preserve metadata such as:

- Document ID.
- Workspace ID.
- File name.
- File path.
- Page number.
- Chunk index.
- Content type.
- Programming language, when applicable.

For code, prefer function- and class-aware chunking rather than blindly splitting every fixed number of tokens.

## Expected output

Each chunk should have:

- Unique chunk ID.
- Original document ID.
- Text content.
- Metadata.
- Embedding vector.
- Original source location.

---

# MODULE 3: EMBEDDING AND VECTOR STORAGE

## Purpose

Convert textual content into numerical vectors that capture semantic information.

### Embedding workflow

```text
DOCUMENT CHUNK
      |
      v
EMBEDDING MODEL
      |
      v
NUMERICAL VECTOR
      |
      v
QDRANT COLLECTION
```

Use Sentence Transformers to generate embeddings.

Store vectors in a Qdrant collection named:

`nexus_knowledge`

Initial payload fields:

- workspace_id
- document_id
- version_id
- chunk_id
- chunk_type
- file_path
- language
- page_number

Use workspace metadata filtering for retrieval isolation.

Implement:

- Stable vector IDs.
- Idempotent indexing.
- Reindexing support.
- Deletion of old vectors when documents are removed or replaced.
- Retry and error handling where appropriate.

PostgreSQL should remain the source of truth for document metadata.

---

# MODULE 4: ADVANCED RAG ENGINE

This is the most important technical module of NEXUS AI.

## Purpose

Retrieve relevant knowledge and generate accurate responses grounded in available evidence.

## 4.1 Query Processing

The user submits a natural-language question.

The system should:

- Validate the question.
- Identify the active workspace.
- Understand the query.
- Optionally rewrite ambiguous queries.
- Preserve important technical identifiers.

Avoid unnecessary rewriting that changes the user's intended technical meaning.

## 4.2 Dense Retrieval

Use the embedding model to convert the user question into a vector.

Search Qdrant using similarity.

Retrieve an initial candidate set, for example, top 20 chunks.

Dense retrieval is useful when the wording of a query differs from the wording of the source material.

## 4.3 Sparse Retrieval using BM25

BM25 retrieves content based on lexical matching.

It is particularly useful for:

- Function names.
- API endpoints.
- Error messages.
- Variable names.
- Database table names.
- Exact technical terminology.

Initial implementation can use BM25 over the indexed chunks in a workspace.

For a larger knowledge base, evaluate a persistent sparse-search implementation rather than loading the entire corpus into memory on every request.

## 4.4 Hybrid Retrieval

Combine dense and sparse search results.

Why?

Dense retrieval understands semantic similarity.

BM25 captures exact keyword relevance.

Combining them can improve retrieval coverage.

## 4.5 Reciprocal Rank Fusion

Use RRF to merge rankings.

RRF(d) = Σ 1 / (k + rank_r(d))

Where:

- d = retrieved document or chunk.
- k = ranking constant.
- rank_r(d) = rank of d in retrieval system r.

Use k = 60 initially.

Do not directly add raw vector similarity and BM25 scores without a justified normalization strategy.

## 4.6 Cross-Encoder Reranking

The cross-encoder evaluates each query-document pair jointly.

It produces relevance scores that can be used to reorder retrieved candidates.

Example pipeline:

```text
USER QUERY
    |
    v
DENSE SEARCH ------ BM25 SEARCH
    |                    |
    +---------+----------+
              |
              v
             RRF
              |
              v
       TOP CANDIDATES
              |
              v
       CROSS ENCODER
              |
              v
       TOP 5 CHUNKS
```

The exact candidate and final context counts should be benchmarked.

## 4.7 Context Assembly

Prepare the retrieved evidence for the LLM.

Requirements:

- Remove duplicate chunks.
- Preserve source metadata.
- Respect the model's context limits.
- Include the most relevant evidence first.
- Avoid irrelevant information.

## 4.8 Answer Generation

Send the following to Gemini:

- User query.
- Retrieved evidence.
- Source metadata.
- Instructions for grounded answers.

The LLM must:

- Answer using available evidence.
- Avoid unsupported claims.
- Mention uncertainty.
- Abstain when sufficient evidence is unavailable.
- Provide citations for factual claims based on retrieved content.

## 4.9 Citation Generation

Every citation should map to a real source.

For documents:

- Document name.
- Page number.
- Relevant excerpt.

For source code:

- File path.
- Starting line.
- Ending line.
- Relevant code excerpt.

Never invent page numbers or line numbers.

---

# MODULE 5: CODEBASE INTELLIGENCE

## Purpose

Allow NEXUS AI to understand source code rather than treating an entire repository as ordinary prose.

## MVP scope

Start with Python code.

Use Python's Abstract Syntax Tree module (`ast`).

Extract:

- Function definitions.
- Class definitions.
- Method definitions.
- Module-level descriptions.
- Source file paths.
- Line ranges.

## Code processing pipeline

```text
PYTHON SOURCE FILE
        |
        v
    AST PARSING
        |
        v
FUNCTION / CLASS EXTRACTION
        |
        v
CODE-AWARE CHUNKING
        |
        v
EMBEDDINGS
        |
        v
QDRANT
```

## Expected capabilities

A developer should be able to ask:

- Explain this function.
- What does this class do?
- Where is authentication implemented?
- Which files contain database operations?
- Explain the flow of a particular API endpoint.

## Important limitation

The MVP should provide code retrieval and explanation, not claim to perform complete static analysis or understand every dependency and execution path in an arbitrary repository.

---

# MODULE 6: DEBUGGING INTELLIGENCE

## Purpose

Help developers investigate errors using available engineering knowledge.

## Input

- Error messages.
- Stack traces.
- Relevant code snippets.
- Optional natural-language descriptions.

## Processing

1. Parse the supplied error.
2. Identify important technical terms.
3. Search relevant code and documents.
4. Retrieve possible configuration and implementation evidence.
5. Generate diagnostic suggestions.
6. Display supporting references.

## Output

The response should distinguish:

- Evidence directly found in the project.
- Potential causes.
- Suggested diagnostic steps.
- Information that is still missing.

The MVP must not automatically execute code, run database modifications or change application configuration.

---

# MODULE 7: RAG EVALUATION ENGINE

## Purpose

Measure whether the retrieval system is effective rather than assuming that more complex retrieval automatically produces better answers.

## Benchmark dataset

Create an initial dataset of approximately 50 questions.

Each benchmark entry should contain:

- Question.
- Expected answer.
- Relevant document IDs.
- Relevant chunk IDs.
- Expected evidence locations.

Include:

- Conceptual questions.
- Exact keyword questions.
- Code-related questions.
- API questions.
- Questions with insufficient evidence.

## Metrics

### Recall@K

Measures how many relevant results are retrieved within the first K results.

### Precision@K

Measures the proportion of retrieved top-K results that are relevant.

### Mean Reciprocal Rank (MRR)

Measures how highly the first relevant result appears.

MRR = (1 / Q) × Σ (1 / rank_i)

### Additional metrics

- NDCG@K.
- Citation correctness.
- Answer faithfulness.
- Answer relevance.
- Retrieval latency.
- End-to-end response latency.

Faithfulness and answer relevance need a defined assessment method, such as human-reviewed samples or a carefully validated evaluation model.

## Required comparison

Evaluate:

1. Dense retrieval only.
2. BM25 retrieval only.
3. Hybrid retrieval.
4. Hybrid retrieval with reranking.

Record actual results.

Do not manufacture performance improvements.

The purpose is to demonstrate whether each additional retrieval component improves the system on the benchmark.

---

# 7. DATABASE DESIGN

Use PostgreSQL for structured application data.

## 7.1 users

| Column | Purpose |
|---|---|
| id | Primary key |
| username | Display name |
| email | Unique email |
| password_hash | Hashed password |
| created_at | Account creation |

## 7.2 workspaces

| Column | Purpose |
|---|---|
| id | Primary key |
| name | Workspace name |
| owner_id | User reference |
| description | Workspace description |
| created_at | Creation time |

## 7.3 documents

| Column | Purpose |
|---|---|
| id | Primary key |
| workspace_id | Workspace reference |
| uploaded_by | User reference |
| file_name | Original filename |
| file_type | File extension/type |
| file_size | Size |
| storage_path | File location |
| status | Processing status |
| created_at | Upload time |

## 7.4 document_versions

| Column | Purpose |
|---|---|
| id | Primary key |
| document_id | Document reference |
| version_number | Version |
| checksum | File integrity / change detection |
| status | Processing status |
| created_at | Creation time |

## 7.5 chunks

| Column | Purpose |
|---|---|
| id | Primary key |
| document_id | Document reference |
| version_id | Version reference |
| chunk_index | Chunk order |
| content | Extracted text |
| chunk_type | Document or code |
| page_number | PDF page if applicable |
| start_line | Code start line |
| end_line | Code end line |

The Qdrant point ID should map to a stable chunk ID.

## 7.6 conversations

| Column | Purpose |
|---|---|
| id | Primary key |
| workspace_id | Workspace |
| user_id | Owner |
| title | Conversation title |
| created_at | Creation time |

## 7.7 messages

| Column | Purpose |
|---|---|
| id | Primary key |
| conversation_id | Conversation reference |
| role | User or assistant |
| content | Message text |
| created_at | Message time |

## 7.8 retrieval_logs

| Column | Purpose |
|---|---|
| id | Primary key |
| workspace_id | Workspace |
| query | Search query |
| retrieval_method | Dense, BM25 or hybrid |
| retrieved_chunk_ids | Retrieved IDs |
| latency_ms | Retrieval latency |
| created_at | Timestamp |

## 7.9 evaluations

| Column | Purpose |
|---|---|
| id | Primary key |
| question | Benchmark question |
| retrieval_method | Evaluated method |
| relevant_results | Relevant result count |
| recall_at_k | Recall metric |
| precision_at_k | Precision metric |
| reciprocal_rank | Reciprocal rank |
| latency_ms | Measured latency |

Use proper foreign keys, indexes, uniqueness constraints and timestamps.

Additional tables can be added when repository ingestion, incident management or workspace collaboration requires them.

---

# 8. BACKEND API DESIGN

Use the `/api/v1` prefix.

## Authentication

POST `/api/v1/auth/register`

POST `/api/v1/auth/login`

GET `/api/v1/auth/me`

## Workspace

POST `/api/v1/workspaces`

GET `/api/v1/workspaces`

GET `/api/v1/workspaces/{workspace_id}`

DELETE `/api/v1/workspaces/{workspace_id}`

## Documents

POST `/api/v1/documents/upload`

GET `/api/v1/documents`

GET `/api/v1/documents/{document_id}`

DELETE `/api/v1/documents/{document_id}`

POST `/api/v1/documents/{document_id}/reindex`

## Chat

POST `/api/v1/chat`

GET `/api/v1/conversations`

GET `/api/v1/conversations/{conversation_id}`

## Search

POST `/api/v1/search`

GET `/api/v1/search/history`

## Engineering intelligence

POST `/api/v1/engineering/explain-code`

POST `/api/v1/engineering/debug`

POST `/api/v1/engineering/analyse-schema`

The last endpoint can be deferred if the MVP schedule is tight.

## Evaluation

POST `/api/v1/evaluation/run`

GET `/api/v1/evaluation/results`

GET `/api/v1/evaluation/compare`

Each endpoint must have validated request and response schemas.

Protected endpoints must verify user authentication and workspace access.

---

# 9. FRONTEND DESIGN

Build a clean developer-focused interface.

## Page 1: Authentication

- Login.
- Registration.
- Form validation.
- Error messages.

## Page 2: Dashboard

Display:

- Workspace count.
- Document count.
- Indexed document count.
- Recent conversations.
- Recent activity.

## Page 3: Knowledge Base

Features:

- Upload documents.
- View documents.
- Processing status.
- Delete documents.
- Reindex documents.

## Page 4: AI Chat

Features:

- Chat interface.
- Workspace selection.
- User questions.
- Assistant responses.
- Source citations.
- Conversation history.

## Page 5: Search Explorer

Display:

- Search query.
- Dense results.
- BM25 results.
- RRF ranking.
- Reranked results.
- Source excerpts.

This page is particularly important because it makes the internal retrieval process visible and demonstrable.

## Page 6: Debugging Studio

Features:

- Stack trace input.
- Error description.
- Relevant source references.
- Potential causes.
- Diagnostic recommendations.

## Page 7: Evaluation Dashboard

Display:

- Recall@K.
- Precision@K.
- MRR.
- NDCG@K.
- Latency.
- Retrieval method comparison.

Use actual measured results only.

---

# 10. RECOMMENDED PROJECT STRUCTURE

```text
nexus-ai/
│
├── CLAUDE.md
├── README.md
├── NEXUS_AI_PROJECT_BLUEPRINT.md
├── .gitignore
├── docker-compose.yml
│
├── backend/
│   ├── .env
│   ├── requirements.txt
│   ├── alembic.ini
│   │
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py
│   │   │
│   │   ├── api/
│   │   │   └── v1/
│   │   │       ├── auth.py
│   │   │       ├── workspaces.py
│   │   │       ├── documents.py
│   │   │       ├── chat.py
│   │   │       ├── search.py
│   │   │       ├── engineering.py
│   │   │       └── evaluation.py
│   │   │
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── security.py
│   │   │   └── dependencies.py
│   │   │
│   │   ├── db/
│   │   │   ├── session.py
│   │   │   └── base.py
│   │   │
│   │   ├── models/
│   │   │   ├── user.py
│   │   │   ├── workspace.py
│   │   │   ├── document.py
│   │   │   ├── chunk.py
│   │   │   └── conversation.py
│   │   │
│   │   ├── schemas/
│   │   │   ├── auth.py
│   │   │   ├── workspace.py
│   │   │   ├── document.py
│   │   │   └── chat.py
│   │   │
│   │   ├── services/
│   │   │   ├── document_service.py
│   │   │   ├── ingestion_service.py
│   │   │   └── chat_service.py
│   │   │
│   │   ├── ingestion/
│   │   │   ├── extractors/
│   │   │   ├── cleaner.py
│   │   │   ├── chunker.py
│   │   │   └── pipeline.py
│   │   │
│   │   ├── retrieval/
│   │   │   ├── embeddings.py
│   │   │   ├── vector_store.py
│   │   │   ├── dense_search.py
│   │   │   ├── sparse_search.py
│   │   │   ├── hybrid_search.py
│   │   │   ├── rrf.py
│   │   │   ├── reranker.py
│   │   │   └── context_builder.py
│   │   │
│   │   ├── llm/
│   │   │   ├── gemini_client.py
│   │   │   ├── prompts.py
│   │   │   └── answer_generator.py
│   │   │
│   │   ├── code_intelligence/
│   │   │   ├── python_parser.py
│   │   │   └── code_chunker.py
│   │   │
│   │   └── evaluation/
│   │       ├── dataset.py
│   │       ├── metrics.py
│   │       └── runner.py
│   │
│   ├── tests/
│   │   ├── test_auth.py
│   │   ├── test_documents.py
│   │   ├── test_ingestion.py
│   │   ├── test_retrieval.py
│   │   └── test_chat.py
│   │
│   └── alembic/
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── hooks/
│   │   ├── types/
│   │   ├── context/
│   │   └── App.tsx
│   │
│   └── package.json
│
├── evaluation/
│   ├── benchmark.json
│   └── results/
│
└── docs/
    ├── architecture.md
    ├── database_design.md
    ├── api_design.md
    ├── rag_pipeline.md
    └── interview_notes.md
```

This is the target structure, not a requirement to create every file on Day 1. Create folders when their modules are implemented.

---

# 11. SECURITY AND RELIABILITY

Security must be considered from the beginning.

## Authentication

- JWT-based authentication.
- Secure password hashing.
- Protected API endpoints.

## Workspace isolation

Every document and vector must belong to a workspace.

Every retrieval query must apply a backend-enforced workspace filter.

Do not rely on frontend filtering.

## File security

- Validate uploaded files.
- Limit file size.
- Prevent unsafe filenames and path traversal.
- Handle corrupted files.
- Avoid executing uploaded source code.

## API security

- Store API keys in environment variables.
- Avoid exposing secrets in responses.
- Handle provider failures.
- Validate request data.
- Use sensible rate limits before public deployment.

## Data reliability

- Use database transactions.
- Maintain ingestion status.
- Avoid duplicate indexing.
- Handle failed embedding generation.
- Make document deletion consistent across PostgreSQL and Qdrant.

---

# 12. FOURTEEN-DAY DEVELOPMENT ROADMAP

## Day 1 — Foundation

- Verify Python environment.
- Set up FastAPI.
- Configure PostgreSQL.
- Understand SQLAlchemy.
- Create database connection.

Deliverable: Working backend and database connectivity.

## Day 2 — Database and authentication

- Create SQLAlchemy models.
- Configure Alembic.
- Create initial migrations.
- Implement registration and login.
- Implement JWT authentication.

Deliverable: Authenticated application with workspace foundations.

## Day 3 — Document ingestion

- Implement document upload.
- Add PDF, DOCX, TXT and Markdown extraction.
- Add file validation.
- Store metadata.

Deliverable: Upload and extract documents.

## Day 4 — Chunking

- Implement text cleaning.
- Implement token-aware chunking.
- Preserve document metadata.
- Test chunk quality.

Deliverable: Structured document chunks.

## Day 5 — Embeddings and Qdrant

- Integrate Sentence Transformers.
- Generate embeddings.
- Configure Qdrant.
- Store vectors and metadata.
- Implement indexing and deletion.

Deliverable: Searchable vector knowledge base.

## Day 6 — Semantic search

- Generate query embeddings.
- Implement Qdrant retrieval.
- Return top-K results.
- Display source metadata.

Deliverable: Working semantic search.

## Day 7 — BM25 and hybrid retrieval

- Implement BM25.
- Implement Reciprocal Rank Fusion.
- Merge dense and sparse candidates.
- Compare search outputs.

Deliverable: Hybrid retrieval.

## Day 8 — Reranking

- Integrate cross-encoder.
- Rerank hybrid candidates.
- Build context selection.
- Measure retrieval latency.

Deliverable: Advanced retrieval pipeline.

## Day 9 — Gemini integration

- Configure Gemini client.
- Implement answer generation.
- Add prompt templates.
- Add evidence-grounding instructions.

Deliverable: Basic RAG question answering.

## Day 10 — Citations and debugging

- Implement citation mapping.
- Verify source locations.
- Add insufficient-evidence handling.
- Implement debugging workflow.

Deliverable: Grounded answers with source references.

## Day 11 — Codebase intelligence

- Parse Python files using AST.
- Extract functions and classes.
- Preserve line numbers.
- Index code chunks.
- Enable code-related questions.

Deliverable: Python codebase understanding.

## Day 12 — Evaluation

- Create benchmark questions.
- Implement Recall@K.
- Implement Precision@K.
- Implement MRR.
- Compare retrieval strategies.
- Record actual results.

Deliverable: Evaluation engine.

## Day 13 — Frontend

- Build dashboard.
- Build document management.
- Build chat.
- Display citations.
- Integrate backend APIs.

Deliverable: Usable frontend.

## Day 14 — Integration and final validation

- Test complete user workflows.
- Fix major bugs.
- Verify workspace isolation.
- Prepare README.
- Add architecture diagrams.
- Prepare demonstration.
- Review interview questions.

Deliverable: Demonstrable NEXUS AI MVP.

---

# 13. FEATURES DEFERRED BEYOND THE MVP

Do not attempt all of these during the first two weeks.

Potential future enhancements:

1. GitHub repository integration.
2. Automatic repository synchronization.
3. JavaScript, TypeScript and SQL code intelligence.
4. Database schema dependency analysis.
5. Incident report intelligence.
6. Advanced LangGraph orchestration.
7. Multi-user collaborative workspaces.
8. Role-based access control beyond basic ownership.
9. Background job processing with Celery and Redis.
10. Query caching.
11. Advanced observability.
12. Cloud deployment and scaling.
13. Automated dependency and call-graph analysis.
14. More advanced evaluation and hallucination detection.

Add these only after the core system works.

---

# 14. TESTING STRATEGY

Every module must have tests.

## Backend tests

- Successful registration.
- Duplicate registration.
- Invalid login.
- Unauthorized access.
- Document upload.
- Invalid file upload.
- Empty document.
- Corrupted PDF.
- Chunk generation.
- Embedding generation.
- Vector storage.
- Workspace-isolated search.
- Hybrid retrieval.
- Citation validation.
- LLM provider failure.

## RAG tests

Create queries where:

- Semantic search should work.
- Exact keyword search should work.
- Both retrieval methods should contribute.
- The source does not contain the answer.
- Multiple chunks are relevant.
- Duplicate chunks are returned.
- Technical identifiers are important.

## Integration tests

Verify the complete pipeline:

```text
UPLOAD DOCUMENT
       |
       v
EXTRACT CONTENT
       |
       v
GENERATE CHUNKS
       |
       v
GENERATE EMBEDDINGS
       |
       v
STORE IN DATABASES
       |
       v
SUBMIT QUESTION
       |
       v
HYBRID RETRIEVAL
       |
       v
RERANK RESULTS
       |
       v
GENERATE ANSWER
       |
       v
VERIFY CITATIONS
```

Do not mark a module complete based only on the absence of Python errors.

---

# 15. DEVELOPMENT APPROACH WITH CLAUDE CODE

Claude Code is the primary AI coding assistant.

However, it must not make the developer dependent on generated code.

## Required development cycle

For every module:

1. Understand the problem.
2. Ask Claude to explain the architecture.
3. Review the implementation plan.
4. Implement only the current module.
5. Inspect generated code.
6. Run tests.
7. Investigate failures.
8. Ask Claude to explain important functions.
9. Explain the implementation independently.
10. Record architectural decisions.

## Claude Code rules

- Read CLAUDE.md before development.
- Do not generate the entire application at once.
- Do not modify unrelated files.
- Do not install unnecessary dependencies.
- Explain architectural decisions before coding.
- Write tests with implementation.
- Run tests rather than claiming success.
- Do not invent metrics or results.
- Do not proceed to another module without verification.

## Developer responsibilities

The developer must personally understand:

- API request and response flow.
- Database schema and relationships.
- SQLAlchemy session lifecycle.
- Document ingestion.
- Chunking decisions.
- Embedding generation.
- Vector similarity.
- BM25.
- RRF.
- Cross-encoder reranking.
- Context assembly.
- Prompt construction.
- Citation mapping.
- Retrieval evaluation.
- Error handling and security.

Claude may help implement these components, but the developer must be able to explain them.

---

# 16. INTERVIEW PREPARATION OBJECTIVES

NEXUS AI should be a project that demonstrates knowledge across several engineering areas.

## Python and backend

- OOP.
- Exception handling.
- Dependency injection.
- REST APIs.
- HTTP methods and status codes.
- FastAPI request lifecycle.
- Async versus synchronous programming.
- Database connection pooling.

## Database

- Relational database design.
- Primary and foreign keys.
- Normalization.
- Indexing.
- Transactions.
- SQLAlchemy ORM.
- Database migrations.
- PostgreSQL versus vector databases.

## Machine learning and information retrieval

- What are embeddings?
- How do embedding models work?
- What is cosine similarity?
- What is vector search?
- What is BM25?
- Dense versus sparse retrieval.
- What is hybrid search?
- How does RRF work?
- Bi-encoder versus cross-encoder.
- What is reranking?
- What is chunking?
- How do you evaluate retrieval quality?

## Generative AI

- What is RAG?
- Why use RAG instead of fine-tuning?
- What is context grounding?
- What causes hallucinations?
- How does context assembly work?
- How are citations generated?
- What happens when retrieved evidence is insufficient?

## Software engineering

- Modular monolith architecture.
- Separation of concerns.
- API design.
- Testing.
- Security.
- Error handling.
- Performance trade-offs.
- Git and version control.

## Required interview deliverables

Prepare:

1. A two-minute project introduction.
2. An architecture explanation.
3. A complete document ingestion walkthrough.
4. A complete query-to-answer walkthrough.
5. An explanation of hybrid retrieval.
6. A discussion of RRF and reranking.
7. Actual evaluation results.
8. A discussion of limitations and future improvements.

---

# 17. FINAL PROJECT ACCEPTANCE CRITERIA

NEXUS AI MVP is considered complete only when all essential criteria are demonstrated.

- [ ] FastAPI backend works.
- [ ] PostgreSQL connection works.
- [ ] Database migrations work.
- [ ] User authentication works.
- [ ] Workspace isolation works.
- [ ] Documents can be uploaded.
- [ ] Documents can be extracted.
- [ ] Chunking works.
- [ ] Embeddings are generated.
- [ ] Qdrant indexing works.
- [ ] Semantic retrieval works.
- [ ] BM25 retrieval works.
- [ ] Hybrid retrieval works.
- [ ] RRF works.
- [ ] Reranking works.
- [ ] Gemini answer generation works.
- [ ] Source citations work.
- [ ] Insufficient-evidence handling works.
- [ ] Python code intelligence works.
- [ ] Debugging workflow works.
- [ ] Retrieval evaluation works.
- [ ] React frontend works.
- [ ] Complete user workflow is tested.
- [ ] README and architecture documentation are complete.
- [ ] Developer can independently explain the system.

---

# 18. DEFINITION OF SUCCESS

The purpose of NEXUS AI is not to create another generic chatbot that accepts PDFs and generates summaries.

The objective is to demonstrate practical engineering ability by building a system that combines:

- Full-stack application development.
- Backend architecture.
- Relational database engineering.
- Vector database integration.
- Information retrieval.
- Machine learning embeddings.
- Advanced RAG.
- LLM integration.
- Source-code intelligence.
- Evaluation and testing.
- Security and data isolation.

The final application should demonstrate a complete engineering workflow:

**Ingest knowledge → Understand and index it → Retrieve relevant evidence → Rank evidence → Generate an answer → Cite the source → Measure quality.**

The developer should be able to explain not only what the system does, but why every major component exists, how information moves through it, what alternatives were considered, and where the system's limitations are.

**The ultimate goal: Build NEXUS AI, understand NEXUS AI, and be able to defend its architecture and implementation in a technical interview.**