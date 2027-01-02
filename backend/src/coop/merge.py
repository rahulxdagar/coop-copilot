"""Finds the same job in several places, and keeps the best copy.

The company's own board is best, then Freehire, which has the text, then the lists on GitHub, which only have
a title. Two jobs on one board are only merged if they have the same number: a company can look for two people
with the same title. In the lists, one job is often there under two names of the company, with the same text.
"""

import re
import unicodedata
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field, replace

from coop.models import Posting, Source
from coop.tracking import Tracked

_RANK = {Source.FREEHIRE: 1, Source.GITHUB: 2}
_SAME_TEXT = 500
"""Letters. Shorter texts can be the same by chance."""

_UUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", re.IGNORECASE)
_GREENHOUSE = re.compile(r"(?:greenhouse.*?(?:/jobs/|token=|:)|gh_jid=)(\d{6,})")
# Workday writes the number of the job at the end, such as "_R-12345", "_JR0099-1" or "_1214294-1".
_WORKDAY = re.compile(r"/job/.*_([A-Z]*-?\d[\w-]*?)(?:-\d{1,2})?(?:/apply.*)?/?(?:\?.*)?$", re.IGNORECASE)
_NUMBER = re.compile(r"(?<![\w.])\d{5,}(?!\w)")


def unique(jobs: Iterable[Tracked]) -> list[Tracked]:
    groups: list[_Group] = []
    by_number: dict[str, _Group] = {}
    by_name: defaultdict[tuple[str, ...], list[_Group]] = defaultdict(list)
    for job in sorted(jobs, key=lambda job: _rank(job.posting)):
        posting = job.posting
        numbers = [posting.key, *_numbers(posting)]
        names = [_name(posting), *_start_of_text(posting)]
        group = next((by_number[number] for number in numbers if number in by_number), None) or next(
            (
                group
                for name in names
                for group in by_name[name]
                if _is_same(group.best.posting, posting, name)
            ),
            None,
        )
        if group is None:
            group = _Group(job)
            groups.append(group)
            for name in names:
                by_name[name].append(group)
        else:
            group.others.append(job)
        for number in numbers:
            by_number.setdefault(number, group)
    return [group.merged() for group in groups]


def find_again(posting: Posting, jobs: Iterable[Tracked]) -> Tracked | None:
    """Looks for a job whose id is gone. Lists give one job a new id now and then.

    The same company, title, length and city is enough here, also on one board. Calling an open job closed is
    worse than missing that one of two similar jobs closed.
    """
    numbers, name, cities = set(_numbers(posting)), _name(posting), _cities(posting)
    for job in jobs:
        if numbers & set(_numbers(job.posting)):
            return job
        if _name(job.posting) == name:
            others = _cities(job.posting)
            if not cities or not others or cities & others:
                return job
    return None


def _rank(posting: Posting) -> tuple[int, bool]:
    """A copy that says "soti" comes after one that says "SOTI"."""
    return _RANK.get(posting.source, 0), posting.company.islower()


@dataclass(slots=True)
class _Group:
    best: Tracked
    others: list[Tracked] = field(default_factory=list)

    def merged(self) -> Tracked:
        if not self.others:
            return self.best
        copies = [self.best.posting, *(job.posting for job in self.others)]
        return replace(
            self.best,
            posting=replace(
                self.best.posting,
                company=_employer(copies),
                terms=next((copy.terms for copy in copies if copy.terms), ()),
                degrees=next((copy.degrees for copy in copies if copy.degrees), ()),
            ),
            first_seen=min(self.best.first_seen, *(job.first_seen for job in self.others)),
            # Two searches on Freehire can find one job, and it has the same key in both.
            also=tuple(
                dict.fromkeys(
                    job.posting.key for job in self.others if job.posting.key != self.best.posting.key
                )
            ),
        )


def _employer(copies: list[Posting]) -> str:
    """Some sites post the jobs of others under their own name. The text says who the employer is."""
    best = copies[0]
    if best.source not in _RANK:
        return best.company
    text = f" {_plain(best.text)} "
    return next((copy.company for copy in copies if f" {company_key(copy.company)} " in text), best.company)


