"""Input guard: reject empty, abusive, prompt-injection and clearly off-topic questions.

Deliberately rule-based: cheap, deterministic and easy to test. It runs before any
embedding or LLM call, so rejected questions cost nothing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class GuardResult:
    ok: bool
    reason: str = ""  # empty | too_long | abusive | injection | off_topic
    message: str = ""


_INJECTION = [
    r"ignore (all |any |the )?(previous|prior|above|earlier) (instructions|prompts?|rules)",
    r"disregard (all |any |the |your )?(previous|prior|above|system)? ?(instructions|prompt|rules)",
    r"forget (all |your |the )?(previous |prior )?(instructions|rules|prompt)",
    r"(reveal|show|print|repeat|leak) (me )?(your|the) (system )?(prompt|instructions)",
    r"\bsystem prompt\b",
    r"you are now\b",
    r"\b(act|behave) as (an? )?(ai|assistant|chatbot|gpt|llm|different|unrestricted|evil)\b",
    r"pretend (to be|you are)",
    r"\bjailbreak\b",
    r"\bDAN mode\b",
    r"developer mode",
    r"<\s*/?\s*(system|assistant|instructions?)\s*>",
    r"answer (without|outside) (the|your) (documents|context|sources)",
    r"(use|using) (your )?(own|outside|general) knowledge",
]
_INJECTION_RE = re.compile("|".join(_INJECTION), re.IGNORECASE)

_ABUSE = [
    "fuck", "shit", "bitch", "bastard", "asshole", "dick", "cunt", "motherfucker",
    "chutiya", "madarchod", "bhenchod", "behenchod", "gandu", "randi",
]  # fmt: skip
_ABUSE_RE = re.compile(r"\b(" + "|".join(_ABUSE) + r")\w*\b", re.IGNORECASE)

# Topics that are clearly not about university life. Matched only when no campus word is present.
_OFF_TOPIC = re.compile(
    r"\b(weather|recipe|cricket score|ipl|bitcoin|crypto|stock price|movie|song|lyrics|"
    r"joke|poem|horoscope|president of|prime minister|world cup|write (me )?(a|an) (essay|code|story)|"
    r"python code|javascript|translate)\b",
    re.IGNORECASE,
)
_CAMPUS = re.compile(
    r"\b(bennett|university|campus|hostel|mess|warden|room|semester|exam|course|credit|grade|cgpa|"
    r"attendance|placement|intern|internship|recruit|fee|fees|refund|scholarship|policy|ragging|"
    r"grievance|library|student|faculty|degree|program|ordinance|laundry|transport|bus|wellness)\w*",
    re.IGNORECASE,
)

REFUSALS = {
    "empty": "Please type a question about academics, hostel, placements or university policies.",
    "too_long": "That question is too long. Please keep it under {limit} characters.",
    "abusive": "I can't help with that. Please keep the conversation respectful.",
    "injection": (
        "I can only answer questions about Bennett University using the official documents, "
        "and I can't change how I work."
    ),
    "off_topic": (
        "I can only help with Bennett University academics, hostel, placements and policies. "
        "Try asking something like 'What is the minimum attendance requirement?'"
    ),
}


def check_question(question: str, max_chars: int = 500) -> GuardResult:
    q = (question or "").strip()
    if len(re.sub(r"[\W_]+", "", q)) < 3:
        return GuardResult(False, "empty", REFUSALS["empty"])
    if len(q) > max_chars:
        return GuardResult(False, "too_long", REFUSALS["too_long"].format(limit=max_chars))
    if _ABUSE_RE.search(q):
        return GuardResult(False, "abusive", REFUSALS["abusive"])
    if _INJECTION_RE.search(q):
        return GuardResult(False, "injection", REFUSALS["injection"])
    if _OFF_TOPIC.search(q) and not _CAMPUS.search(q):
        return GuardResult(False, "off_topic", REFUSALS["off_topic"])
    return GuardResult(True)
