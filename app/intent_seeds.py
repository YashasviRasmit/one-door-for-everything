"""Seed questions for the embedding (nearest-centroid) intent classifier.

Written by hand as typical student questions, before and separately from the evaluation set.
They are not copied from eval/questions.jsonl, so the classifier is not fitted on the test data.
"""

from __future__ import annotations

SEEDS: dict[str, list[str]] = {
    "academics": [
        "How many classes can I miss before I am not allowed to sit the exam?",
        "How is my CGPA calculated?",
        "Can I apply for re-checking of my answer script?",
        "What happens if I fail a course?",
        "When are the end semester examinations held?",
        "What are the rules for students caught using unfair means in an exam?",
        "How many credits do I need to graduate?",
        "Can credits from another university be transferred?",
        "What is the grading scale used by the university?",
        "Is there a make-up exam if I was sick?",
        "What should I bring to the examination hall?",
        "What are the library timings and how many books can I borrow?",
        "Who conducts the examinations and publishes results?",
    ],
    "hostel": [
        "Are the hostel rooms air conditioned?",
        "How many students share a room in the hostel?",
        "What time does the laundry counter open?",
        "Is food provided in the mess and what are the options?",
        "Can parents visit me in the hostel?",
        "Is there a doctor available on campus?",
        "Does the university provide buses from Delhi?",
        "Who do I contact if there is a problem in my room?",
        "Are hostels separate for boys and girls?",
        "Is there a gym or sports facility near the residences?",
        "What security arrangements are there on campus at night?",
        "Is there an ATM or bank on campus?",
    ],
    "placements": [
        "Which companies come to campus for recruitment?",
        "What is the highest package offered this year?",
        "Can I sit for another company after getting a job offer?",
        "Is an internship mandatory for my degree?",
        "What happens if I reject a placement offer?",
        "Who is eligible to register for campus placements?",
        "How do I contact the career services team?",
        "What training is given to prepare for interviews?",
        "Can I do an internship in a company of my choice?",
        "What are dream offers and how do they work?",
        "Is there a penalty for missing a placement interview?",
        "How does the university help with resume building?",
    ],
    "policy": [
        "Will I get my fees back if I withdraw from the program?",
        "How do I pay my semester fees online?",
        "What scholarships are available for meritorious students?",
        "How do I report ragging?",
        "Where can I file a complaint about sexual harassment?",
        "How do I raise a grievance against the university?",
        "Who is the ombudsman and when should I contact them?",
        "How does the university use my personal data?",
        "Is the security deposit refundable?",
        "What is the deadline to claim a fee refund?",
        "What is the punishment for ragging?",
        "Can a scholarship be withdrawn?",
    ],
    "other": [
        "Hello, what can you do?",
        "Tell me about Bennett University",
        "Who founded the university?",
        "Where is the campus located?",
        "Thank you",
        "What is the university's ranking?",
    ],
}
