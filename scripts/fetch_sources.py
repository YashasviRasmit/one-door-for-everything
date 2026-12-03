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
    ("ombudsman", "Ombudsman", "policy", f"{SITE}/ombudsman/"),
    ("privacy-policy", "Privacy Policy", "policy", f"{SITE}/privacy-policy/"),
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


def main() -> int:
    RAW.mkdir(parents=True, exist_ok=True)
    lines = ["# Manifest of indexed documents. Generated by scripts/fetch_sources.py", "documents:"]
    ok = 0
    for sid, title, domain, url in SOURCES:
        ext = ".pdf" if url.lower().endswith(".pdf") else ".html"
        path = RAW / f"{sid}{ext}"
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
        ok += 1
        print(f"OK   {sid} ({len(data) // 1024} KB)")
        time.sleep(1.0)  # be polite
    MANIFEST.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n{ok}/{len(SOURCES)} documents saved; manifest -> {MANIFEST}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
