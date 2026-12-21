# One Door for Everything

**An AI assistant that answers Bennett University students' questions about academics, hostel,
placements and policies, using only official university documents and citing the exact page.**

Students hunt through dozens of PDFs and web pages for answers like *"what attendance do I need?"* or
*"do I get my fee back if I withdraw?"*. One Door indexes 139 public university documents (plus one student-run index of past papers): the exam
manual, ordinances, the academic calendar, the programme structures (semester-wise course lists) of 26 degree programmes, exam forms and date sheet, placement and internship policies, placement statistics, hostel notices,
fee, refund and scholarship policies, the admissions FAQ, committee orders, all 9 schools, the university leadership, campus dining, transport, sports and clubs,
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

**Configuration:** local `BAAI/bge-small-en-v1.5` embeddings, the top 20 vector candidates re-ordered
by BM25 (hybrid) and then by a local cross-encoder (`cross-encoder/ms-marco-MiniLM-L-6-v2`), which
also decides refusals (best cross-encoder score below −2.0). Extractive answerer (no LLM), k = 4.
Hybrid search and the cross-encoder apply to the unrouted search only, so the routed rows below are
plain vector search with a cosine threshold of 0.62.

**Held-out test (15 questions: 13 answerable, 2 unanswerable)**
Intent accuracy: keyword **93.3%**, embedding **93.3%**

| Configuration | hit@1 | hit@4 | MRR | Citation correct | Refusal acc. | False refusals |
|---|---:|---:|---:|---:|---:|---:|
| **No routing** (search all domains, hybrid + reranker): *shipped default* | 92.3% | 100.0% | 0.962 | 92.3% | 100.0% | 7.7% |
| Keyword intent → hard domain filter | 100.0% | 100.0% | 1.000 | 100.0% | 0.0% | 0.0% |
| Embedding intent → hard domain filter | 100.0% | 100.0% | 1.000 | 100.0% | 0.0% | 0.0% |
| Keyword intent → soft boost | 100.0% | 100.0% | 1.000 | 100.0% | 0.0% | 0.0% |

**All 76 questions** (larger sample; includes the dev questions used for tuning)
Intent accuracy: keyword **84.2%**, embedding **88.2%**

| Configuration | hit@1 | hit@4 | MRR | Citation correct | Refusal acc. | False refusals | p50 / p95 latency |
|---|---:|---:|---:|---:|---:|---:|---:|
| **No routing** (search all domains, hybrid + reranker): *shipped default* | **89.7%** | **97.1%** | **0.931** | 91.2% | **62.5%** | 2.9% | 829 / 1341 ms |
| Keyword intent → hard domain filter | 82.4% | 91.2% | 0.859 | 89.7% | 12.5% | 0.0% | 394 / 753 ms |
| Embedding intent → hard domain filter | 80.9% | 86.8% | 0.833 | 86.8% | 25.0% | 0.0% | 403 / 799 ms |
| Keyword intent → soft boost (+0.02) | 86.8% | 97.1% | 0.911 | 92.6% | 12.5% | 0.0% | 406 / 796 ms |
| *True domain → hard filter (upper bound for routing)* | *86.8%* | *94.1%* | *0.896* | *92.6%* | *25.0%* | *0.0%* | 379 / 756 ms |

### What the ablation shows

* **Routing by a predicted intent did not help overall.** On all 76 questions, filtering to the keyword
  classifier's domain gives lower hit@1 (82.4% vs 89.7%), hit@4 (91.2% vs 97.1%) and citation
  correctness (89.7% vs 91.2%) than searching everything with hybrid re-ranking. On the 13 held-out
  answerable questions the routed rows win hit@1 by one question (100% vs 92.3%): the unrouted
  search ranks the international fee page above the domestic one for a hostel-fee question.
* **Hybrid search beats even perfect routing on ranking.** Filtering by the *true* domain (plain
  vector search) reaches 86.8% hit@1; hybrid search over every domain reaches 89.7%. Routing on
  its own was worth up to 6 pp hit@1 over plain vector search, but the classifiers lose that gain
  because they are 82–84% accurate and the four domains overlap. For example, *"What is the hostel fee?"* is a hostel question, but the answer is on the
  fee-structure page, which is filed under policy.
* **So the shipped default searches every domain.** The intent classifier still runs: it labels each
  answer in the UI and can be switched on with `USE_INTENT_FILTER=true`.
* **Refusal without an LLM is now usable.** The cross-encoder score refuses 62.5% of unanswerable
  questions (5 of 8) with 2.9% false refusals. The old cosine threshold refused 25% with 5.9% false
  refusals, because unanswerable questions score about as high as answerable ones on similarity.
  The LLM run below closes the rest of the gap.

### With an LLM writer: extractive vs Gemini

Same retrieval (no routing, hybrid + reranker, k = 4). Only the answer writer differs, plus the
question rewrite, which runs only with an LLM. Gemini is `gemini-3.5-flash-lite` at temperature 0, on the free tier. It may reply
`NOT_FOUND` when the passages don't answer the question. Each passage it sees is extended with the
next chunk of the same document (`NEIGHBOR_CHUNKS=1`).

