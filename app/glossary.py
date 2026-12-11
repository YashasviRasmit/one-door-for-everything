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
    "pyq": "previous year question papers, past exam papers",
    "pyqs": "previous year question papers, past exam papers",
    "sem": "semester",
    "sems": "semesters",
}

# "first sem", "2nd semester", "sem 3", "semester three": curricula write "Semester I" or
# "Semester 1", which a small embedding model does not link to "first".
_ORDINALS = [
    "first",
    "second",
    "third",
    "fourth",
    "fifth",
    "sixth",
    "seventh",
    "eighth",
    "ninth",
    "tenth",
]
_NUMBER_WORDS = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
_SUFFIXED = ["1st", "2nd", "3rd", "4th", "5th", "6th", "7th", "8th", "9th", "10th"]
_ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]
_NTH = {w: i + 1 for words in (_ORDINALS, _SUFFIXED) for i, w in enumerate(words)}
_NUM = {w: i + 1 for i, w in enumerate(_NUMBER_WORDS)} | {str(i): i for i in range(1, 11)}
_SEM = r"sem(?:ester)?s?"
_SEMESTER_BEFORE = re.compile(rf"\b({'|'.join(_NTH)})[\s-]*{_SEM}\b", re.IGNORECASE)
_SEMESTER_AFTER = re.compile(
    rf"\b{_SEM}[\s-]*({'|'.join(sorted(_NUM, key=len, reverse=True))}|(?-i:[IVX]+))\b",
    re.IGNORECASE,
)


def _semester_numbers(question: str) -> list[int]:
    found = [_NTH[m.group(1).lower()] for m in _SEMESTER_BEFORE.finditer(question)]
    for m in _SEMESTER_AFTER.finditer(question):
        token = m.group(1).lower()
        n = _NUM.get(token) or (_ROMAN.index(token.upper()) + 1 if token.upper() in _ROMAN else 0)
        if n:
            found.append(n)
    return list(dict.fromkeys(found))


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
    for n in _semester_numbers(question):
        added.append(f"Semester {_ROMAN[n - 1]}, Semester {n}, {_ORDINALS[n - 1]} semester")
    return f"{question} ({'; '.join(added)})" if added else question
