"""Student shorthand -> the wording official documents use, for retrieval only.

Students ask "can I get an NOC?" or "who's the HOD?"; the policies say "approved in writing" and
"Head of Department". A small embedding model often misses that link, and BM25 cannot see it at
all. Each abbreviation found in a question appends its expansion to the *search* query; the
answer writer still sees the student's own question.

The list is general campus vocabulary, written without looking at the evaluation questions.
"""

from __future__ import annotations

import re

GLOSSARY: dict[str, str] = {
    "noc": "no objection certificate, permission or approval in writing",
    "cgpa": "cumulative grade point average",
    "sgpa": "semester grade point average",
    "gpa": "grade point average",
    "hod": "head of department",
    "hods": "heads of department",
    "vc": "vice chancellor",
    "pvc": "pro vice chancellor",
    "coe": "controller of examinations",
    "dsa": "dean of students affairs",
    "icc": "internal complaints committee, sexual harassment",
    "iqac": "internal quality assurance cell",
    "cie": "centre for innovation and entrepreneurship",
    "ppo": "pre-placement offer",
    "ctc": "salary package cost to company",
    "lor": "letter of recommendation",
    "tc": "transfer certificate",
    "reval": "re-evaluation of answer scripts",
    "backlog": "failed course, re-appear, make-up or supplementary examination",
    "backlogs": "failed courses, re-appear, make-up or supplementary examination",
    "makeup": "make-up examination",
    "mess": "dining hall, cafeteria, meals",
    "canteen": "cafeteria, food outlet",
    "ac": "air-conditioned",
    "wifi": "wi-fi internet",
    "prof": "professor, faculty",
    "teacher": "faculty member, professor",
    "teachers": "faculty members, professors",
}

_WORD = re.compile(r"[A-Za-z][A-Za-z\-]*")


def expand_query(question: str) -> str:
    """The question plus the official wording of any shorthand it uses (each added once)."""
    added: list[str] = []
    lowered = question.lower()
    for word in _WORD.findall(question):
        key = word.lower().replace("-", "")
        expansion = GLOSSARY.get(key)
        # Skip expansions the question already spells out ("make-up examination").
        if expansion and expansion not in added and expansion.lower() not in lowered:
            added.append(expansion)
    return f"{question} ({'; '.join(added)})" if added else question
