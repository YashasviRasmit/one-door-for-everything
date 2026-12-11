# One Door for Everything

**An AI assistant that answers Bennett University students' questions about academics, hostel,
placements and policies, using only official university documents and citing the exact page.**

Students hunt through dozens of PDFs and web pages for answers like *"what attendance do I need?"* or
*"do I get my fee back if I withdraw?"*. One Door indexes 112 public university documents (plus one student-run index of past papers): the exam
manual, ordinances, the programme structures (semester-wise course lists) of 26 degree programmes, exam forms and date sheet, placement and internship policies, hostel notices,
fee and refund policies, committee orders, all 9 schools, the university leadership, campus dining,
and a directory of 420 faculty built from their official profile pages. It retrieves the relevant
passages and answers in a sentence or two with citations. A PDF citation opens the document inside
the app, at the cited page, with the supporting sentence highlighted. When an answer cites a web
page that links to an official PDF (a form, a manual, an office order), the PDF is offered next to
the answer and opens in the same viewer. When the documents don't cover a question, it says so
instead of guessing, and links the closest official documents so the student still has somewhere
to go. It runs fully offline
with free local models. An OpenAI or Gemini key turns on an LLM writer.

![Chat screenshot](docs/screenshot-chat.jpg)

> Unofficial student project. Not affiliated with or endorsed by Bennett University. Every
> document is a public page or PDF from bennett.edu.in, fetched with `robots.txt` respected. The one
> exception is [bupyqs.vercel.app](https://bupyqs.vercel.app/), a student-run index of B.Tech CSE
> previous year question papers, added so PYQ questions link there; its title marks it unofficial.

---

## Results (real numbers from [`eval/results-extractive.json`](eval/results-extractive.json) and [`eval/results-gemini.json`](eval/results-gemini.json))

The evaluation has 76 hand-written questions (68 answerable, 8 unanswerable, at least 16 per
domain). Each question lists the document that answers it. 15 questions (20%, stratified) are
**held out**: every setting (threshold, boost, classifier, hybrid search, query rephrasing) was chosen on the other 61
(the *dev* split).

**Configuration:** local `all-MiniLM-L6-v2` embeddings with BM25 hybrid re-ranking, the extractive
answerer (no LLM), k = 4, threshold 0.48. Hybrid re-ranking applies to the unrouted search only, so
the routed rows below are plain vector search.

**Held-out test (15 questions: 13 answerable, 2 unanswerable)**
Intent accuracy: keyword **93.3%**, embedding **80.0%**

| Configuration | hit@1 | hit@4 | MRR | Citation correct | Refusal acc. | False refusals |
|---|---:|---:|---:|---:|---:|---:|
| **No routing** (search all domains, hybrid): *shipped default* | 84.6% | 100.0% | 0.897 | 76.9% | 0.0% | 15.4% |
| Keyword intent → hard domain filter | 84.6% | 100.0% | 0.910 | 76.9% | 0.0% | 15.4% |
| Embedding intent → hard domain filter | 76.9% | 84.6% | 0.795 | 61.5% | 0.0% | 15.4% |
| Keyword intent → soft boost | 69.2% | 92.3% | 0.795 | 76.9% | 0.0% | 15.4% |

**All 76 questions** (larger sample; includes the dev questions used for tuning)
Intent accuracy: keyword **84.2%**, embedding **81.6%**

| Configuration | hit@1 | hit@4 | MRR | Citation correct | Refusal acc. | False refusals | p50 / p95 latency |
|---|---:|---:|---:|---:|---:|---:|---:|
| **No routing** (search all domains, hybrid): *shipped default* | **89.7%** | 95.6% | **0.922** | 86.8% | 25.0% | 5.9% | 286 / 507 ms |
| Keyword intent → hard domain filter | 80.9% | 91.2% | 0.853 | 83.8% | 37.5% | 5.9% | 294 / 527 ms |
| Embedding intent → hard domain filter | 76.5% | 83.8% | 0.794 | 76.5% | 37.5% | 8.8% | 314 / 590 ms |
| Keyword intent → soft boost (+0.02) | 80.9% | 92.6% | 0.860 | 85.3% | 25.0% | 5.9% | 319 / 585 ms |
| *True domain → hard filter (upper bound for routing)* | *85.3%* | *95.6%* | *0.897* | *88.2%* | *37.5%* | *5.9%* | 288 / 548 ms |

### What the ablation shows

* **Routing by a predicted intent did not help.** On all 76 questions, filtering to the keyword
  classifier's domain gives lower hit@1 (79.4% vs 89.7%), hit@4 (91.2% vs 95.6%) and citation
  correctness (83.8% vs 86.8%) than searching everything with hybrid re-ranking. On the held-out
  split the two tie on hit@1 and citation correctness.
* **Hybrid search beats even perfect routing on ranking.** Filtering by the *true* domain (plain
  vector search) reaches 83.8% hit@1; hybrid search over every domain reaches 89.7%. Routing on
  its own was worth up to 6 pp hit@1 over plain vector search, but the classifiers lose that gain
  because they are 82–84% accurate and the four domains overlap. For example, *"What is the hostel fee?"* is a hostel question, but the answer is on the
  fee-structure page, which is filed under policy.
* **So the shipped default searches every domain.** The intent classifier still runs: it labels each
  answer in the UI and can be switched on with `USE_INTENT_FILTER=true`.
* **Refusal is the weak spot without an LLM.** A similarity threshold refuses only 25% of
  unanswerable questions (2 of 8) while keeping false refusals at 5.9%, because unanswerable questions score
  about as high as answerable ones. The LLM run below fixes this.

### With an LLM writer: extractive vs Gemini

Same retrieval (no routing, hybrid, k = 4, threshold 0.48), so hit@k is unchanged. Only the answer
writer differs. Gemini is `gemini-3.5-flash-lite` at temperature 0, on the free tier. It may reply
`NOT_FOUND` when the passages don't answer the question. Each passage it sees is extended with the
next chunk of the same document (`NEIGHBOR_CHUNKS=1`).

| Answer writer | Split | Citation correct | Refusal acc. | False refusals | p50 / p95 latency |
|---|---|---:|---:|---:|---:|
| Extractive (no LLM) | held-out (15) | 76.9% | 0.0% | 15.4% | 224 / 379 ms |
| **Gemini** | held-out (15) | **84.6%** | **100.0%** | 15.4% | 3534 / 5363 ms |
| Extractive (no LLM) | all (76) | 86.8% | 25.0% | 5.9% | 286 / 507 ms |
| **Gemini** | all (76) | **89.7%** | **87.5%** | 7.4% | 1354 / 5072 ms |

* **Gemini refuses 7 of the 8 unanswerable questions** (2 of 2 held out), compared with 25%
  for the threshold alone. The eighth is the syllabus question described under programme structures. It no longer quotes the nearest but irrelevant passage.
* **Its citations are right when it answers:** 61 of the 63 answered questions cite the expected
  document (11 of 11 held out).
* **The cost is some over-caution.** Gemini declines 5 of 68 answerable questions (7.4%), one
  more than the extractive writer (4) since the programme structures were added (below). Before the
  question rewrite (below) it declined 7.
* **Why it declined, and the fix** (measured on the earlier 34-document index). On the dev split,
  I read each decline. Most were not Gemini
  being strict: the chunk it got really did not contain the answer. It was cut mid-sentence just
  before the amount, it was a bare section heading, or it came from the right document but the
  wrong part of it. Two were genuinely over-strict ("disabled" students vs "visually impaired").
  Appending each passage's next chunk fixed 3 of the 8 dev declines and cost no refusals. Over
  all 76 questions, false refusals fell from 16.7% to 10.6%, and from 23.1% to 15.4% held out.
  The rest are retrieval misses (the placement policy is never retrieved for a CGPA question),
  which a better retriever has to fix, not the writer.
* **Latency:** about 1.3 s median per answer on the free tier, against 0.16 s locally.
* **What I tuned:** the threshold (0.48), the prompt wording, `NEIGHBOR_CHUNKS` and hybrid search
  were chosen on the dev split only. One real bug turned up and was fixed: Gemini writes grouped citations like
  `[1, 2]`, which the parser originally dropped.

### Growing the index from 34 to 86 documents

The second data pass added the 9 school pages, the leadership pages, a faculty directory per
school, campus dining pages, exam forms and the April–May 2026 date sheet, and the anti-ragging and
ICC office orders. The same 76 questions were re-run. What changed, all of it reported:

* **One retrieval regression, on the held-out split, then a general fix.** For *"Whom should I
  contact for engineering placements?"* the engineering faculty directory outranked the
  placement-cell contact page, which dropped to rank 7 although it literally says "Engineering
  Placements". The embedding model matches the word "engineering", which the directory repeats
  on every line, and gives little weight to the exact phrase. That one question caused every
  held-out drop: hit@1 76.9% → 69.2%, hit@4 100% → 92.3%, and Gemini's held-out false refusals
  15.4% → 23.1%.
* **The fix: hybrid search, decided on the dev split.** The top 20 vector candidates are re-ordered
  by reciprocal rank fusion of their vector rank and their BM25 keyword rank (standard settings:
  RRF k = 60, BM25 k1 = 1.5, b = 0.75; none tuned). The refusal threshold still uses the best raw
  vector score, so refusals are unchanged. On **dev**, with Gemini: citation correctness 85.2% →
  88.9%, false refusals 9.3% → 7.4%. Extractive on dev: hit@1 83.3% → 90.7%, MRR 0.884 → 0.926,
  but one question (*"How many minutes before the exam should I be seated?"*) left the top 4
  (hit@4 96.3% → 94.4%). Held out, Gemini is back to 84.6% citation correctness and 15.4% false
  refusals, and now cites the placement-cell page for this question. The extractive writer still
  quotes the faculty directory for it. Caveat: I knew about this held-out question when I chose
  the fix, so its held-out gain is less independent than the rest.
* **Three labels updated, because the new documents answer them.** *"Who is the current Dean of
  Academic Affairs?"* was an unanswerable question and is now answered by the leadership pages, so
  it is now answerable (hence 67 answerable and 9 unanswerable). The new Re-evaluation Form PDF and
  the Hangout Joints page were added as accepted sources for the re-evaluation and food-outlet
  questions. The diff is in [`eval/questions.jsonl`](eval/questions.jsonl).
* **One bug found and fixed.** Site menus are stripped from web pages when a line repeats on 30%
  of them. With 55 pages instead of 23, the residential-services menu (on about 15 pages) fell
  under that share and leaked into the laundry and transport chunks, which made three questions
  fall below the threshold. The share is now capped at 7 pages (the old threshold). The original
  documents produce the same text as before, apart from four single-word lines.
* **Not measured:** the eval has no questions about faculty, leadership or schools yet, so the new
  coverage is shown only by spot checks (for example, *"Who is the HOD of mathematics?"* and *"Who
  teaches cryptography?"* now answer with the right people and cite the faculty directories).

### Never a dead end: shorthand, rephrasing and closest documents

A student asked *"Can I get NOC after having an internship?"* and got "not in the official
documents". The internship policy does answer it, in other words: self-arranged internships need
"the written consent of the Dean". The documents never say "NOC", and the embedding model did not
connect the two. Chunking was not the cause. Chunks are made by a recursive splitter (700
characters along paragraph and sentence boundaries), not by semantic chunking, and the right chunk
was in the index. A miss of this kind is a vocabulary gap, which better chunk boundaries cannot
close. Three changes:

* **Student shorthand glossary** ([`app/glossary.py`](app/glossary.py)). About 30 campus
  abbreviations (NOC, HOD, CGPA, COE, PPO, mess…) get their official wording appended to the
  *search* query; the answer writer still sees the student's own question. The list was written as
  general campus vocabulary, not from the eval questions. It moves no eval metric (only two eval
  questions use any of these words, and their ranks are unchanged); it is what fixes the NOC
  question.
* **Rephrase and search again** (LLM only). When the best match is weak (below 0.48), Gemini
  rewrites the question in the formal wording such documents use and the search runs again. The
  stronger of the two searches is kept, since both are scored by the same embedding model.
* **Closest documents on a miss.** A "no direct answer" reply now lists up to three of the closest
  official documents (PDFs open at the page), or says plainly that the topic isn't covered when
  nothing is close.

Measured with Gemini, same retrieval otherwise, decided on the dev split:

| Gemini, no routing | Split | Citation correct | Refusal acc. | False refusals | hit@1 |
|---|---|---:|---:|---:|---:|
| Before | dev (61) | 87.3% | 100.0% | 9.1% | 90.9% |
| Glossary | dev (61) | 87.3% | 100.0% | 9.1% | 90.9% |
| **Glossary + rephrasing** | dev (61) | **90.9%** | 100.0% | **5.5%** | 89.1% |
| Before | held-out (15) | 84.6% | 100.0% | 15.4% | 84.6% |
| **Glossary + rephrasing** | held-out (15) | **92.3%** | 100.0% | **7.7%** | 84.6% |

* **One cost:** hit@1 on dev fell from 90.9% to 89.1%. *"How much is the one-time registration
  fee?"* used to be refused; the rephrased search now answers it and cites the fee-structure page,
  but ranks that page second, not first. Rephrasing adds one LLM call, only when the first search
  is weak.
* **Lowering the threshold was tried first and rejected.** On dev, 0.40 and 0.30 cut false
  refusals too (9.1% → 5.6%) but let an unanswerable question through (refusal 100% → 85.7%), so
  the threshold stays at 0.48.
* **One label corrected, with evidence.** *"Can I keep a pet in my hostel room?"* was labelled
  unanswerable. Rephrasing found the answer: the First Ordinance (p. 44) and its 2019 amendment
  (p. 42) say "No student is allowed to engage private servant or keep pets." It is now answerable
  (hence 68 answerable and 8 unanswerable), and every number above uses the corrected label,
  including the "before" rows.

### Programme structures: "how many subjects are in the first semester?"

The index had no curriculum at all, so this was always "not found". Each programme page on
bennett.edu.in links an official programme-structure PDF. The newest one for each of 26 programmes
(B.Tech CSE, AI, ECE, Mechanical, Biotech, Engineering Physics, BCA, BBA, B.Com, BA JMC, B.Des, BA
LLB, BBA LLB, MBA, MCA, M.Tech, LLM and others) is now indexed, fetched by the same script with
`robots.txt` respected. The B.Des PDF is a scan and goes through the OCR step.

* **Only the course tables of long books are indexed.** Some PDFs are books: the semester tables,
  then a syllabus for every course. A new optional `max_page` in the manifest indexes only the
  opening pages (8 to 25, chosen by reading each PDF) so the tables are not buried. The whole PDF
  is still saved and opens in the viewer, and citations keep the real page numbers. The 508-page
  B.Tech CSE 2025-29 syllabus booklet was left out; the programme structure for the 2026-30 batch
  covers the same question.
* **"First semester" vs "Semester I".** With the PDFs indexed, *"How many subjects are there in the
  first semester?"* still retrieved Semester VII and VIII tables: MiniLM does not link "first" to
  "I". The glossary now adds the curricula's wording for ordinal semesters (*first sem*, *1st
  semester*, *sem 2*, *Semester III* become "Semester I, Semester 1, first semester" and so on),
  for the search only, like the other shorthand.
* **Spot checks, not eval questions:** *"What subjects are taught in the first semester of B.Tech
  CSE?"* lists the 7 courses of the 2026-30 structure. *"How many subjects are there in the first
  semester?"* answers per programme (for example BA LLB: 6 courses, checked against the PDF).
  *"How many credits is the first semester of MBA?"* answers 22. No eval questions were added for
  this.

Re-run on the same 76 questions (Gemini, no routing):

| Gemini, no routing | Split | Citation correct | Refusal acc. | False refusals | hit@1 |
|---|---|---:|---:|---:|---:|
| Before | dev (61) | 90.9% | 100.0% | 5.5% | 89.1% |
| With programme structures | dev (61) | 90.9% | **83.3%** | 5.5% | 89.1% |
| Before | held-out (15) | 92.3% | 100.0% | 7.7% | 84.6% |
| With programme structures | held-out (15) | **84.6%** | 100.0% | **15.4%** | 84.6% |

Each change is one question, and both are reported rather than tuned away:

* **Dev, refusal 100% to 83.3%.** *"What is the exact syllabus of the Data Structures course in
  B.Tech CSE?"* is labelled unanswerable. Gemini now answers that the course is "Data Structures
  using C++", Semester 3, 4 credits, and says the documents do not cover its syllabus. That is
  true, but it is not the refusal the label asks for, so it counts as a miss. The label stays.
* **Held-out, one more false refusal.** *"What scholarship can a B.Tech CSE applicant get with a
  JEE Main score of 92?"* still retrieves only the scholarships page, but a different set of its
  chunks: 26 more documents change BM25's term statistics, and "B.Tech CSE" now appears in many of
  them. Gemini declines with the new set. It is a held-out question, so nothing was changed for it.
* **Extractive writer: no quality metric changed** on either split. Latency did: p50 158 to 286 ms
  and p95 308 to 507 ms over all questions, re-measured on an idle machine (2,836 chunks instead
  of 2,235).
* **Tried and dropped:** a prompt rule telling the writer to answer per programme when the
  question doesn't name one. The glossary alone fixed the question, so the rule was removed.

Reproduce: `make ingest && make eval` (about 2 minutes on a laptop CPU without a key).
`python -m eval.report [extractive|gemini]` prints these tables from the JSON.

---

## Architecture

```mermaid
flowchart LR
    Q[Student question] --> G{Guard<br/>empty · abuse ·<br/>prompt injection · off-topic}
    G -- rejected --> R1[Polite refusal]
    G -- ok --> I[Intent classifier<br/>keyword or embedding<br/>academics · hostel · placements · policy · other]
    I --> S[(ChromaDB<br/>2,840 chunks<br/>113 documents)]
    S -->|top 20 by vector, re-ranked<br/>with BM25 → top-k = 4| T{Best similarity<br/>≥ threshold?}
    T -- no --> R2["No direct answer +<br/>closest official documents"]
    T -- yes --> A[Answer writer<br/>LLM: OpenAI / Gemini<br/>or extractive fallback]
    A --> C[Answer + inline citations 1, 2<br/>→ title · page · URL<br/>+ official PDFs the cited pages link to]
```

| Step | Where | What it does |
|---|---|---|
| Fetch | [`scripts/fetch_sources.py`](scripts/fetch_sources.py) | Downloads 77 public pages/PDFs and checks `robots.txt` before each one. Writes [`data/sources.yaml`](data/sources.yaml). `--only-missing` fetches new entries and leaves the rest untouched |
| Faculty | [`scripts/fetch_people.py`](scripts/fetch_people.py) | Reads the site's faculty sitemap, fetches all 420 profile pages (`robots.txt` checked, one request a second, cached) and writes one Markdown directory per school: name, designation, department, research areas and profile link, with deans and HoDs listed first. Personal emails are left out |
| OCR | [`scripts/ocr_pdfs.py`](scripts/ocr_pdfs.py) | 7 PDFs are scanned images. They are OCR'd locally (RapidOCR) into `*.ocr.json` sidecars, so page numbers are kept |
| Load | [`app/loader.py`](app/loader.py) | PDF (per page), HTML (main content only; the whole page when `<main>` is a stub), Markdown. Strips repeated letterheads and site menus |
| Chunk | [`app/chunking.py`](app/chunking.py) | Recursive splitter, 700 chars / 120 overlap; each chunk is prefixed with its document title |
| Guard | [`app/guard.py`](app/guard.py) | Rule-based checks for empty, abusive, prompt-injection and off-topic questions. Runs before any model call |
| Intent | [`app/intent.py`](app/intent.py) | `keyword` (weighted rules) and `embedding` (kNN over hand-written seed questions) behind one interface |
| Retrieve | [`app/retrieval.py`](app/retrieval.py) | Chroma cosine search, top 20 candidates re-ranked with BM25 by reciprocal rank fusion (`HYBRID_SEARCH`). Routing is optional: a *hard* domain filter or a *soft* score boost |
| Answer | [`app/llm.py`](app/llm.py) | OpenAI / Gemini via LangChain, instructed to answer only from the passages, with citations. Offline fallback: an extractive answerer |
| Cite | [`app/citations.py`](app/citations.py) | Maps `[n]` to title, page and URL, drops citation numbers that point at no passage, and uses the passage sentence that best supports each cited claim as the snippet (shown on hover and highlighted in the viewer) |
| Official PDFs | [`app/related.py`](app/related.py) | For a cited web page, lists the indexed PDFs linked from its content (not the site footer), ranked by overlap with the question, so the answer offers the official form or notice instead of only a web link |
| API | [`app/main.py`](app/main.py) | FastAPI: `/api/ask`, `/api/health`, `/api/domains`, `/api/sources`, `/api/sources/{id}/pdf` (stored copy of a PDF, for the viewer), docs at `/docs`. Per-IP rate limit, body-size limit |
| UI | [`frontend/`](frontend/) | React + Vite + TypeScript + Tailwind: chat, citation chips, intent tag, Sources page, and a built-in pdf.js viewer that opens a citation at its page with the supporting sentence highlighted |

`POST /api/ask` → `{"answer", "citations": [{"id","title","url","page","snippet","source_id","official_pdfs"}], "intent", "latency_ms", "status"}`

---

## Run it locally

Requirements: Python 3.11–3.13, Node 20+. The index is built from the committed documents, so no
scraping is needed.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install torch --index-url https://download.pytorch.org/whl/cpu   # small CPU-only build
pip install -r requirements-dev.txt
cd frontend && npm ci && cd ..

make ingest   # build the Chroma index (downloads the 90 MB MiniLM model on first run)
make dev      # API on http://localhost:8000 (docs at /docs), web app on http://localhost:5173
make test     # pytest + vitest
make eval     # writes eval/results-<llm>.json
```

No `make` on Windows? The same tasks run from the repo root with npm. Set up once with
`npm install`, `npm run install:all` (Python and frontend packages) and `npm run ingest`. After
that use `npm run dev`, `npm run test` and `npm run eval`.

### Start and stop the servers

| To | Run (from the repo root) |
| --- | --- |
| Start the API (port 8000) and the web app (port 5173) together | `npm run dev` |
| Start only the API | `npm run api` |
| Start only the web app | `npm run web` |
| Start the API with auto-reload on code changes | `npm run api:watch` (with `npm run web` in another terminal) |
| Check the API | `curl http://127.0.0.1:8000/api/health` should print `{"status":"ok",...}` |
| Check the web app | `curl -I http://localhost:5173` should print `200 OK` |
| Stop | **Ctrl+C** in the terminal that runs it (answer **Y** if Windows asks *Terminate batch job*), or close that terminal |

- **Wait for the API.** It needs about 30 s to load its models. Open http://localhost:5173 when
  the API prints `Application startup complete.` The UI also shows *Waiting for the server…*
  and connects once the API is up.
- **One copy at a time.** `npm run dev` first checks whether One Door is already running. If it
  is, `npm run dev` says so and exits instead of failing with port or Vite-lock errors. Use the
  copy that is already running, or stop it before starting a new one.
- **Why `npm run dev` has no auto-reload.** On Windows, uvicorn's reloader sends Ctrl+C to the
  whole console, which stopped both servers. `api:watch` therefore runs in its own terminal,
  never inside `npm run dev`.

**Without an API key** (default): local `all-MiniLM-L6-v2` embeddings plus the extractive answerer,
which quotes the most relevant sentences with citations. Free and offline, and it produced every
number above.

**With an API key**: `cp .env.example .env` and set `OPENAI_API_KEY` (uses `gpt-4o-mini` and
`text-embedding-3-small`) or `GOOGLE_API_KEY` (uses `gemini-3.5-flash-lite` with local embeddings).
Run `make ingest` again after switching embedding models. Each model gets its own Chroma
collection. Everything is configurable in [`.env.example`](.env.example): `LLM_PROVIDER`,
`LLM_MODEL`, `TOP_K`, `SCORE_THRESHOLD`, `CHUNK_SIZE`, `CLASSIFIER`, `USE_INTENT_FILTER`, …

**Docker (backend):** `docker build -t one-door . && docker run -p 8000:8000 one-door`. The image
builds the index at build time. (The Dockerfile has not been test-built yet.)
**Deploy:** [`render.yaml`](render.yaml) for the API (Render/Railway via the Dockerfile) and
[`frontend/vercel.json`](frontend/vercel.json) for the UI (set `VITE_API_URL` to the API's URL and
`CORS_ORIGINS` to the UI's URL). Nothing is deployed yet.

**Refresh the documents:** `make fetch` (or `python scripts/fetch_sources.py --only-missing` to
fetch only new entries), `python scripts/fetch_people.py` for the faculty directories (about 8
minutes the first time; `--offline` rebuilds from its cache), then `python scripts/ocr_pdfs.py`
(needs `pip install -r requirements-ocr.txt`), then `make ingest`.

---

## Design decisions and trade-offs

* **Chunk size 700 / overlap 120.** University policies are written as numbered clauses of
  roughly 2–6 sentences. 700 characters holds a whole clause and the 120 overlap keeps clauses that
  straddle a boundary. Both are configurable; I did not sweep them because the eval set is small.
* **Title prefix on every chunk.** Short pages lost to long PDFs: *"Who is the Ombudsman?"* missed
  the Ombudsman page even with the right domain. Prepending the document title to each chunk before
  embedding fixed that class of miss (dev hit@4 with no routing rose from 92.5% to 96.2%).
* **Hybrid re-ranking rather than a full hybrid index.** BM25 only re-orders the top 20 vector
  candidates. Refusal therefore keeps one meaning (the best cosine similarity is below 0.48), and
  the change can't make the system answer questions it used to refuse. Reciprocal rank fusion
  needs no score calibration between BM25 and cosine, and its standard constants were used as-is.
* **k = 4.** That fits a cheap LLM's context comfortably. On this corpus hit@4 is already 95.5%, so a
  larger k mostly adds distractors.
* **Threshold 0.48, tuned on dev.** It is the highest value that keeps at least 98% of answerable
  dev questions, and when it was tuned it refused 37.5% of unanswerable dev questions. On the held-out split it
  falsely refused 2 of 13. A raw similarity score is a weak signal for "is this answerable?", so
  with an LLM the threshold only filters obvious misses, and the model's `NOT_FOUND` does the rest.
* **`gemini-3.5-flash-lite` as the Gemini default.** It answered in about 1–2 s.
  `gemini-3.8-flash` took 10–26 s per call, too slow for chat. `gemini-2.0-flash` has been retired.
* **Why domain routing was built, and why it's off by default.** The hypothesis was that searching
  only the predicted domain removes distractors (a hostel question shouldn't match exam rules).
  Routing comes in two flavours: hard filter and soft boost. The ablation above shows the hypothesis
  holds with a perfect classifier but not with mine. The trade-off is explained in the results, and
  routing stays a single flag. It should help more as the corpus grows and the domains separate.
* **Keyword vs embedding classifier.** They tied on dev (82% each). The keyword classifier was
  chosen as the default because it runs in about 0 ms and its mistakes are easy to explain. The
  embedding classifier uses kNN over 55 hand-written seed questions
  ([`app/intent_seeds.py`](app/intent_seeds.py)), which beat a single centroid per domain.
* **Guard before models.** Prompt-injection and abuse checks are regexes. They are cheap and
  testable, they cost no API calls, and the LLM prompt separately tells the model to treat
  passages as data, not instructions.
* **Extractive fallback.** It lets the system run, and be evaluated, with no key and no cost. It
  never makes anything up, but its answers are quotes, not summaries.

## Limitations and next steps

* **Small eval set.** The held-out split has 13 answerable questions, so one question moves a metric
  by 7.7 pp. Read the all-questions table for trends and the held-out table for honesty.
* **Refusals vs over-caution.** Without an LLM, only 25% of unanswerable questions are refused.
  With Gemini, refusals reach 87.5% (7 of 8; see the syllabus question above) and 7.4% of answerable questions are declined. Also, 8
  unanswerable questions is a small sample for a 100%, and the eval has no questions written in
  student shorthand, so the glossary's effect is shown only by spot checks. Next: add 10–20 more
  unanswerable questions and a set of slang/abbreviation questions.
* **Embedding model.** MiniLM gives 0.41–0.46 similarity for paraphrases like *"Is it compulsory to
  accept the first job offer?"*, below the threshold, even though the right page is retrieved.
  Hybrid re-ranking fixes ordering but not this, because refusal still uses the vector score.
  Next: compare `text-embedding-3-small` or a stronger local model (e.g. `bge-small`).
* **Hybrid only re-orders the vector top 20.** A chunk the embedding misses entirely cannot be
  rescued by BM25. Searching BM25 over the whole index would need a refusal rule that does not
  rely on the vector score.
* **Routing.** Possible improvements: an LLM classifier with a fixed label set, multi-label intents
  (fees belong to both hostel and policy), or routing only when the classifier is confident.
* **Coverage.** Thin public pages (the grievance portal) contain little text, and the hostel rules
  exist only as two notices. Anything behind the student login (ERP, LMS) is out of scope by design.
* **No food menus.** The university publishes no menus or price lists for the dining hall or the
  outlets (Domino's, Southern Stories, Maggi Point, Snap Eats), only which outlets exist. Menus on
  review sites are anecdotal and unofficial, so they are not indexed. A menu PDF from the dining
  office can be added to `data/sources.yaml` like any other document.
* **Faculty directories are compiled, not published.** The university has no single directory, so
  [`scripts/fetch_people.py`](scripts/fetch_people.py) builds one from the official profile pages.
  It is only as current as those pages: 9 people sit outside the 9 schools (a centre, staff, or no
  school given), and departments are often blank.
* **Bigger index, new distractors.** The faculty directories are long lists that can outrank a
  short page. Hybrid search fixed the case the eval caught, but the extractive writer still quotes
  the directory there. Next: add eval questions for the new content.
* **OCR noise.** Some words in the scanned PDFs run together (`AttendanceRequirements`,
  `DrawingforDesigners` in the B.Des curriculum).
* **Curricula: gaps and page citations.** No programme-structure PDF was found for BCA, B.Sc, M.Sc
  or MCA in AI, the integrated MBA or the 5-year integrated programmes, and most PDFs cover one
  batch, so a student from another batch may have a different structure. A passage is extended
  with the start of the next page, but its citation names only the first page, so a table that
  runs onto the next page can be cited one page early. Next: cite both pages when a passage spans
  two.
* **Partial answers to unanswerable questions.** Asked for a syllabus that is not indexed, Gemini
  states what the curriculum does say and that the syllabus is not covered, instead of refusing.
* **Freshness.** Documents are dated by `fetched_at` in the manifest. Re-run `make fetch` each
  semester.

## Project layout

```
app/            FastAPI backend: loader, chunking, guard, intent, retrieval, llm, citations, pipeline
data/           sources.yaml manifest + raw/ (fetched pages and PDFs, OCR sidecars)
eval/           questions.jsonl (+ build_questions.py), run.py, report.py, results-<llm>.json
frontend/       React + Vite + TypeScript + Tailwind UI (Vitest tests)
scripts/        fetch_sources.py, fetch_people.py, ocr_pdfs.py
tests/          pytest: loader, chunker, guard, classifiers, retrieval filter, citations, pipeline, API
```

Built with FastAPI, LangChain, ChromaDB, sentence-transformers, React and Tailwind. Licensed MIT
for the code. The university documents remain the property of Bennett University.
