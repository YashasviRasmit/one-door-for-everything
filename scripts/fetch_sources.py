"""Fetch the public Bennett University documents listed below into data/raw/.

* Only public pages / PDFs (no login), linked from the university website.
* robots.txt is checked for every URL before fetching; disallowed URLs are skipped.
* Writes data/sources.yaml (the manifest used by `python -m app.ingest`).

Run:  python scripts/fetch_sources.py
Stdlib only, so it runs before the virtualenv exists.
"""

from __future__ import annotations

import datetime as dt
import sys
import time
import urllib.parse
import urllib.request
import urllib.robotparser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
MANIFEST = ROOT / "data" / "sources.yaml"
UA = "OneDoorBot/0.1 (open-source student project; respects robots.txt)"
SITE = "https://www.bennett.edu.in"
CDN = "https://d2xwywryb7yxbo.cloudfront.net/s3bucket-images"

# (id, title, domain, url)
SOURCES: list[tuple[str, str, str, str]] = [
    # --- academics -------------------------------------------------------
    (
        "first-ordinance-2016",
        "Bennett University First Ordinance 2016 (academic regulations)",
        "academics",
        f"{SITE}/wp-content/uploads/2024/05/BU-First-Ordinance-2016.pdf",
    ),
    (
        "ordinance-amendment-2019",
        "Bennett University Ordinance - First Amendment 2019",
        "academics",
        f"{SITE}/wp-content/uploads/2024/05/BU-Ordinance-First-Amendment-2019.pdf",
    ),
    (
        "lateral-entry-credit-transfer",
        "Ordinance for Lateral Entry and Transfer of Credits (rev. 2022)",
        "academics",
        f"{SITE}/wp-content/uploads/2022/06/Ordinance-for-lateral-entry-transfer-of-credits-Revised-20.01.2022.pdf",
    ),
    (
        "examination-manual-2024-25",
        "Examination Manual 2024-25",
        "academics",
        f"{SITE}/wp-content/uploads/2026/01/Examination-Manual-2024-25.pdf",
    ),
    (
        "exam-general-instructions",
        "Examination - General Instructions for Students",
        "academics",
        f"{SITE}/wp-content/uploads/2024/05/General-Instructions.pdf",
    ),
    (
        "examination-department",
        "Examination Department",
        "academics",
        f"{SITE}/examination-department/",
    ),
    ("library", "University Library", "academics", f"{SITE}/library/"),
    (
        "exam-date-sheet-even-2026",
        "Date Sheet - Even Semester End-Term Examination, April-May 2026",
        "academics",
        f"{CDN}/DATE-SHEET-FOR-EVEN-SEMESTER-END-TERM-EXAMINATION-APRIL-MAY-2026_compressed.pdf",
    ),
    (
        "exam-grievance-forms",
        "Examination Grievance Forms (answer-script showing)",
        "academics",
        f"{SITE}/wp-content/uploads/2024/05/Grievance-Forms.pdf",
    ),
    (
        "exam-re-evaluation-form",
        "Re-evaluation Form",
        "academics",
        f"{SITE}/wp-content/uploads/2024/05/Re-evaluation-Form.pdf",
    ),
    (
        "exam-scribe-forms",
        "Scribe (Writer) Request Forms for Examinations",
        "academics",
        f"{SITE}/wp-content/uploads/2024/05/Scriber-Forms.pdf",
    ),
    (
        "student-id-card-form",
        "Student ID Card Form",
        "academics",
        f"{SITE}/wp-content/uploads/2024/05/Student-ID-Card.pdf",
    ),
    (
        "exam-annual-report-2024-25",
        "Office of the Controller of Examinations - Annual Report AY 2024-25",
        "academics",
        f"{SITE}/wp-content/uploads/2026/01/Annual-Report_AY-2024-25.pdf",
    ),
    # --- student-run, unofficial: added on request; labelled as such in its title ----------
    (
        "bupyqs",
        "BU PYQs (student-run, unofficial): B.Tech CSE previous year question papers",
        "academics",
        "https://bupyqs.vercel.app/",
    ),
    # --- curricula: the newest programme structure each programme page links to ---
    (
        "curriculum-btech-cse",
        "B.Tech CSE Program Structure",
        "academics",
        f"{CDN}/BTech_CSE_Program_Structure.pdf",
    ),
    (
        "curriculum-btech-ai",
        "B.Tech AI Curriculum 2024-28",
        "academics",
        f"{SITE}/wp-content/uploads/2025/03/B.Tech-AI-Curriculum-%E2%80%93-AY-2024-28.pdf",
    ),
    (
        "curriculum-btech-ece-computer",
        "B.Tech Electronics and Computer Engineering Curriculum 2025-29",
        "academics",
        f"{CDN}/Revised_curriculum_2025_29_Electronics-and-Computer-Engineering.pdf",
    ),
    (
        "curriculum-btech-ece",
        "B.Tech Electronics and Communication Engineering Curriculum 2024-28",
        "academics",
        f"{SITE}/wp-content/uploads/2025/03/BTech-ECE-Curriculum-2024-28.pdf",
    ),
    (
        "curriculum-btech-ep",
        "B.Tech Engineering Physics Curriculum 2024-28",
        "academics",
        f"{SITE}/wp-content/uploads/2025/03/Curriculum_Template_EP_2024-28_V1.pdf",
    ),
    (
        "curriculum-btech-me",
        "B.Tech Mechanical Engineering Curriculum 2026-30",
        "academics",
        f"{CDN}/B.Tech-Mechanical-Engineering-2026-30-Curriculum.pdf",
    ),
    (
        "curriculum-btech-biotech",
        "B.Tech Biotechnology Curriculum 2025-29",
        "academics",
        f"{CDN}/B.-Tech-Biotech-Curriculum-AY-25-29_compressed.pdf",
    ),
    (
        "curriculum-bca",
        "BCA Program Structure",
        "academics",
        f"{CDN}/BCA_Program_Structure.pdf",
    ),
    (
        "curriculum-bba",
        "BBA Curriculum 2026",
        "academics",
        f"{CDN}/BBA-2026-CURRICULUM.pdf",
    ),
    (
        "curriculum-bcom",
        "B.Com (Hons) Finance and Accounting Curriculum",
        "academics",
        f"{CDN}/BCom_Honours_Curriculum-FINAL.pdf",
    ),
    (
        "curriculum-bcom-acca",
        "B.Com International Accounting and Finance (ACCA) Curriculum",
        "academics",
        f"{CDN}/BCom_ACCA_Curriculum-FINAL.pdf",
    ),
    (
        "curriculum-ba-jmc",
        "BA Journalism and Mass Communication Program Structure 2026-30",
        "academics",
        f"{CDN}/BAJMC-2026-30-Program-Structure_compressed.pdf",
    ),
    (
        "curriculum-ba-ftw",
        "BA Film, TV and Web Series Curriculum 2024-28",
        "academics",
        f"{SITE}/wp-content/uploads/2025/09/B.A-FTW-2024-28-Curriculum-ans-syllabus-file_compressed.pdf",
    ),
    (
        "curriculum-ba-liberal-arts",
        "BA (Hons) Liberal Arts Curriculum 2024-28",
        "academics",
        f"{SITE}/wp-content/uploads/2025/03/BA-hons-hons-with-research-Curriculum-2024-28.pdf",
    ),
    (
        "curriculum-bdes",
        "Bachelor of Design Curriculum",
        "academics",
        f"{SITE}/wp-content/uploads/2024/11/Curriculum_Bachelor-of-Design-B.-Des.pdf",
    ),
    (
        "curriculum-ballb",
        "BA LLB Programme Structure 2026-31",
        "academics",
        f"{CDN}/Programme-Structure_BALLB-2026-31.pdf",
    ),
    (
        "curriculum-bballb",
        "BBA LLB Programme Structure 2026-31",
        "academics",
        f"{CDN}/Programme-Structure_BBA-LLB-2026-31.pdf",
    ),
    (
        "curriculum-bsc-physics",
        "B.Sc Physics (Hons) with CSE Minor Curriculum 2023-26",
        "academics",
        f"{SITE}/wp-content/uploads/2024/07/B.Sc_Physics_Hons._with_CSE-Minor_Curriculum_2023-26.pdf",
    ),
    (
        "curriculum-mba",
        "MBA Curriculum 2026-28",
        "academics",
        f"{CDN}/MBA-Curriculum-2026-28.pdf",
    ),
    (
        "curriculum-mca",
        "MCA Program Structure",
        "academics",
        f"{CDN}/MCA_Program_Structure.pdf",
    ),
    (
        "curriculum-mtech-cse",
        "M.Tech CSE Program Structure",
        "academics",
        f"{CDN}/M.Tech-CSE_Program_Structure.pdf",
    ),
    (
        "curriculum-mtech-ai",
        "M.Tech AI Curriculum and Syllabus 2025-27",
        "academics",
        f"{SITE}/wp-content/uploads/2025/05/M.tech-AI-Curriculum_Syllabus_2025-27_V1.3.pdf",
    ),
    (
        "curriculum-mtech-biotech",
        "M.Tech Biotechnology Curriculum",
        "academics",
        f"{SITE}/wp-content/uploads/2025/12/M.Tech_.-Biotechnology-Curriculum_Updated.pdf",
    ),
    (
        "curriculum-ma-jmc",
        "MA Mass Communication Program Structure 2026-28",
        "academics",
        f"{CDN}/MAJMC-2026-28-Program-Structure_compressed.pdf",
    ),
    (
        "curriculum-llm",
        "LLM Program Structure 2026-27",
        "academics",
        f"{CDN}/Program-Structure_LLM_2026-27_28th-May-2026-1_compressed.pdf",
    ),
    (
        "curriculum-pgd-tv",
        "PG Diploma in TV and Digital Journalism Curriculum 2025-26",
        "academics",
        f"{CDN}/Post-Graduate-Diploma-in-TV-and-Digital-Journalism-Curriculum-2025-26_compressed.pdf",
    ),
    # --- university, schools and leadership ---------------------------------
    ("about-overview", "About Bennett University", "academics", f"{SITE}/about-us/overview/"),
    ("contact-us", "Contact Us", "academics", f"{SITE}/contact-us/"),
    ("schools-overview", "Schools at Bennett University", "academics", f"{SITE}/schools/"),
    (
        "school-scset",
        "School of Computer Science Engineering & Technology (SCSET)",
        "academics",
        f"{SITE}/schools/school-of-computer-science-engineering-and-technology/",
    ),
    (
        "school-sai",
        "School of Artificial Intelligence",
        "academics",
        f"{SITE}/schools/school-of-artificial-intelligence/",
    ),
    (
        "school-seas",
        "School of Engineering & Applied Sciences (SEAS)",
        "academics",
        f"{SITE}/schools/school-of-engineering-and-applied-sciences/",
    ),
    (
        "school-seas-departments",
        "Departments of the School of Engineering & Applied Sciences",
        "academics",
        f"{SITE}/schools/school-of-engineering-and-applied-sciences/departments/",
    ),
    ("school-som", "School of Management", "academics", f"{SITE}/schools/school-of-management/"),
    ("school-sol", "School of Law", "academics", f"{SITE}/schools/school-of-law/"),
    ("school-sod", "School of Design", "academics", f"{SITE}/schools/school-of-design/"),
    (
        "school-sola",
        "School of Liberal Arts",
        "academics",
        f"{SITE}/schools/school-of-liberal-arts/",
    ),
    ("school-tsom", "Times School of Media", "academics", f"{SITE}/schools/times-school-of-media/"),
    (
        "school-sgp",
        "School of Global Pathways",
        "academics",
        f"{SITE}/schools/school-of-global-pathways/",
    ),
    ("leadership", "University Leadership", "academics", f"{SITE}/about-us/leadership/"),
    (
        "leadership-deans",
        "Deans of Schools",
        "academics",
        f"{SITE}/about-us/leadership/dean-of-schools/",
    ),
    (
        "executive-council",
        "Executive Council",
        "academics",
        f"{SITE}/about-us/leadership/executive-council/",
    ),
    *[
        (
            f"leader-{slug}",
            f"Leadership - {title}",
            "academics",
            f"{SITE}/about-us/leadership/{path}/",
        )
        for slug, title, path in [
            ("chancellor", "Chancellor", "chancellor/mr-vineet-jain"),
            ("pro-chancellor", "Pro Chancellor", "pro-chancellor/ms-revati-jain"),
            ("vice-chancellor", "Vice Chancellor", "vice-chancellor/dr-raj-singh"),
            ("coo", "Chief Operating Officer", "chief-operating-officer/mr-senthil"),
            ("registrar", "Registrar", "registrar/prof-dr-ajay-kumar-yadav"),
            ("director-cie", "Director CIE", "director-cie/prof-sidharth-shankar-tripathy"),
            (
                "dean-academic-affairs",
                "Head-IQAC & Dean Academic Affairs",
                "dean-academic-affairs/prof-dr-alka-munjal",
            ),
            (
                "controller-of-examinations",
                "Controller of Examinations",
                "controller-of-examinations/dr-vineet-dahiya",
            ),
            ("cfo", "Chief Financial Officer", "chief-financial-officer/mr-s-chandramouli"),
            ("dean-rd", "Dean R&D", "dean-rd/prof-saurabh-kulshrestha"),
            ("vp-hr", "VP & Head HR", "vp-head-hr/ms-preeti-shah"),
            (
                "vp-admissions",
                "VP Admissions & Marketing",
                "vp-admissions-marketing/ms-hitankshi-thukral",
            ),
            ("vp-placements", "VP Placements", "vp-placements/dr-rakesh-k-singh"),
        ]
    ],
    # --- hostel / residential life -----------------------------------------
    (
        "hostels-at-bu",
        "Hostels at Bennett University",
        "hostel",
        f"{SITE}/bennett-life/hostels-at-bu/",
    ),
    (
        "hostel-policy-2026-27",
        "Hostel Policy Decisions and Amendments from AY 2026-27",
        "hostel",
        f"{CDN}/Hostel-Notice.pdf",
    ),
    (
        "hostel-advance-fee-notice",
        "Advance Payment of Annual Hostel Fee - 4th & 5th Year Students",
        "hostel",
        f"{CDN}/Hostel-Notice1.pdf",
    ),
    (
        "residential-facilities",
        "Residential Facilities",
        "hostel",
        f"{SITE}/residential-services/residential-facilities/",
    ),
    (
        "residential-facilities-overview",
        "Residential Facilities (Bennett Life)",
        "hostel",
        f"{SITE}/bennett-life/residential-facilities/",
    ),
    ("hostel-laundry", "Laundry Services", "hostel", f"{SITE}/residential-services/laundry/"),
    (
        "hostel-student-life",
        "Residential Student Life",
        "hostel",
        f"{SITE}/residential-services/students-life/",
    ),
    (
        "ac-hostel-blocks",
        "Air-conditioned Hostel Blocks",
        "hostel",
        f"{SITE}/Infrastructure/air-conditioned-hostel-blocks/",
    ),
    (
        "shopping-and-dining",
        "Shopping and Dining",
        "hostel",
        f"{SITE}/student-services/shopping-and-dining/",
    ),
    (
        "hangout-joints",
        "Hangout Joints and Food Joints on Campus",
        "hostel",
        f"{SITE}/residential-services/hangout-joints/",
    ),
    ("cafeteria", "Non-veg Cafeteria", "hostel", f"{SITE}/Infrastructure/cafeteria/"),
    (
        "cafeteria-dining-hall",
        "Cafeteria - Where Food Is Served With Love",
        "hostel",
        f"{SITE}/Infrastructure/cafeteria-where-food-is-served-with-love/",
    ),
    (
        "banking-services",
        "Banking Services",
        "hostel",
        f"{SITE}/student-services/banking-services/",
    ),
    (
        "student-affairs",
        "Department of Student Affairs (DSA)",
        "hostel",
        f"{SITE}/bennett-life/life-at-campus/department-of-students-affairs/",
    ),
    ("wellness-centre", "Wellness Centre", "hostel", f"{SITE}/student-services/wellness-centre/"),
    ("campus-security", "Campus Security", "hostel", f"{SITE}/student-services/campus-security/"),
    (
        "transportation",
        "Transportation Facilities",
        "hostel",
        f"{SITE}/student-services/transportation-facilities/",
    ),
    # --- placements ----------------------------------------------------------
    (
        "placement-policy-2024-25",
        "BU Placement Policy AY 2024-25",
        "placements",
        f"{SITE}/wp-content/uploads/2024/09/BU-Placement-Policy-AY-24-25.pdf",
    ),
    (
        "internship-policy-2024-25",
        "BU Internship Policy AY 2024-25",
        "placements",
        f"{SITE}/wp-content/uploads/2025/01/BU-Internship-Policy-AY-24-25.pdf",
    ),
    (
        "internship-policy-sol-2024-25",
        "BU Internship Policy - School of Law AY 2024-25",
        "placements",
        f"{SITE}/wp-content/uploads/2024/09/BU-Internship-Policy-SOL-AY-24-25.pdf",
    ),
    (
        "bennett-finishing-school",
        "Bennett Finishing School (BFS)",
        "placements",
        f"{SITE}/wp-content/uploads/2024/03/BFS-Final.pdf",
    ),
    (
        "career-development-placement",
        "Career Development & Placement",
        "placements",
        f"{SITE}/career-development-placement/",
    ),
    ("placements-overview", "Placements", "placements", f"{SITE}/placements/"),
    (
        "career-counselling-activities",
        "Career Counselling Activities",
        "placements",
        f"{SITE}/wp-content/uploads/2024/05/Career-Counselling-Activities.pdf",
    ),
    (
        "placement-cell-contact",
        "Contact the Placement Cell",
        "placements",
        f"{SITE}/placements/contact-placement-cell/",
    ),
    # --- policy ---------------------------------------------------------------
    (
        "fee-refund-policy-2026-27",
        "Fee Refund Policy 2026-27",
        "policy",
        f"{CDN}/Fee-Refund-Policy-26-27.pdf",
    ),
    (
        "fee-structure-2026-27",
        "Fee Structure AY 2026-27",
        "policy",
        f"{SITE}/admission/fee-structure/",
    ),
    ("scholarships", "Scholarships", "policy", f"{SITE}/admission/scholarships/"),
    (
        "sexual-harassment-grievance",
        "Sexual Harassment Grievance (ICC)",
        "policy",
        f"{SITE}/sexual-harassment-grievance/",
    ),
    (
        "student-grievance-redressal",
        "Student Grievance Redressal Portal",
        "policy",
        f"{SITE}/student-grievance-redressal-portal/",
    ),
    (
        "anti-ragging",
        "National Anti-Ragging Helpline",
        "policy",
        f"{SITE}/national-anti-ragging-helpline/",
    ),
    (
        "anti-ragging-cell-2026",
        "Anti-Ragging Cell, Committee and Squad - Notification (17 April 2026)",
        "policy",
        f"{CDN}/Anti-Ragging-Cell-Notification-17.04.26.pdf",
    ),
    (
        "icc-office-order-2026",
        "Office Order - Re-constitution of the Internal Complaints Committee (17 April 2026)",
        "policy",
        f"{CDN}/Office-Order-Re-Constitution-of-Internal-Compalints-Committee-ICC-17.04.26.pdf",
    ),
    ("ombudsman", "Ombudsman", "policy", f"{SITE}/ombudsman/"),
    ("privacy-policy", "Privacy Policy", "policy", f"{SITE}/privacy-policy/"),
    # --- second pass (Dec 2026): academic calendar, admissions FAQ, placements, campus life ----
    # The per-school rulebooks (2017-2022) are left out on purpose: the Examination Manual 2024-25
    # and the ordinances apply university-wide, and indexing the rulebooks put one programme's
    # (or an outdated) rule above the current university rule (dev split hit@1 fell).
    (
        "academic-calendar-2026-27",
        "Academic Calendar AY 2026-27",
        "academics",
        f"{CDN}/Academic-Calendar-2026-27.pdf",
    ),
    (
        "attendance-notification-2022",
        "Notification - Minimum Attendance for Students (2022)",
        "academics",
        f"{SITE}/wp-content/uploads/2022/09/Notification-for-Minimum-Attendance-for-Students.pdf",
    ),
    (
        "freshers-orientation",
        "Freshers Orientation (Deeksharambh 2024)",
        "academics",
        f"{SITE}/admission/freshers-orientation/",
    ),
    (
        "lateral-entry-migration",
        "Lateral Entry and Migration Admissions",
        "academics",
        f"{SITE}/admission/lateral-entry-and-migration-admissions/",
    ),
    (
        "international-office",
        "International Office (exchange and study abroad)",
        "academics",
        f"{SITE}/international-office/",
    ),
    (
        "programme-btech-cse",
        "B.Tech CSE Programme Page",
        "academics",
        f"{SITE}/programs/btech-cse/",
    ),
    (
        "programme-btech-ai",
        "B.Tech Artificial Intelligence Programme Page",
        "academics",
        f"{SITE}/programs/b-tech-artificial-intelligence/",
    ),
    ("programme-bca", "BCA Programme Page", "academics", f"{SITE}/programs/bca/"),
    ("programme-bba", "BBA Programme Page", "academics", f"{SITE}/programs/bba/"),
    ("programme-mba", "MBA Programme Page", "academics", f"{SITE}/programs/mba/"),
    (
        "transport-bus-routes",
        "Transportation Facility - Bus Routes and Charges",
        "hostel",
        f"{SITE}/bennett-life/student-services/transportation-facility/",
    ),
    (
        "clubs-and-societies",
        "Clubs and Societies",
        "hostel",
        f"{SITE}/bennett-life/life-at-campus/club-and-societies/",
    ),
    ("sports", "Sports at Bennett", "hostel", f"{SITE}/bennett-life/sports/"),
    (
        "sports-gymnasium",
        "Gymnasium",
        "hostel",
        f"{SITE}/bennett-life/sports/sports-at-bennett/gymnasium-2/",
    ),
    (
        "sports-swimming-pool",
        "Swimming Pool",
        "hostel",
        f"{SITE}/bennett-life/sports/sports-at-bennett/swimming-pool/",
    ),
    (
        "placements-across-programs",
        "Placements Across Programmes (highest packages and recruiters)",
        "placements",
        f"{SITE}/placements/placements-across-programs/",
    ),
    ("placement-highlights", "Placement Highlights", "placements", f"{SITE}/placement-highlights/"),
    (
        "scholarship-policy-2026-27",
        "Scholarship Policy 2026-27",
        "policy",
        f"{CDN}/Scholarship-Policy-26-27_compressed.pdf",
    ),
    (
        "fee-payment-notice",
        "Notice - Fee Payment and Online Registration",
        "policy",
        f"{CDN}/NOTICE-REGARDING-FEE-PAYMENT-AND-ONLINE-REGISTRATION-FOR-1.pdf",
    ),
    (
        "fee-payment-user-guide",
        "Fee Payment User Guide (Even Semester AY 2026-27)",
        "policy",
        f"{CDN}/Bennett-University-Fee-Payment_User-Guide_Even-Sem-AY-26-27_Final-Autosaved_compressed.pdf",
    ),
    ("fee-payment", "Fee Payment", "policy", f"{SITE}/fee-payment/"),
    ("admission-faqs", "Admission FAQs", "policy", f"{SITE}/admission/faqs/"),
    (
        "admission-eligibility",
        "Eligibility and Selection Criteria",
        "policy",
        f"{SITE}/admission/eligibility-and-selection-criteria/",
    ),
    (
        "admission-process",
        "Admission Process",
        "policy",
        f"{SITE}/admission/admission-process/",
    ),
    (
        "education-loan",
        "Education Loan Partners",
        "policy",
        f"{SITE}/admission/education-loan-partner/",
    ),
    (
        "international-fee-structure",
        "International Fee Structure",
        "policy",
        f"{SITE}/admission/international-fee-structure/",
    ),
    (
        "first-statutes-2016",
        "Bennett University First Statutes 2016",
        "policy",
        f"{SITE}/wp-content/uploads/2024/05/BU-First-Statutes-2016-.pdf",
    ),
]

