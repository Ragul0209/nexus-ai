# Demonstration, about 10 minutes

## Before you start

1. Start Docker Desktop and Ollama, then the application (see the [README](../README.md)).
2. Do steps 1, 3 and 5 below once. The first search and the first answer are much slower,
   because the models are downloaded or loaded.
3. Prepare a second account, to show that data is private.
4. Do not wait for answers in silence. One takes about 40 seconds: explain the
   architecture meanwhile, or show a conversation that you saved before.

## The way through the application

| Step | Do this | Say this |
|---|---|---|
| 1. Workspace | Create "NEXUS code" and upload the folder `backend/app` | The 80 files upload in about 10 seconds; a background thread needs about 80 more for the vectors. The status is stored in PostgreSQL, so a restart loses nothing |
| 2. Pieces | Open `app/core/security.py` | Python files are split at functions, not in the middle of them |
| 3. Search | Search `How is a password checked?`, then sort by each method | One search shows the positions of all four methods |
| 4. Exact words | Search `ms-marco-MiniLM-L-6-v2` and sort by "Keywords" | `app/retrieval/reranker.py` is the only file with this name. BM25 puts it first; by meaning it was only number 190 of 458. This is why both are there |
| 5. Chat | Ask `How long is a login token valid?` | The model returns quotes. Our code finds them and works out the lines |
| 6. Citation | Click a source | You can check every source |
| 7. Follow-up | Ask `Which function creates it?` | "Understood as" shows how the question was rewritten for the search |
| 8. No answer | Ask `What is the capital of France?` | It must refuse, although the model knows it: the documents do not say it |
| 9. Debug | Paste the error below | The place is a fact. The causes are ideas, and guesses are marked |
| 10. Benchmark | Open "Benchmark" | Reranking was measured, not assumed. It is better but slower, so only the chat uses it |
| 11. Privacy | Log in with the second account and open the address of the workspace | "Not found": it does not even say that the workspace exists |

An error to paste in step 9:

```text
Traceback (most recent call last):
  File "/srv/nexus/backend/app/services/file_storage.py", line 27, in read_file
    return (settings.STORAGE_DIR / relative_path).read_bytes()
FileNotFoundError: [Errno 2] No such file or directory: 'storage/a1/b2'
```

## If something goes wrong

| Problem | Reason |
|---|---|
| "The AI model..." message | Ollama is not running, or `ollama pull qwen3.5:4b` is missing |
| "Search is unavailable" | Qdrant is not running. Keyword search still works |
| A document stays "waiting" | It is indexed within a minute. The backend log shows errors |
| A weak answer | Say so. Show the source, and what the benchmark says about mistakes |
