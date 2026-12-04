"""Build per-school faculty directories from Bennett University's official faculty profiles.

The site has one public profile page per faculty member (listed in its faculties sitemap) but
no single directory, so questions like "who teaches machine learning in SCSET?" or "who is the
HoD of mathematics?" had nothing to retrieve. This script:

* reads https://www.bennett.edu.in/faculties-sitemap.xml,
* fetches every profile (robots.txt checked, one request a second, cached in data/.cache/),
* keeps the public professional facts: name, designation, school, department, research areas,
  and the profile URL. Personal email addresses are left out; the profile link has them.
* writes data/raw/faculty-<school>.md, one Markdown directory per school, and adds those
  documents to data/sources.yaml (replacing any earlier faculty-* entries).

Run:  python scripts/fetch_people.py            (about 8 minutes the first time)
      python scripts/fetch_people.py --offline  (rebuild from the cache only)
Needs the project virtualenv (BeautifulSoup) to parse the pages.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import re
import sys
import time
import urllib.request
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_sources import MANIFEST, RAW, ROOT, SITE, UA, allowed  # noqa: E402

CACHE = ROOT / "data" / ".cache" / "faculties"
SITEMAP = f"{SITE}/faculties-sitemap.xml"
DELAY_S = 1.0

# School name on the profile -> (document id, school page URL used as the citation link)
SCHOOLS: dict[str, tuple[str, str]] = {
    "School of Computer Science Engineering and Technology": (
        "faculty-scset",
        f"{SITE}/schools/school-of-computer-science-engineering-and-technology/",
    ),
    "School of Artificial Intelligence": (
        "faculty-sai",
        f"{SITE}/schools/school-of-artificial-intelligence/",
    ),
    "School of Engineering and Applied Sciences": (
        "faculty-seas",
        f"{SITE}/schools/school-of-engineering-and-applied-sciences/",
    ),
    "School of Management": ("faculty-som", f"{SITE}/schools/school-of-management/"),
    "School of Law": ("faculty-sol", f"{SITE}/schools/school-of-law/"),
    "School of Design": ("faculty-sod", f"{SITE}/schools/school-of-design/"),
    "School of Liberal Arts": ("faculty-sola", f"{SITE}/schools/school-of-liberal-arts/"),
    "Times School of Media": ("faculty-tsom", f"{SITE}/schools/times-school-of-media/"),
    "School of Global Pathways": (
        "faculty-sgp",
        f"{SITE}/schools/school-of-global-pathways/",
    ),
}
OTHER = ("faculty-other", f"{SITE}/faculty-at-bennett-university/")


def _norm_school(raw: str) -> str:
    s = re.sub(r"\s+", " ", raw.replace("&", "and")).strip()
    low = s.lower()
    # Profiles spell schools in several ways ("Applied Science", "School of AI", "&").
    if "computer science" in low:
        return "School of Computer Science Engineering and Technology"
    if "artificial intelligence" in low or low.endswith(" of ai"):
        return "School of Artificial Intelligence"
    if "engineering" in low and "applied" in low:
        return "School of Engineering and Applied Sciences"
    if "media" in low:
        return "Times School of Media"
    if "liberal" in low:
        return "School of Liberal Arts"
    for name in SCHOOLS:
        if name.split("of ")[-1].lower() in low:
            return name
    return s


def _text(el) -> str:
    return " ".join(el.get_text(" ").split()) if el else ""


def parse_profile(html: str) -> dict[str, object] | None:
    """Name, designation, school, department and research areas from one profile page."""
    from bs4 import BeautifulSoup  # in the project virtualenv

    soup = BeautifulSoup(html, "lxml")
    info = soup.select_one(".faculty-information")
    if info is None:
        return None
    fields = {
        _text(li.select_one(".bn-depart")): _text(li.select_one(".depart-name"))
        for li in info.select("li")
    }
    person: dict[str, object] = {
        "name": _text(info.find(["h1", "h2", "h3"])),
        "designation": _text(info.select_one(".designation")),
        "school": _norm_school(fields.get("School", "")),
        "department": fields.get("Department", ""),
        "research": [],
    }
    for h4 in soup.find_all("h4"):
        if "research area" not in _text(h4).lower():
            continue
        box = h4.find_parent("li") or h4.parent
        content = box.select_one(".scrolling-details") if box else None
        if content is None:
            break
        leaves = [
            el for el in content.find_all(["span", "li", "p"]) if not el.find(["span", "li", "p"])
        ]
        parts = [_text(el) for el in leaves] or [_text(content)]
        items: list[str] = []
        for part in parts:
            part = part.strip(" .,;")
            if 2 < len(part) <= 100 and part not in items:
                items.append(part)
        person["research"] = items[:10]
        break
    return person if person["name"] else None


def _cached_get(url: str, offline: bool) -> str | None:
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / (hashlib.sha1(url.encode()).hexdigest()[:16] + ".html")
    if path.exists():
        return path.read_text(encoding="utf-8", errors="ignore")
    if offline or not allowed(url):
        return None
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        html = r.read().decode("utf-8", "ignore")
    path.write_text(html, encoding="utf-8")
    time.sleep(DELAY_S)
    return html


def profile_urls(offline: bool) -> list[str]:
    xml = _cached_get(SITEMAP, offline) or ""
    urls = re.findall(r"<loc>([^<]+)</loc>", xml)
    return [u for u in urls if re.search(r"/faculties/[^/]+/?$", u)]


_LEAD = re.compile(r"\b(dean|head|hod|director|chair)\b", re.IGNORECASE)


def write_directory(doc_id: str, school: str, people: list[dict], date: str) -> Path:
    people = sorted(people, key=lambda p: str(p["name"]).lower())
    by_dept: dict[str, list[dict]] = defaultdict(list)
    for p in people:
        by_dept[str(p["department"]) or "Department not listed"].append(p)
    out = [
        f"# Faculty directory: {school}",
        "",
        f"{school}, Bennett University, has {len(people)} faculty members with a public profile "
        f"on the university website. This directory was compiled on {date} from those official "
        "faculty profile pages (bennett.edu.in/faculties/). It lists each person's name, "
        "designation, department and research areas; contact details are on the linked profile.",
    ]
    # Leadership first, in short lines, so "who is the HOD of ..." finds them without the lists.
    leads = [p for p in people if _LEAD.search(str(p["designation"]))]
    if leads:
        out += ["", f"## Deans, heads of department (HoD) and other heads, {school}", ""]
        for p in leads:
            out.append(f"- {p['designation']}: **{p['name']}** ({school}). Profile: {p['url']}")
    for dept in sorted(by_dept):
        out += ["", f"## {dept}, {school}", ""]
        for p in by_dept[dept]:
            where = f"{p['department']}, {school}" if p["department"] else school
            line = f"- **{p['name']}**: {p['designation']}, {where}."
            if p["research"]:
                line += f" Research areas: {'; '.join(p['research'])}."
            line += f" Profile: {p['url']}"
            out.append(line)
    path = RAW / f"{doc_id}.md"
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    return path


def update_manifest(entries: list[tuple[str, str, str, Path]], fetched: str) -> None:
    text = MANIFEST.read_text(encoding="utf-8")
    # Drop earlier faculty-* entries (each entry is a "  - id:" line plus indented lines).
    kept: list[str] = []
    skipping = False
    for line in text.splitlines():
        if line.startswith("  - id: "):
            skipping = line.startswith("  - id: faculty-")
        if not skipping:
            kept.append(line)
    for doc_id, title, url, path in entries:
        kept += [
            f"  - id: {doc_id}",
            f'    title: "{title}"',
            "    domain: academics",
            f"    url: {url}",
            f"    file: raw/{path.name}",
            f"    fetched_at: {fetched}",
        ]
    MANIFEST.write_text("\n".join(kept) + "\n", encoding="utf-8")


def main(argv: list[str]) -> int:
    offline = "--offline" in argv
    urls = profile_urls(offline)
    print(f"{len(urls)} faculty profiles in the sitemap")
    groups: dict[str, list[dict]] = defaultdict(list)
    failed = 0
    for n, url in enumerate(urls, 1):
        try:
            html = _cached_get(url, offline)
        except Exception as exc:  # noqa: BLE001
            print(f"FAIL {url}: {exc}")
            failed += 1
            continue
        person = parse_profile(html) if html else None
        if not person:
            failed += 1
            continue
        person["url"] = url
        groups[str(person["school"])].append(person)
        if n % 50 == 0:
            print(f"  {n}/{len(urls)}")
    now = dt.datetime.now(dt.UTC)
    date, fetched = now.strftime("%d %B %Y"), now.strftime("%Y-%m-%dT%H:%M:%SZ")
    entries = []
    other: list[dict] = []
    for school, people in sorted(groups.items()):
        if school not in SCHOOLS:
            other += people
            continue
        doc_id, url = SCHOOLS[school]
        path = write_directory(doc_id, school, people, date)
        entries.append((doc_id, f"Faculty directory - {school}", url, path))
        print(f"OK   {doc_id}: {len(people)} people")
    if other:
        path = write_directory(OTHER[0], "Other departments and centres", other, date)
        entries.append(
            (OTHER[0], "Faculty directory - other departments and centres", OTHER[1], path)
        )
        print(f"OK   {OTHER[0]}: {len(other)} people ({sorted({p['school'] for p in other})})")
    update_manifest(entries, fetched)
    total = sum(len(v) for v in groups.values())
    print(f"\n{total} profiles parsed, {failed} skipped; {len(entries)} directories -> {MANIFEST}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
