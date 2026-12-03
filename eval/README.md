# Evaluation

| File | Purpose |
|---|---|
| `build_questions.py` | Source of truth for the hand-written questions. `python -m eval.build_questions` writes `questions.jsonl` |
| `questions.jsonl` | 76 questions: `id, question, expected_domain, expected_source_ids, answerable, split` |
| `run.py` | `python -m eval.run` runs every configuration and writes `results-<llm>.json` (`extractive`, `gemini` or `openai`); LLM answers are cached in `.llm_cache.json`; `--tune` runs the dev-only sweeps |
| `report.py` | `python -m eval.report` prints the README tables from a results file |
| `results-<llm>.json` | Summary for `held_out_test`, `dev` and `all`, plus per-question ranks, statuses and citations |

## How the questions were written

Each answerable question was written after reading the indexed text. Its `expected_source_ids` list
every document that contains the answer: some facts appear on several pages, for example the
hostel overview page appears twice on the site. Unanswerable questions (10) are campus topics the
documents do not cover, such as the hostel WiFi speed or the syllabus of a specific course, so the
correct behaviour is to decline.

`expected_domain` is the domain a student would think of, not the domain of the source document.
"What is the hostel fee?" is `hostel` even though the answer sits in the fee-structure page
(filed under `policy`). That mismatch is real and is part of what the routing ablation measures.

## Held-out split

Every 5th answerable and every 5th unanswerable question is `test` (15 of 76, about 20%). The
classifier keyword lists and seed questions were written before the evaluation set. The threshold,
soft-routing boost and default classifier were picked on the `dev` split only (`python -m eval.run --tune`). The README reports `test`
first and `all` second.

## Metrics

* **Intent accuracy**: predicted domain == `expected_domain`, over all questions.
* **hit@1 / hit@k / MRR**: over answerable questions, based on the rank of the first retrieved chunk
  whose document is in `expected_source_ids`. k = `TOP_K` (4).
* **Citation correctness**: the system answered (no refusal) **and** at least one citation in the
  answer points to an expected source.
* **Refusal accuracy**: the share of unanswerable questions that got a "not found" or a guard refusal.
* **False refusals**: the share of answerable questions that were declined.
* **Latency**: wall-clock time for the full pipeline per question, median and p95 (local CPU).

## Configurations

`no_routing` searches all domains. `*_hard` filters Chroma to the predicted domain. `*_soft` searches
everywhere and adds `DOMAIN_BOOST` to chunks in the predicted domain. `oracle_*` use the true domain:
an upper bound that shows how much routing could help with a perfect classifier.
