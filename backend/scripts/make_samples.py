"""Makes the sample data for the web app from the made-up postings in demo/postings.toml.

Writes two files:
- the jobs of the demo site
- cases that hold the Python and the TypeScript version of the profile check, the fit and the order of the
  jobs to the same answers
"""

import json
import tomllib
from dataclasses import asdict
from datetime import UTC, date, datetime, time
from pathlib import Path

from coop.export import export, facts_as_json, profile_as_json, skills_as_json
from coop.facts import Degree, Months, YearMonth
from coop.matches import Reading, match_all, read_all
from coop.models import Posting, Source
from coop.profile import Profile
from coop.rules import extract
from coop.skills import find_skills
from coop.tracking import Tracked

BACKEND = Path(__file__).parents[1]
POSTINGS = BACKEND / "demo" / "postings.toml"
WEB = BACKEND.parent / "web"
JOBS_FILE = WEB / "public" / "data" / "jobs.json"
CASES_FILE = WEB / "src" / "profile" / "cases.json"

TODAY = date(2026, 12, 29)
"""The demo always looks as it did on this day, so its jobs never go out of date."""

VISITOR = Profile(
    Degree.MASTER,
    YearMonth(2028, 4),
    "Example University",
    2,
    Months(4, 8),
    False,
    YearMonth(2027, 5),
    skills=(
        "Python", "Git", "Linux", "Algorithms", "Software development", "Front end", "Back end", "TypeScript",
        "JavaScript", "React", "HTML and CSS",
        "REST APIs", "Docker", "CI/CD", "Software testing", "SQL", "PostgreSQL", "Databases", "Data analysis",
        "pandas", "Statistics", "Machine learning", "PyTorch", "LLMs",
    ),
    resumes=(("software", "Software"), ("data", "Data"), ("ai", "AI")),
)  # fmt: skip
PROFILES = (
    VISITOR,
    Profile(
        Degree.BACHELOR,
        YearMonth(2027, 12),
        "University of Lakeshore",
        0,
        Months(4, 4),
        True,
        None,
        True,
        skills=("Java", "C++", "Embedded systems", "Excel"),
        resumes=(("software", "Main"),),
    ),
    Profile(Degree.PHD, YearMonth(2027, 8), "Example University", 6, Months(6, 16), False),
    Profile(Degree.MASTER, YearMonth(2027, 4), "", 4, Months(1, 3), False, YearMonth(2026, 11), False, False),
    Profile(Degree.MASTER, YearMonth(2028, 4), "", 1, Months(4, 12), False, YearMonth(2027, 9), False, False),
)

# Wording that the sample postings do not have.
EXTRA_TEXTS = (
    "PhD degree in Physics",
    "Bachelor's degree in Computer Science",
    "Graduating no later than May 2027",
    "Apply by December 28, 2026",
    "Apply by December 29, 2026",
    "Duration: 1 month",
    "Duration: 16 months or more",
    "At least 1 year of experience",
    "Maximum 1 year of experience",
    "Starting in September 2026",
    "Starting in December 2026",
    "Internship in winter 2027",
    "Internship in winter 2026",
    "Duration: 3 months",
    "Duration: 4 months\nDuration: 8 months",
    "Apply by February 30, 2027",
    "Spring/Summer 2027 co-op, 8 months, flexible start February 2027",
    "Internship in spring 2027",
    "Spring 2027 internship\nStart immediately",
    "Start immediately",
    "Immediate opening",
    "Students in their penultimate year of study",
    "At least 1 previous internship",
    "PhD degree preferred",
    "Fluent in French and English",
    "Basic French is required",
    "Nous cherchons une personne pour notre équipe à Montréal. Vous allez écrire des programmes avec nous.",
    "Fluent in Mandarin",
    "You must be enrolled in a co-op program",
    "Must be able to obtain a Secret clearance",
    "Citizenship may be considered",
    "First-author publications at NeurIPS or ICML are required",
    "This is a talent pool for future openings",
    "This position is funded by the Student Work Placement Program",
    "Duration: 12 months\nStarting in May 2027\nMust return to school after the internship",
    "Typically between 1-2 years of relevant experience",
    "We work with Verilog, FPGA boards, Python and PyTorch",
    "",
)


def postings() -> list[Posting]:
    rows = tomllib.loads(POSTINGS.read_text(encoding="utf-8"))["posting"]
    return [
        Posting(
            source=Source.LEVER,
            board="sample",
            id=row["id"],
            company=row["company"],
            title=row["title"],
            locations=tuple(row["locations"]),
            url=f"https://example.com/{row['id']}",
            text=row["text"].strip(),
            deadline=row.get("deadline"),
            published_at=datetime.combine(date.fromisoformat(row["published"]), time(), UTC),
        )
        for row in rows
    ]


def jobs() -> str:
    now = datetime.combine(TODAY, time(14), UTC)
    return export(read_all(Tracked(posting, now) for posting in postings()), VISITOR, now, sample=True)


def cases() -> str:
    extra = [
        Posting(Source.LEVER, "sample", str(n), "Example", "Intern", (), "", text)
        for n, text in enumerate(EXTRA_TEXTS)
    ]
    checked = []
    now = datetime.combine(TODAY, time(14), UTC)
    for posting in [*postings(), *extra]:
        reading = Reading(posting, extract(posting), find_skills(posting), now)
        answers = [match_all([reading], profile, TODAY)[0] for profile in PROFILES]
        checked.append(
            {
                "facts": facts_as_json(reading.facts),
                "skills": skills_as_json(reading.skills),
                "flags": [
                    [
                        {"level": flag.level, "message": flag.message, "quotes": flag.quotes}
                        for flag in match.flags
                    ]
                    for match in answers
                ],
                "fits": [asdict(match.fit) if match.fit else None for match in answers],
                "resumes": [match.resume for match in answers],
            }
        )
    demo = read_all(Tracked(posting, now) for posting in postings())
    content = {
        "today": TODAY.isoformat(),
        "profiles": [profile_as_json(profile) for profile in PROFILES],
        "orders": [[match.posting.key for match in match_all(demo, profile, TODAY)] for profile in PROFILES],
        "postings": checked,
    }
    return json.dumps(content, ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    for file, content in ((JOBS_FILE, jobs()), (CASES_FILE, cases())):
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content, encoding="utf-8")
        print(f"wrote {file.relative_to(BACKEND.parent)}")
