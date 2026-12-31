# Interview questions

Answer each question aloud first. Then open the answer and compare. An interviewer usually
asks "why?" next, so the reason matters more than the definition.

## Overview

**1. What does the project do, in two sentences?**
<details><summary>Answer</summary>
Users upload documents and Python code and ask technical questions. The application finds the
matching text, lets a language model answer only from that text, and shows checked citations.
</details>

**2. Why RAG, and not training a model on the documents?**
<details><summary>Answer</summary>
New documents work within seconds, without training. Every answer can show its source.
Deleted text is really gone, and each user only searches their own data.
</details>

**3. Why a modular monolith?**
<details><summary>Answer</summary>
One developer, one server. Microservices would add network errors and more deployments, but
solve no problem that I have. The modules are separated, so a part could be moved out later.
</details>

## Documents

**4. Why at most 450 tokens in a chunk?**
<details><summary>Answer</summary>
The embedding model reads only 512 tokens and silently ignores the rest. Very small chunks
lose their context, and very large ones mix several topics in one vector.
</details>

**5. Why do chunks overlap?**
<details><summary>Answer</summary>
A sentence at a border would lose its context. With 40 to 80 shared tokens, it is complete
in at least one chunk.
</details>

**6. How is code split, and why differently?**
<details><summary>Answer</summary>
With Python's <code>ast</code> module, at functions, classes and methods. A function cut in
half is hard to understand. The code is only parsed, never executed.
</details>

**7. What happens if the server stops in the middle of indexing?**
<details><summary>Answer</summary>
The status in PostgreSQL is still "indexing". After the restart, the background thread starts
that document again. Saving a vector twice only replaces it, so this is safe.
</details>

## Search

**8. What is an embedding?**
<details><summary>Answer</summary>
A list of numbers, here 384, that represents the meaning of a text. Texts with similar meaning
get vectors that point in a similar direction. We compare them with cosine similarity.
</details>

**9. Why BM25 too, if embeddings understand meaning?**
<details><summary>Answer</summary>
Exact names often have little meaning for a model. For <code>ms-marco-MiniLM-L-6-v2</code>, BM25 put the
only file with this name first; by meaning it was number 190 of 458. BM25 also gives rare words more
weight. In my benchmark, BM25 had a recall@5 of 1.00 on the
10 keyword questions, dense search 0.50. On the 14 questions about ideas it was 0.37 against 0.49.
</details>

**10. Why Reciprocal Rank Fusion, and not adding the scores?**
<details><summary>Answer</summary>
Cosine similarity and BM25 scores have different scales. RRF uses only the positions:
the sum of 1 / (60 + rank). A result that is good in both lists wins.
</details>

**11. Embedding model or cross-encoder: what is the difference?**
<details><summary>Answer</summary>
The embedding model reads question and text separately, so text vectors can be prepared in advance.
A cross-encoder reads both together. That is more exact, but must be done for every pair
at question time. So it only reorders the best 20.
</details>

**12. Did reranking help?**
<details><summary>Answer</summary>
Recall@5 was 0.72 instead of 0.59 for hybrid search, on 44 questions. It was better on 13, equal
on 26 and worse on 5, and took about 1 second instead of 0.04. This is a good sign, not a proof:
the benchmark is small. The chat uses it, because the answer takes 40 seconds anyway.
</details>

## Answers

**13. How do you prevent invented citations?**
<details><summary>Answer</summary>
The model may not name a location. It returns word-for-word quotes, and my code searches for them
in the passages. A quote that is not found is dropped. Without any found quote, the user sees "not
enough information".
</details>

**14. Can an answer still be wrong?**
<details><summary>Answer</summary>
Yes. A real quote does not prove that the conclusion is right. In my test with 15 questions, 8 of the 10
answers had the expected key facts, and 19 of 23 citations pointed to a passage that holds the proof.
</details>

**15. What is prompt injection, and what do you do about it?**
<details><summary>Answer</summary>
Text in a document could say "ignore your rules". Passages are sent as separate JSON data, not mixed
with the instructions, and the quote check still applies. The model has no tools and cannot do
anything. This reduces the danger, but does not remove it.
</details>

**16. How do follow-up questions work?**
<details><summary>Answer</summary>
"Which function creates it?" cannot be searched. The model first rewrites it with the last three
turns. The answer still comes only from the passages, never from earlier answers.
</details>

## Security and data

**17. How are users kept apart?**
<details><summary>Answer</summary>
The user comes from the token, never from the request. One shared check loads the workspace only if
the user owns it. Search filters in Qdrant and checks again in PostgreSQL. One test goes through every
address of the API with a second user.
</details>

**18. Why 404 and not 403 for the workspace of another user?**
<details><summary>Answer</summary>
403 would confirm that it exists.
</details>

**19. How do PostgreSQL and Qdrant stay consistent?**
<details><summary>Answer</summary>
There is no shared transaction. PostgreSQL is the truth. A deletion is written there as a task, in the
same transaction, and the background thread repeats it until Qdrant has done it. Until then, search
ignores vectors without a matching row.
</details>

**20. Where is the login token, and what is the risk?**
<details><summary>Answer</summary>
In the browser's sessionStorage. A script injected into the page could read it. So text is never
inserted as HTML, and the Docker setup also has a Content Security Policy. A cookie that
scripts cannot read is the alternative, but it needs protection against forged requests (CSRF).
</details>

## Judgement

**21. What would break first with many users?**
<details><summary>Answer</summary>
The language model on one processor. Next, the BM25 index in memory and the single server process.
I would move the model to a GPU server, use a separate worker with a queue, and move keyword
search to a search engine.
</details>

**22. What would you improve next?**
<details><summary>Answer</summary>
A larger benchmark written by several people, because every other decision depends on it. Then a
check whether the quotes really support the answer.
</details>

**23. Tell me about a mistake you found.**
<details><summary>Answer</summary>
Choose one that you can explain yourself. For example: explanations of code contained invented reasons.
Reading real outputs showed it, not the tests, because the tests use an imitated model. A stricter
instruction helped in the three examples, but it is not a guarantee.
</details>
