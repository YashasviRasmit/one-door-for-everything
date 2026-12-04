from __future__ import annotations

from app.glossary import expand_query


def test_expands_student_shorthand_for_search() -> None:
    q = "Can i get NOC after having an internship"
    assert expand_query(q).startswith(q)
    assert "approval in writing" in expand_query(q)
    assert "head of department" in expand_query("Who is the HoD of maths?")


def test_leaves_plain_questions_unchanged_and_adds_each_expansion_once() -> None:
    assert expand_query("What is the hostel fee?") == "What is the hostel fee?"
    assert expand_query("noc NOC").count("no objection") == 1


def test_does_not_match_inside_words() -> None:
    assert expand_query("Is there a vacation?") == "Is there a vacation?"  # no "vc"/"ac"
    assert expand_query("How do accounts work?") == "How do accounts work?"


def test_expansion_already_in_the_question_is_not_repeated() -> None:
    q = "When is the make-up examination?"
    assert expand_query(q) == q