| Answer writer | Split | Citation correct | Refusal acc. | False refusals | p50 / p95 latency |
|---|---|---:|---:|---:|---:|
| Extractive (no LLM) | held-out (15) | 92.3% | 100.0% | 7.7% | 740 / 1066 ms |
| **Gemini** | held-out (15) | **100.0%** | **100.0%** | **0.0%** | 3772 / 5267 ms |
| Extractive (no LLM) | all (76) | 91.2% | 62.5% | 2.9% | 829 / 1341 ms |
| **Gemini** | all (76) | **95.6%** | **100.0%** | **2.9%** | 1873 / 6859 ms |

* **Gemini refuses all 8 unanswerable questions** (2 of 2 held out). Before the reranker it
  refused 7 of 8.
* **Its citations are right:** 65 of the 68 answerable questions are answered citing the expected
  document (13 of 13 held out).
* **Over-caution is down to 2 of 68** answerable questions (2.9%), from 5 (7.4%) before the third
  data pass below.
* **If Gemini fails** (the free tier allows 15 requests a minute), the API now answers with the
  extractive writer from the same passages instead of returning an error. The evaluation turns
  this fallback off, so every Gemini number above is a real Gemini answer.
* **Why it declined, and the fix** (measured on the earlier 34-document index). On the dev split,
  I read each decline. Most were not Gemini
  being strict: the chunk it got really did not contain the answer. It was cut mid-sentence just
  before the amount, it was a bare section heading, or it came from the right document but the
  wrong part of it. Two were genuinely over-strict ("disabled" students vs "visually impaired").
  Appending each passage's next chunk fixed 3 of the 8 dev declines and cost no refusals. Over
  all 76 questions, false refusals fell from 16.7% to 10.6%, and from 23.1% to 15.4% held out.
  The rest are retrieval misses (the placement policy is never retrieved for a CGPA question),
  which a better retriever has to fix, not the writer.
* **Latency:** about 1.9 s median per answer on the free tier, against 0.8 s locally (the
  cross-encoder costs about 0.5 s on a laptop CPU).
* **What I tuned:** the threshold (0.48), the prompt wording, `NEIGHBOR_CHUNKS` and hybrid search
  were chosen on the dev split only. One real bug turned up and was fixed: Gemini writes grouped citations like
  `[1, 2]`, which the parser originally dropped.

### Third pass: 140 documents, BGE embeddings and a reranker (Dec 2026)

