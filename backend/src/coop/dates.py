"""Finds months, seasons and years in a sentence (with plain punctuation, see Sentence)."""

import re
from datetime import date
from typing import NamedTuple

from coop.facts import Season, YearMonth

_MONTHS = {
    name: number
    for number, names in enumerate(
        [
            "january jan janvier",
            "february feb février",
            "march mar mars",
            "april apr avril",
            "may mai",
            "june jun juin",
            "july jul juillet",
            "august aug août",
            "september sept sep septembre",
            "october oct octobre",
            "november nov novembre",
            "december dec décembre",
        ],
        start=1,
    )
    for name in names.split()
}
_SEASONS = {
    "winter": Season.WINTER,
    "hiver": Season.WINTER,
    "spring": Season.SPRING,
    "printemps": Season.SPRING,
    "summer": Season.SUMMER,
    "été": Season.SUMMER,
    "fall": Season.FALL,
    "autumn": Season.FALL,
    "automne": Season.FALL,
}
SEASON_MONTHS = {
    # The months a term can start in. "Spring" is January in the US and May at Waterloo.
    Season.WINTER: {12, 1, 2},
    Season.SPRING: {1, 2, 3, 4, 5},
    Season.SUMMER: {4, 5, 6, 7},
    Season.FALL: {8, 9, 10},
}

_GRADUATION_MONTHS = {
    # For graduation dates. "Winter 2027" can mean January or December 2027, so it covers the whole year.
    Season.WINTER: (1, 12),
    Season.SPRING: (1, 6),
    Season.SUMMER: (5, 9),
    Season.FALL: (8, 12),
}

MONTH = rf"(?:{'|'.join(sorted(_MONTHS, key=len, reverse=True))})\b\.?"
SEASON = rf"(?:{'|'.join(_SEASONS)})\b"
YEAR = r"(?:20[2-3]\d\b|'?[2-3]\d\b(?!\s*(?:-|hours?|weeks?|months?|years?|days?|%|,\d)))"
FULL_YEAR = r"20[2-3]\d\b"
_ABOUT = r"(?:(?:early|mid|late)[-\s]*(?:to-)?)*"
_DAY = r"(?:\d{1,2}(?:st|nd|rd|th)?\b,?\s*)"
_OR_MONTHS = rf"(?:\s*(?:,|/|\b(?:or|and|ou|et)\b)+\s*(?:(?:or|and)\s+)?{MONTH})*"

# "May 2027", "May 3, 2027", "May/June 2027", "January, February, or March 2027"
MONTH_YEAR = re.compile(
    rf"\b(?P<month>{MONTH}){_OR_MONTHS}\s*{_DAY}?(?:of\s+)?,?\s*(?P<year>{FULL_YEAR})", re.IGNORECASE
)
# "Summer 2027", "Fall 26", "summer of 2027", "spring/summer 2028"
SEASON_YEAR = re.compile(
    rf"\b(?P<season>{SEASON})(?:\s*(?:/|or|and|&|,)\s*(?P<other>{SEASON}))*\s*(?:of\s+|term\s+)?"
    rf"(?P<year>{YEAR})",
    re.IGNORECASE,
)
# "May - December 2027", "May 17, 2027 - December 17, 2027", "May 10 to August 20, 2027"
MONTH_RANGE = re.compile(
    rf"\b(?P<month>{MONTH}){_OR_MONTHS}\s*(?P<day>{_DAY})?(?P<year>{FULL_YEAR})?\s*(?:-|to|until|through|à|au)\s*{_ABOUT}"
    rf"(?P<end_month>{MONTH})\s*(?P<end_day>{_DAY})?,?\s*(?P<end_year>{FULL_YEAR})",
    re.IGNORECASE,
)
# "January 31st, 2027", "31 January 2027", "January 4th"
_DAY_NUMBER = r"(?P<{}>[0-3]?\d)(?:st|nd|rd|th|er)?\b"
DAY = re.compile(
    rf"\b(?:(?P<month>{MONTH})\s*{_DAY_NUMBER.format('day')}"
    rf"|{_DAY_NUMBER.format('day_first')}\s*(?:of\s+)?(?P<month_after>{MONTH}))"
    rf"(?:,?\s*(?P<year>{FULL_YEAR}))?",
    re.IGNORECASE,
)
_TWO_MONTHS = re.compile(rf"\b(?P<first>{MONTH})\s*/\s*(?P<second>{MONTH})\s*{FULL_YEAR}", re.IGNORECASE)
YEAR_ALONE = re.compile(rf"\b(?P<year>{FULL_YEAR})")


def month_number(name: str) -> int:
    return _MONTHS[name.rstrip(".").casefold()]


def names_two_terms(text: str) -> bool:
    """ "January/May 2027" are two terms, and "May/June 2027" is one."""
    if match := _TWO_MONTHS.search(text):
        return month_number(match["second"]) - month_number(match["first"]) > 1
    return False


def day_after(match: re.Match[str], earliest: date | None) -> date | None:
    """The day in a DAY match. Without a year, it is the first such day that is not before `earliest`."""
    month = month_number(match["month"] or match["month_after"])
    day = int(match["day"] or match["day_first"])
    try:
        if match["year"]:
            return date(int(match["year"]), month, day)
        if earliest is None:
            return None
        this_year = date(earliest.year, month, day)
        return this_year if this_year >= earliest else date(earliest.year + 1, month, day)
    except ValueError:
        return None  # Such as February 30.


def season_named(name: str) -> Season:
    return _SEASONS[name.casefold()]


def year_number(text: str) -> int:
    return 2000 + int(text[-2:])


class Period(NamedTuple):
    first: YearMonth
    last: YearMonth


def periods(text: str) -> list[Period]:
    """Every date in the text, in order, as the widest stretch of months it can mean."""
    taken: list[tuple[int, int, Period]] = []

    def add(match: re.Match[str], first: int, last: int) -> None:
        if all(match.end() <= start or match.start() >= end for start, end, _ in taken):
            year = year_number(match["year"])
            taken.append((match.start(), match.end(), Period(YearMonth(year, first), YearMonth(year, last))))

    for match in MONTH_YEAR.finditer(text):
        add(match, month_number(match["month"]), month_number(match["month"]))
    for match in SEASON_YEAR.finditer(text):
        names = [season_named(name) for name in re.findall(SEASON, match[0], re.IGNORECASE)]
        spans = [_GRADUATION_MONTHS[name] for name in names]
        add(match, min(first for first, _ in spans), max(last for _, last in spans))
    for match in YEAR_ALONE.finditer(text):
        add(match, 1, 12)
    return [period for _, _, period in sorted(taken)]