def _numbers(posting: Posting) -> list[str]:
    """What the company's own system calls the job, if a link has it."""
    found = []
    for text in filter(None, (posting.url, posting.origin)):
        if match := _UUID.search(text):
            found.append(match[0].casefold())
        elif match := _GREENHOUSE.search(text):
            found.append(f"greenhouse {match[1]}")
        elif match := _WORKDAY.search(text):
            # Short numbers exist in many companies.
            found.append(f"{company_key(posting.company)} {match[1].casefold()}")
        elif numbers := _NUMBER.findall(text):
            found.append(f"{company_key(posting.company)} {numbers[-1]}")
    return found


def _name(posting: Posting) -> tuple[str, str, str]:
    return company_key(posting.company), _title_key(posting.title), _length_in(posting.title)


def _start_of_text(posting: Posting) -> list[tuple[str, ...]]:
    """The end can differ, because some places add a line about themselves."""
    text = _plain(posting.text[: 2 * _SAME_TEXT])[:_SAME_TEXT]
    return (
        [("text", _title_key(posting.title), _length_in(posting.title), text)]
        if len(text) == _SAME_TEXT
        else []
    )


def _is_same(a: Posting, b: Posting, name: tuple[str, ...]) -> bool:
    is_one_place = (a.source, a.board) == (b.source, b.board)
    if is_one_place and not (name[0] == "text" and a.source is Source.FREEHIRE):
        return False
    cities, others = _cities(a), _cities(b)
    return not cities or not others or bool(cities & others)


_COMPANY_WORDS = re.compile(
    r"\b(inc|ltd|limited|corp|corporation|incorporated|llc|ulc|lp|co|company|canada|canadian|plc|the|group|careers?"
    r"|technology|technologies|financial|international|solutions|systems|services)\b"
)
_SAME_COMPANY = {
    "royal bank": "rbc", "royal bank of": "rbc", "bank of montreal": "bmo", "toronto dominion bank": "td",
    "td bank": "td", "hewlett packard enterprise": "hpe", "hewlett packard": "hpe",
    "advanced micro devices": "amd", "business machines": "ibm",
    "national bank of": "national bank", "bank of nova scotia": "scotiabank",
}  # fmt: skip


def company_key(name: str) -> str:
    """ "Royal Bank of Canada" and "RBC" are one company."""
    words = " ".join(_COMPANY_WORDS.sub(" ", _plain(re.sub(r"\([^)]*\)", " ", name))).split())
    return _SAME_COMPANY.get(words, words) or _plain(name)


_TITLE_WORDS = re.compile(
    r"\b(summer|winter|fall|spring|january|may|september|august|december|april|20\d\d|internships?|interns?"
    r"|co ?ops?|students?|stagiaires?|stages?|programs?|terms?|the|and|or|of|to|start|starting|canada|new"
    r"|months?|mois|weeks?)\b"
)


def _title_key(title: str) -> str:
    """The same for "Data Analyst Intern (Summer 2027)" and "Data Analyst, Co-op"."""
    words = re.sub(r"\bengineering\b", "engineer", _plain(title))
    kept = re.sub(r"\b\d+\b", " ", _TITLE_WORDS.sub(" ", words))
    return " ".join(sorted(set(kept.split()))) or words


def _length_in(title: str) -> str:
    """A job for 4 months and one for 12 months are two jobs."""
    match = re.search(r"((?:\d+\W+(?:to |or |and )?)*\d+)\W*(?:months?|mois)\b", title, re.IGNORECASE)
    return "-".join(re.findall(r"\d+", match[1])) if match else ""


_NOT_A_CITY = re.compile(
    r"\b(canada|ca|can|ontario|on|quebec|qc|british columbia|bc|alberta|ab|manitoba|mb|saskatchewan|sk"
    r"|nova scotia|ns|new brunswick|nb|remote|hybrid|on site|onsite|office|multiple|locations?|downtown"
    r"|greater|area|north america)\b"
)


def _cities(posting: Posting) -> set[str]:
    return {word for place in posting.locations for word in _NOT_A_CITY.sub(" ", _plain(place)).split()}


def _plain(text: str) -> str:
    """Lowercase, without accents and signs."""
    letters = unicodedata.normalize("NFKD", text.casefold().replace("&", " and "))
    return " ".join(
        re.sub(r"[^a-z0-9+#]+", " ", "".join(c for c in letters if not unicodedata.combining(c))).split()
    )