Spot checks with everyday questions (*"what is the highest package?"*, *"what are the bus
timings?"*, *"when does the next semester start?"*) showed two problems: the answers were not in
the index, and when the Gemini free tier hit its rate limit the API returned an error, so the chat
showed no answer at all. The changes, all chosen on the dev split:

* **27 more official documents** ([`scripts/fetch_sources.py`](scripts/fetch_sources.py), second
  pass): the Academic Calendar 2026-27, the Scholarship Policy 2026-27, fee-payment notices and
  guide, the admissions FAQ, eligibility and admission process, placement statistics across
  programmes, the bus-route page, sports, gym, pool, clubs, the international office and five
  programme pages. Two are scanned and were OCR'd.
* **Tried and dropped: the per-school rulebooks (2017–2022).** With nine of them indexed, dev hit@1
  fell from 90.9% to 76.4%: they outranked the Examination Manual 2024-25 for general questions and
  would have answered a B.Tech student with one programme's (or an outdated) rule.
* **`bge-small-en-v1.5` instead of `all-MiniLM-L6-v2`**, same size class, run locally with its
  query instruction. Dev, extractive, same 143-document index: hit@4 92.7% → 96.4%, MRR 0.874 →
  0.897.
* **A cross-encoder reranker** over the 20 hybrid candidates: dev hit@1 83.6% → 89.1%, hit@4
  96.4% → 98.2%, MRR 0.897 → 0.929 (on the final 140 documents: 90.9%, 98.2%, 0.942). A larger
  reranker (`bge-reranker-base`, 1.1 GB) was not tried: its download kept failing.
* **The cross-encoder decides refusals.** On dev, every answerable question scores at least −0.82
  and three of the six unanswerable ones score −3.75 or lower, while cosine similarity overlaps
  completely (0.63 vs 0.61). The threshold −2.0 sits between the two. Six unanswerable dev
  questions is a small sample.

| Shipped default, all 76 questions | Citation correct | Refusal acc. | False refusals | hit@1 | hit@4 |
|---|---:|---:|---:|---:|---:|
| Extractive, before (113 docs, MiniLM) | 86.8% | 25.0% | 5.9% | 89.7% | 95.6% |
| Extractive, after (140 docs, BGE + reranker) | 91.2% | 62.5% | 2.9% | 89.7% | 97.1% |
| Gemini, before | 89.7% | 87.5% | 7.4% | 88.2% | 95.6% |
| Gemini, after | 95.6% | 100.0% | 2.9% | 91.2% | 98.5% |

Held out (15), Gemini: citation correctness 84.6% → 100%, false refusals 15.4% → 0%. A spot-check
set of 48 everyday questions (not part of the eval, so not a tuning target) went from 41 to 46
answered with the extractive writer. *"Can I change my branch?"* and *"Can I go home on weekends?"*
stay unanswered or vague because no public document covers them.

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
    I --> S[(ChromaDB<br/>3,738 chunks<br/>140 documents)]
    S -->|top 20 by vector, re-ranked<br/>with BM25, then a cross-encoder → top-k = 4| T{Best cross-encoder<br/>score ≥ threshold?}
    T -- no --> R2["No direct answer +<br/>closest official documents"]
    T -- yes --> A[Answer writer<br/>LLM: OpenAI / Gemini<br/>or extractive fallback]
    A --> C[Answer + inline citations 1, 2<br/>→ title · page · URL<br/>+ official PDFs the cited pages link to]
```

| Step | Where | What it does |
|---|---|---|
| Fetch | [`scripts/fetch_sources.py`](scripts/fetch_sources.py) | Downloads 131 public pages/PDFs and checks `robots.txt` before each one. Writes [`data/sources.yaml`](data/sources.yaml). `--only-missing` fetches new entries and leaves the rest untouched |
| Faculty | [`scripts/fetch_people.py`](scripts/fetch_people.py) | Reads the site's faculty sitemap, fetches all 420 profile pages (`robots.txt` checked, one request a second, cached) and writes one Markdown directory per school: name, designation, department, research areas and profile link, with deans and HoDs listed first. Personal emails are left out |
| OCR | [`scripts/ocr_pdfs.py`](scripts/ocr_pdfs.py) | 10 PDFs are scanned images. They are OCR'd locally (RapidOCR) into `*.ocr.json` sidecars, so page numbers are kept |
| Load | [`app/loader.py`](app/loader.py) | PDF (per page), HTML (main content only; the whole page when `<main>` is a stub), Markdown. Strips repeated letterheads and site menus |
| Chunk | [`app/chunking.py`](app/chunking.py) | Recursive splitter, 700 chars / 120 overlap; each chunk is prefixed with its document title |
| Guard | [`app/guard.py`](app/guard.py) | Rule-based checks for empty, abusive, prompt-injection and off-topic questions. Runs before any model call |
| Intent | [`app/intent.py`](app/intent.py) | `keyword` (weighted rules) and `embedding` (kNN over hand-written seed questions) behind one interface |
| Retrieve | [`app/retrieval.py`](app/retrieval.py) | Chroma cosine search (BGE-small), top 20 candidates re-ranked with BM25 by reciprocal rank fusion (`HYBRID_SEARCH`), then by a local cross-encoder (`RERANKER_MODEL`) whose score also gates refusals. Routing is optional: a *hard* domain filter or a *soft* score boost |
| Answer | [`app/llm.py`](app/llm.py) | OpenAI / Gemini via LangChain, instructed to answer only from the passages, with citations. Offline fallback: an extractive answerer, used with no key and whenever an LLM call fails |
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

make ingest   # build the Chroma index (downloads the BGE-small and reranker models, ~220 MB, on first run)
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

**Without an API key** (default): local `bge-small-en-v1.5` embeddings and cross-encoder plus the extractive answerer,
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
* **Hybrid re-ranking rather than a full hybrid index.** BM25 and the cross-encoder only re-order
  the top 20 vector candidates, so a refusal always means the same thing: nothing among those 20
  scores above the cross-encoder threshold. Reciprocal rank fusion
  needs no score calibration between BM25 and cosine, and its standard constants were used as-is.
* **k = 4.** That fits a cheap LLM's context comfortably. On this corpus hit@4 is already 95.5%, so a
  larger k mostly adds distractors.
* **Refusal threshold, tuned on dev.** The cross-encoder threshold (−2.0) sits between the lowest
  answerable dev score and the next unanswerable one. With the reranker off, a cosine threshold
  (0.62 for BGE-small, 0.48 for MiniLM) is used instead; it is a weak signal for "is this
  answerable?". With an LLM, the model's `NOT_FOUND` catches what the threshold lets through.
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
* **Refusals vs over-caution.** Without an LLM, 62.5% of unanswerable questions are refused.
  With Gemini, all 8 are refused and 2.9% of answerable questions are declined. Also, 8
  unanswerable questions is a small sample for a 100%, and the eval has no questions written in
  student shorthand, so the glossary's effect is shown only by spot checks. Next: add 10–20 more
  unanswerable questions and a set of slang/abbreviation questions.
* **Latency.** The cross-encoder adds about 0.5 s per question on a laptop CPU (p50 0.3 s → 0.8 s
  without an LLM). Next: score fewer candidates, or an ONNX build of the reranker.
* **Free-tier rate limit.** Gemini's free tier allows 15 requests a minute; past that, answers
  fall back to quotes. A paid key or a second provider would remove this.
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
