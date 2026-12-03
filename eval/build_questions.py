"""Source of truth for the hand-written evaluation set. Writes eval/questions.jsonl.

Each question was written by reading the indexed documents, and lists the source ids
that contain the answer. Unanswerable questions are about campus topics the documents
do not cover, so a correct system should decline them.

Split: every 5th answerable and every 5th unanswerable question is held out as `test` (~20%).
Retrieval settings were tuned on `dev` only; the README reports the `test` numbers.

    python -m eval.build_questions
"""

from __future__ import annotations

import json
from pathlib import Path

# (question, expected_source_ids, answerable)
Item = tuple[str, list[str], bool]

QUESTIONS: dict[str, list[Item]] = {
    "academics": [
        ("Into which year of a programme does lateral entry admission place a student?",
         ["lateral-entry-credit-transfer"], True),
        ("Is lateral entry or credit transfer available for law programmes?",
         ["lateral-entry-credit-transfer"], True),
        ("Can credits I earned at another university be transferred to Bennett?",
         ["lateral-entry-credit-transfer"], True),
        ("When do end-term exams start for final year students in the even semester of 2026?",
         ["examination-department"], True),
        ("Where can I see my end-term examination results?",
         ["examination-department"], True),
        ("Which library management software does the central library use?",
         ["library"], True),
        ("Can I renew or reserve library books from my phone?",
         ["library"], True),
        ("How large is the law library and where is it located?",
         ["library"], True),
        ("What happens to a student caught using unfair means in an examination?",
         ["first-ordinance-2016", "ordinance-amendment-2019", "examination-manual-2024-25",
          "exam-general-instructions"], True),
        ("Can a student who was not allowed to take exams due to shortage of attendance be re-admitted?",
         ["first-ordinance-2016", "ordinance-amendment-2019"], True),
        ("What gold medals does the university award to students?",
         ["first-ordinance-2016", "ordinance-amendment-2019"], True),
        ("When was the odd semester end-term make-up examination held in January 2026?",
         ["examination-department"], True),
        ("Which form do I fill to request re-evaluation of my answer sheet?",
         ["examination-department", "examination-manual-2024-25"], True),
        ("What is the minimum attendance I need in a course?",
         ["examination-manual-2024-25"], True),
        ("What grade do I get in a course if my attendance is below 75%?",
         ["examination-manual-2024-25"], True),
        ("How many grace marks can be given through moderation in a semester?",
         ["examination-manual-2024-25"], True),
        ("Can a visually impaired student get a scribe for exams?",
         ["examination-manual-2024-25", "examination-department"], True),
        ("I lost my ID card before the end-term exams. How do I get a duplicate?",
         ["exam-general-instructions"], True),
        ("How many minutes before the exam should I be seated in the hall?",
         ["exam-general-instructions"], True),
        ("Who is the current Dean of Academic Affairs?", [], False),
        ("What is the exact syllabus of the Data Structures course in B.Tech CSE?", [], False),
        ("How many students failed the December 2025 Physics exam?", [], False),
    ],
    "hostel": [
        ("Are hostel rooms air-conditioned?",
         ["hostels-at-bu", "ac-hostel-blocks", "residential-facilities-overview"], True),
        ("How many students share one hostel room?",
         ["hostels-at-bu", "residential-facilities-overview", "fee-structure-2026-27"], True),
        ("What are the timings of the laundry counter?", ["hostel-laundry"], True),
        ("How many clothes can I give to the laundry in a day?", ["hostel-laundry"], True),
        ("What time is dinner served on campus?", ["hostel-student-life"], True),
        ("How many students can the hostels accommodate in total?",
         ["hostels-at-bu", "residential-facilities-overview"], True),
        ("Are boys and girls housed in separate hostel blocks?",
         ["ac-hostel-blocks", "hostels-at-bu", "residential-facilities-overview"], True),
        ("Is a doctor available at the wellness centre at night?",
         ["wellness-centre", "hostels-at-bu", "residential-facilities-overview"], True),
        ("Do 4th year students have to pay the full year's hostel fee in advance?",
         ["hostel-advance-fee-notice"], True),
        ("Will newly admitted PhD scholars get a hostel room from 2026-27?",
         ["hostel-policy-2026-27"], True),
        ("If I leave the hostel in the middle of the year, do I get a partial refund?",
         ["hostel-policy-2026-27", "hostel-advance-fee-notice"], True),
        ("Is there a shuttle to the metro station on weekends?", ["transportation"], True),
        ("Which food outlets are there on campus besides the dining hall?",
         ["shopping-and-dining", "hostels-at-bu", "residential-facilities-overview"], True),
        ("How many CCTV cameras and security staff does the campus have?",
         ["campus-security"], True),
        ("What is the hostel fee per year for triple occupancy?",
         ["fee-structure-2026-27"], True),
        ("Can I keep a pet in my hostel room?", [], False),
        ("What is the internet speed of the hostel WiFi?", [], False),
        ("How much does the on-campus salon charge for a haircut?", [], False),
    ],
    "placements": [
        ("What minimum CGPA do I need to be eligible for final placements?",
         ["placement-policy-2024-25"], True),
        ("How many companies' selection processes can I attempt before I am removed from placement assistance?",
         ["placement-policy-2024-25"], True),
        ("What happens if I don't apply to three eligible job postings in a row?",
         ["placement-policy-2024-25", "internship-policy-2024-25"], True),
        ("Can I reject my first job offer and wait for a better company?",
         ["placement-policy-2024-25"], True),
        ("If I get a pre-placement offer, can I still sit for other companies?",
         ["placement-policy-2024-25", "internship-policy-2024-25"], True),
        ("What is the dress code on placement days?", ["placement-policy-2024-25"], True),
        ("How much attendance is required in Bennett Finishing School training to be eligible for placements?",
         ["placement-policy-2024-25", "internship-policy-2024-25"], True),
        ("I want to work on my startup instead of placements. Can I defer placements?",
         ["placement-policy-2024-25"], True),
        ("What happens if I skip an interview after being shortlisted?",
         ["placement-policy-2024-25"], True),
        ("Can I join a company early before finishing my final semester?",
         ["placement-policy-2024-25"], True),
        ("How long is the B.Tech internship and in which semester is it done?",
         ["internship-policy-2024-25"], True),
        ("Can I do an internship that I found on my own?",
         ["internship-policy-2024-25", "internship-policy-sol-2024-25"], True),
        ("Does freelancing or work from home count as a valid internship?",
         ["internship-policy-2024-25"], True),
        ("Whom should I contact for engineering placements?", ["placement-cell-contact"], True),
        ("How many internships does the School of Law's IPC help arrange, and for how long?",
         ["internship-policy-sol-2024-25"], True),
        ("Does the university reimburse travel costs for off-campus placement drives?", [], False),
        ("What stipend is guaranteed for every summer intern?", [], False),
    ],
    "policy": [
        ("Is the security deposit refundable, and how much is it?", ["fee-structure-2026-27"], True),
        ("How much is the one-time registration fee?", ["fee-structure-2026-27"], True),
        ("What are the examination charges per academic year?", ["fee-structure-2026-27"], True),
        ("What is the first-year tuition fee for B.Tech Computer Science Engineering?",
         ["fee-structure-2026-27"], True),
        ("By how much can the hostel fee increase every year?", ["fee-structure-2026-27"], True),
        ("What is the national anti-ragging helpline number?", ["anti-ragging"], True),
        ("Who is the university's Ombudsman?", ["ombudsman"], True),
        ("What is the helpline number for prevention of sexual harassment?",
         ["sexual-harassment-grievance"], True),
        ("What scholarship can a B.Tech CSE applicant get with a JEE Main score of 92?",
         ["scholarships"], True),
        ("Does the university website use cookies to track visitors?", ["privacy-policy"], True),
        ("If I withdraw my admission, how is my fee refund calculated?",
         ["fee-refund-policy-2026-27", "first-ordinance-2016", "ordinance-amendment-2019"], True),
        ("Is the Chancellor's Scholarship (Vineet Jain Scholarship) available to everyone who applies?",
         ["scholarships"], True),
        ("What does the university do with the personal information it collects from applicants?",
         ["privacy-policy"], True),
        ("Is ragging treated as a criminal offence?", ["anti-ragging"], True),
        ("Until what date in 2026 can I cancel my admission and still get a full refund?",
         ["fee-refund-policy-2026-27"], True),
        ("How much processing fee is deducted if I withdraw admission in October 2026?",
         ["fee-refund-policy-2026-27"], True),
        ("What do I need to get my caution money or security deposit refunded?",
         ["fee-refund-policy-2026-27"], True),
        ("What is the late fee fine per day for paying semester fees after the deadline?", [], False),
        ("Does the university give education loans directly to students?", [], False),
    ],
}  # fmt: skip


def build() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for domain, items in QUESTIONS.items():
        for i, (question, sources, answerable) in enumerate(items):
            rows.append(
                {
                    "id": f"{domain[:3]}-{i + 1:02d}",
                    "question": question,
                    "expected_domain": domain,
                    "expected_source_ids": sources,
                    "answerable": answerable,
                }
            )
    # Stratified held-out split: every 5th answerable and every 5th unanswerable question.
    for flag in (True, False):
        group = [r for r in rows if r["answerable"] is flag]
        for j, r in enumerate(group):
            r["split"] = "test" if j % 5 == 2 else "dev"
    return rows


def main() -> None:
    rows = build()
    out = Path(__file__).resolve().parent / "questions.jsonl"
    out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", "utf-8")
    n_test = sum(r["split"] == "test" for r in rows)
    n_un = sum(not r["answerable"] for r in rows)
    print(f"{len(rows)} questions ({n_un} unanswerable), {n_test} held out as test -> {out}")


if __name__ == "__main__":
    main()