_robots: dict[str, urllib.robotparser.RobotFileParser] = {}


def allowed(url: str) -> bool:
    parts = urllib.parse.urlsplit(url)
    base = f"{parts.scheme}://{parts.netloc}"
    if base not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            req = urllib.request.Request(f"{base}/robots.txt", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                rp.parse(r.read().decode("utf-8", "ignore").splitlines())
        except Exception:
            rp.parse([])  # no robots.txt -> everything allowed
        _robots[base] = rp
    return _robots[base].can_fetch(UA, url)


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


# Long curriculum books: index only the opening pages that hold the semester-wise course tables.
# The per-course syllabi that follow would bury those tables in retrieval. The whole PDF is
# still saved and viewable, and citations keep the real page numbers.
MAX_PAGES: dict[str, int] = {
    "curriculum-btech-ai": 25,
    "curriculum-btech-ece-computer": 13,
    "curriculum-btech-biotech": 13,
    "curriculum-ba-ftw": 11,
    "curriculum-ba-liberal-arts": 9,
    "curriculum-ballb": 10,
    "curriculum-bballb": 11,
    "curriculum-llm": 10,
    "curriculum-mtech-ai": 13,
    "curriculum-pgd-tv": 8,
}


def _existing_entries() -> dict[str, list[str]]:
    """Manifest entries by id, as their raw lines, so unchanged documents keep fetched_at."""
    entries: dict[str, list[str]] = {}
    if not MANIFEST.exists():
        return entries
    current: list[str] | None = None
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        if line.startswith("  - id: "):
            current = entries.setdefault(line.removeprefix("  - id: ").strip(), [])
        if current is not None and line.startswith("  "):
            current.append(line)
    return entries


def main(argv: list[str] | None = None) -> int:
    """--only-missing: fetch only documents not on disk yet; keep the rest exactly as they are."""
    only_missing = "--only-missing" in (argv or [])
    RAW.mkdir(parents=True, exist_ok=True)
    existing = _existing_entries()
    lines = ["# Manifest of indexed documents. Generated by scripts/fetch_sources.py", "documents:"]
    ok = 0
    for sid, title, domain, url in SOURCES:
        ext = ".pdf" if url.lower().endswith(".pdf") else ".html"
        path = RAW / f"{sid}{ext}"
        if only_missing and path.exists() and sid in existing:
            lines += existing[sid]
            ok += 1
            continue
        if not allowed(url):
            print(f"SKIP (robots.txt) {sid}: {url}")
            continue
        try:
            data = fetch(url)
        except Exception as exc:  # noqa: BLE001
            print(f"FAIL {sid}: {exc}")
            continue
        path.write_bytes(data)
        fetched = dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        safe_title = title.replace('"', "'")
        lines += [
            f"  - id: {sid}",
            f'    title: "{safe_title}"',
            f"    domain: {domain}",
            f"    url: {url}",
            f"    file: raw/{path.name}",
            f"    fetched_at: {fetched}",
        ]
        if sid in MAX_PAGES:
            lines.append(f"    max_page: {MAX_PAGES[sid]}")
        ok += 1
        print(f"OK   {sid} ({len(data) // 1024} KB)")
        time.sleep(1.0)  # be polite
    # Faculty directories are built by scripts/fetch_people.py; keep their entries.
    for sid, entry in existing.items():
        if sid.startswith("faculty-"):
            lines += entry
    MANIFEST.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n{ok}/{len(SOURCES)} documents saved; manifest -> {MANIFEST}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
