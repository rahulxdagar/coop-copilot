"""Reads the requirements out of a posting with fixed rules.

Each rule answers "found" only when the wording is plain. When a posting mentions the subject in a way the
rule does not understand, or says two different things, the answer is "unclear", with the words themselves.
"""

import re
from collections.abc import Sequence
from datetime import date, datetime

from coop.dates import (
    DAY,
    MONTH_RANGE,
    MONTH_YEAR,
    SEASON,
    SEASON_MONTHS,
    SEASON_YEAR,
    YEAR,
    YEAR_ALONE,
    day_after,
    month_number,
    names_two_terms,
    periods,
    season_named,
    year_number,
)
from coop.facts import (
    Degree,
    Education,
    Experience,
    Fact,
    Facts,
    Graduation,
    Method,
    Months,
    Season,
    Start,
    Status,
    WorkAuthorization,
    found,
    unclear,
)
from coop.models import Posting
from coop.sentences import Sentence, sentences

_WORDS = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]
_NUMBER = rf"(?:\d{{1,2}}(?!\d)|(?:{'|'.join(_WORDS)})\b)(?:\s*\(\d{{1,2}}\))?"


def extract(posting: Posting) -> Facts:
    parts = tuple(sentences(posting))
    return Facts(
        term_length=term_length(parts),
        start=start(parts, posting.published_at, posting.terms),
        experience=experience(parts),
        education=education(parts) if posting.text else _listed_degrees(parts, posting.degrees),
        graduation=graduation(parts),
        returns_to_school=returns_to_school(parts),
        school=school(parts),
        work_authorization=work_authorization(parts),
        deadline=deadline(parts, posting),
        starts_now=starts_now(parts),
        french=french(parts),
        other_language=other_language(parts),
        coop_program=_asks(_COOP_PROGRAM, parts),
        clearance=_asks(_CLEARANCE, parts),
        publications=_asks(_PUBLICATIONS, parts, unless=_OR_OTHER_PROOF),
        waiting_list=_asks(_WAITING_LIST, parts),
        unread=Fact() if posting.text else found(True, method=Method.FIELD),
    )


def _number(text: str) -> int:
    word = text.split("(")[0].strip().casefold()
    return int(word) if word.isdecimal() else _WORDS.index(word) + 1


# --- How long ---

_DURATION = re.compile(
    rf"\b(?P<numbers>{_NUMBER}(?:(?:\s*(?:-|,|/|to|or|and|à|ou)\s*)+{_NUMBER})*)"
    r"\s*(?P<more>\+|or more)?[\s-]*(?:consecutive\s+|full\s+)?(?P<unit>month|week|mois|semaine)s?\b"
    r"(?P<later>\s+(?:or more|at least|minimum))?(?P<year>\s*(?:to|-)\s*(?:1|one|a) year\b)?",
    re.IGNORECASE,
)
_ABOUT_THE_JOB = re.compile(
    r"\b(interns?\b|internship|co-?op|stage|term|duration|length|assignment|placement|program|position|contract"
    r"|availab|commit|full[- ]time|durée)",
    re.IGNORECASE,
)
_NOT_THE_JOB = re.compile(
    r"\b(experience|vacation|holidays?|leave|time off|notice|probation|parental|within|every|first|past|last"
    r"|ago|old|bonus|remotely|abroad|vest|coverage|earlier|later|prendre|(can|may) take)\b",
    re.IGNORECASE,
)
_AT_LEAST = re.compile(r"\b(minimum|at least|min|au moins)\b(\W+\w+){0,3}\W*$", re.IGNORECASE)
_NEARBY = 45


def term_length(parts: Sequence[Sentence]) -> Fact[Months]:
    clear: list[tuple[Months, str]] = []
    vague: list[str] = []
    for part in parts:
        for match in _DURATION.finditer(part.text):
            around = part.text[max(0, match.start() - _NEARBY) : match.end() + _NEARBY]
            if _NOT_THE_JOB.search(around):
                continue
            if match.start() == 0 and _ABOUT_THE_JOB.search(part.label):
                # A heading "Duration" with "6 months" or "4 months, starting in May" under it.
                clear.append((_months(match, part.text), f"{part.label}\n{part.quote}"))
                continue
            if part.in_title or _ABOUT_THE_JOB.search(part.text):
                clear.append((_months(match, part.text), part.quote))
            else:
                vague.append(part.quote)
    if clear:
        first, _ = clear[0]
        clash = next((quote for value, quote in clear if not _overlap(first, value)), None)
        return unclear(clear[0][1], clash) if clash else found(first, clear[0][1])
    return _length_from_dates(parts) or (unclear(vague[0]) if vague else Fact())


def _months(match: re.Match[str], text: str) -> Months:
    values = [_number(number) for number in re.findall(_NUMBER, match["numbers"], re.IGNORECASE)]
    if match["unit"].casefold() in ("week", "semaine"):
        # Schools call 12 weeks three months and 16 weeks four months.
        values = [max(1, round(weeks / 4.345)) for weeks in values]
    if match["year"]:
        values.append(12)
    open_ended = match["more"] or match["later"] or _AT_LEAST.search(text[: match.start()])
    return Months(min(values), None if open_ended else max(values))


def _overlap(a: Months, b: Months) -> bool:
    return (b.maximum is None or a.minimum <= b.maximum) and (a.maximum is None or b.minimum <= a.maximum)


_START_DATE = re.compile(r"\bstart date\W*$", re.IGNORECASE)


def _length_from_dates(parts: Sequence[Sentence]) -> Fact[Months] | None:
    """ "May - December 2027" is eight months. Exact days win over whole months."""
    ranges = [
        (match, part.quote)
        for part in parts
        if (match := _job_dates(part)) and not _START_DATE.search(part.text[: match.start()])
    ]
    ranges.sort(key=lambda pair: not (pair[0]["day"] and pair[0]["end_day"]))
    if not ranges:
        return None
    match, quote = ranges[0]
    end_year = year_number(match["end_year"])
    start_year = year_number(match["year"]) if match["year"] else end_year
    months = (end_year - start_year) * 12 + month_number(match["end_month"]) - month_number(match["month"])
    if match["day"] and match["end_day"]:
        months = round(months + (_digits(match["end_day"]) - _digits(match["day"])) / 30.4)
    else:
        months += 1
    return found(Months(months, months), quote) if 1 <= months <= 24 else unclear(quote)


def _digits(text: str) -> int:
    return int(re.sub(r"\D", "", text))


# --- When ---

_OTHER_DATE = re.compile(
    r"graduat|diplôm|fin d'études|deadline|apply (by|before)|applications? |interview|posted|recently|hired"
    r"|job posting|hear back",
    re.IGNORECASE,
)
_START_BEFORE = re.compile(r"\b(start|begin|commenc|début|démarr|from\b|available)", re.IGNORECASE)
_START_AFTER = re.compile(r"^\W*start\b", re.IGNORECASE)
_TERM_WORD = re.compile(
    r"\b(term|interns?\b|internship|co-?op|stage|stagiaire|semester|session|program)", re.IGNORECASE
)
_SEVERAL_SEASONS = re.compile(
    rf"\b{SEASON}\s*(?:{YEAR})?\s*(?:,|/|&|\b(?:or|and|et|ou)\b)+\s*(?:(?:or|and|&)\s*)?{SEASON}\s*{YEAR}",
    re.IGNORECASE,
)
_OTHER_DATES_TOO = re.compile(
    r"\bother (periods?|dates?|terms?) (are )?(possible|available|considered)\b", re.IGNORECASE
)
_SEASON_TERM = re.compile(rf"\b{SEASON}\W*(?:co-?op|term|session|intern)", re.IGNORECASE)
_SEASON_OR_YEAR = re.compile(rf"\b{SEASON}|{YEAR_ALONE.pattern}", re.IGNORECASE)


def _job_dates(part: Sentence) -> re.Match[str] | None:
    return MONTH_RANGE.search(part.text) if _may_date_the_job(part) else None


def _may_date_the_job(part: Sentence) -> bool:
    return part.in_title or not _OTHER_DATE.search(part.text)


def start(
    parts: Sequence[Sentence], published_at: datetime | None = None, terms: Sequence[str] = ()
) -> Fact[Start]:
    """What the posting says wins over the terms of a list."""
    said = _start_said(parts, published_at)
    if said.status is not Status.UNKNOWN:
        return said
    listed = [match for term in terms if (match := SEASON_YEAR.fullmatch(term))]
    if len(listed) != 1:
        return Fact(status=Status.UNCLEAR) if listed else said
    (match,) = listed
    value = Start(year_number(match["year"]), None, season_named(match["season"]))
    return found(value, method=Method.FIELD)


def _start_said(parts: Sequence[Sentence], published_at: datetime | None) -> Fact[Start]:
    months: list[tuple[Start, str]] = []
    seasons: list[tuple[Start, str]] = []
    vague: list[str] = []
    for part in filter(_may_date_the_job, parts):
        about_the_term = part.in_title or bool(_TERM_WORD.search(part.text))
        several = _SEVERAL_SEASONS.search(part.text) if about_the_term else None
        # "Hiver/Winter 2027" is one season in two languages.
        if several and len(_seasons(several[0])) > 1:
            return unclear(part.quote)
        if _OTHER_DATES_TOO.search(part.text) or names_two_terms(part.text):
            return unclear(part.quote)
        if span := MONTH_RANGE.search(part.text):
            year = year_number(span["year"] or span["end_year"])
            months.append((Start(year, month_number(span["month"]), None), part.quote))
        elif value := _start_month(part):
            months.append((value, part.quote))
        elif about_the_term and (match := SEASON_YEAR.search(part.text)):
            value = Start(year_number(match["year"]), None, season_named(match["season"]))
            seasons.append((value, part.quote))
        elif part.in_title and (named := _apart_in_title(part.text)):
            seasons.append((named, part.quote))
        elif (_SEASON_OR_YEAR if part.in_title else _SEASON_TERM).search(part.text):
            vague.append(part.quote)
    # A posting can link to last year's projects. Years before it was published are not about this job.
    first_year = published_at.year if published_at else 0
    options = [option for option in months + seasons if option[0].year >= first_year]
    if not options:
        return unclear(*vague[:3]) if vague else Fact()
    best, quote = options[0]
    clash = next((other for value, other in options if not _same_term(best, value)), None)
    return unclear(quote, clash) if clash else found(best, quote)


def _apart_in_title(title: str) -> Start | None:
    """ "2027 Summer Student" and "Summer Intern 2027": one season and one year, not next to each other."""
    names = _seasons(title)
    years = {match["year"] for match in YEAR_ALONE.finditer(title)}
    return Start(year_number(*years), None, *names) if len(names) == len(years) == 1 else None


def _seasons(text: str) -> set[Season]:
    return {season_named(name) for name in re.findall(rf"\b{SEASON}", text, re.IGNORECASE)}


def _start_month(part: Sentence) -> Start | None:
    for match in MONTH_YEAR.finditer(part.text):
        before, after = part.text[: match.start()], part.text[match.end() :]
        if part.in_title or _START_BEFORE.search(before) or _START_AFTER.search(after):
            return Start(year_number(match["year"]), month_number(match["month"]), None)
    return None


def _same_term(a: Start, b: Start) -> bool:
    return a.year == b.year and bool(_possible_months(a) & _possible_months(b))


def _possible_months(value: Start) -> set[int]:
    if value.month:
        return {value.month}
    return SEASON_MONTHS[value.season] if value.season else set(range(1, 13))


# --- Years of experience ---

_YEARS = re.compile(
    r"(?P<limit>\b(?:max(?:imum)?\.?(?: of)?|not? more than|less than|fewer than|under|up to)\s+)?"
    rf"\b(?P<low>{_NUMBER})\s*(?:\+|or more)?"
    rf"(?:\s*(?:-|to)\s*(?P<high>{_NUMBER})\s*(?P<high_plus>\+)?)?"
    r"\s*(?:years?|yrs?)\b(?P<rest>.{0,70})",
    re.IGNORECASE,
)
_WORK = re.compile(r"\bexperience\b", re.IGNORECASE)
_SCHOOL = re.compile(
    r"\b(university|college|education|study|studies|school|degree|program|completed|coursework)\b",
    re.IGNORECASE,
)
# "Completed one or more co-op terms of firmware development."
_EARLIER_TERMS = re.compile(
    r"\bcomplet(ed|ion of) (at least )?(one|two|three|[1-3])( or more)? ([\w-]+ ){0,2}"
    r"(co-?op|work|internship)[- ](terms?|placements?)\b"
    r"|\b(one|two|three|[1-3])\+?( or more)? (previous|prior|past) ([\w-]+ ){0,3}"
    r"(co-?ops?|internships?|work terms?)\b",
    re.IGNORECASE,
)
# "As a full-time employee, we would require 5 years": this job does not.
_NOT_YOURS = re.compile(
    r"\b(our|combined|collective|we have|we've|would (require|need))\b.{0,30}$", re.IGNORECASE
)
_MOST_YEARS = 20
"""More is the age of the company."""


def experience(parts: Sequence[Sentence]) -> Fact[Experience]:
    lows: list[tuple[int, str]] = []
    highs: list[tuple[int, str]] = []
    for part in parts:
        for match in _YEARS.finditer(part.text):
            work = _WORK.search(match["rest"])
            if not work or _SCHOOL.search(match["rest"][: work.start()]):
                continue
            low = _number(match["low"])
            if low > _MOST_YEARS or _NOT_YOURS.search(part.text[: match.start()]):
                continue
            if match["limit"]:
                highs.append((low, part.quote))
            elif not part.is_optional(match):
                lows.append((low, part.quote))
                if match["high"] and not match["high_plus"]:
                    highs.append((_number(match["high"]), part.quote))
    if not lows and not highs:
        earlier = (
            part for part in parts if (m := _EARLIER_TERMS.search(part.text)) and not part.is_optional(m)
        )
        return next((unclear(part.quote) for part in earlier), Fact())
    # With several numbers, the strictest one decides.
    low_value, low_quote = max(lows, default=(None, None), key=lambda pair: pair[0] or 0)
    high_value, high_quote = min(highs, default=(None, None), key=lambda pair: pair[0] or 0)
    quotes = [quote for quote in (low_quote, high_quote) if quote]
    if low_value is not None and high_value is not None and low_value > high_value:
        return unclear(*quotes)
    return found(Experience(low_value, high_value), *quotes)


# --- Education ---

_LEVELS = {
    Degree.BACHELOR: re.compile(
        r"\b(?i:bachelor(?:'?s)?|undergrad(?:uate)?s?|college (?:or graduate|students?)|baccalauréat)\b"
        r"|\bB\.?S\.?(?:c\b\.?)?(?![\w.])|\bB\.?(?:A\.?Sc|Eng)\b"
    ),
    Degree.MASTER: re.compile(
        r"\b(?i:master's|masters|maîtrise|postgraduates?)\b"
        r"|\b(?i:(?<!new )(?<!recent )graduate (?:\w+ )?(?:degree|student|program|co-?op|intern)s?)\b"
        # "Bachelor, Master or PhD", "Master/PhD", "Master degree". One posting writes "Mater".
        r"|\b(?i:(?:bachelor|ph\.?\s?d|doctorate)\S{0,3}\s*(?:(?:,|/|\bor\b|\band\b)\s*)+(?:an? )?mas?ter)\b"
        r"|\b(?i:master(?:\s*(?:,|/|\bor\b|\band\b))+\s*(?:an? )?(?:bachelor|ph\.?\s?d|doctor))"
        r"|\b(?i:master (?:degree|student|program)s?)\b"
        r"|\bMaster (?:of|[12])\b|\bMScAC\b|\bBac ?\+ ?5\b"
        r"|\bM\.?S\.?(?:c\b\.?)?(?![\w.])(?! (?:Office|Excel|Word|Teams|Project|SQL))|\bM\.?(?:A\.?Sc|Eng)\b"
    ),
    Degree.PHD: re.compile(r"\b(?i:ph\.?\s?d|(?:post-?)?doctora\w*)\b"),
}
_STUDYING = re.compile(
    r"\b(pursu\w+|enrol\w*|working toward\w*|students?|candidates?|completing|completed|degree|program"
    r"|diploma|studying|inscrit\w*|étudi\w*|diplôme)\b",
    re.IGNORECASE,
)
_ANY_DEGREE = re.compile(
    r"\b(pursu?ing|enrol\w* (?:in|at)|working toward\w*)\b.{0,60}?"
    r"\b(degree|diploma|program|post-secondary|university|college|institution)\b"
    r"|\bdegree\b.*\bin progress\b",
    re.IGNORECASE,
)
_ADVANCED = re.compile(r"\badvanced degree\b", re.IGNORECASE)
_OR_HIGHER = re.compile(r"(?<!year )\bor (?:higher|above|greater)\b", re.IGNORECASE)
_NOT_A_REQUIREMENT = re.compile(
    r"[$€£]\s?\d|\b(compensation|salary|hourly|discriminat\w*|harassment)\b", re.IGNORECASE
)
# "You have a degree, or are working toward one" does not ask for a current student.
_ENROLLED = re.compile(
    r"\b(pursu?ing|pursuit|enrol|students?\b|in progress|working towards? (?!one\b)|graduating"
    r"|inscrit|prépare)",
    re.IGNORECASE,
)

_OR_FINISHED = re.compile(
    r"\b(completed|obtained|finished|earned) or (are |is |be )?(currently )?"
    r"(in progress|pursuing|enrolled|working)"
    r"|\b(in progress|pursuing|enrolled in|working towards?) or (have |has |having )?(recently )?"
    r"(completed|obtained|finished|earned)\b",
    re.IGNORECASE,
)


def education(parts: Sequence[Sentence]) -> Fact[Education]:
    levels: dict[Degree, Sentence] = {}
    any_level: list[Sentence] = []
    wished: list[str] = []
    for part in parts:
        if not part.in_title and (_NOT_A_REQUIREMENT.search(part.text) or not _STUDYING.search(part.text)):
            continue
        named = {level: match for level, pattern in _LEVELS.items() if (match := pattern.search(part.text))}
        if named and (higher := _OR_HIGHER.search(part.text)):
            named = dict.fromkeys((Degree.MASTER, Degree.PHD), higher) | named
        elif advanced := _ADVANCED.search(part.text):
            named = dict.fromkeys((Degree.MASTER, Degree.PHD), advanced)
        for level, match in named.items():
            if not part.is_optional(match):
                levels.setdefault(level, part)
            elif not part.in_optional_section:
                wished.append(part.quote)
        if named or _COOP_PROGRAM.search(part.text):
            continue
        if (match := _ANY_DEGREE.search(part.text)) and not part.is_optional(match):
            any_level.append(part)
    if levels:
        named_levels = tuple(level for level in Degree if level in levels)
        sources = levels.values()
    elif any_level:
        named_levels = (Degree.ANY,)
        sources = {Degree.ANY: any_level[0]}.values()
    else:
        return unclear(wished[0]) if wished else Fact()
    enrolled = any(
        part.in_title or (_ENROLLED.search(part.text) and not _OR_FINISHED.search(part.text))
        for part in sources
    )
    return found(Education(named_levels, enrolled), *(part.quote for part in sources))


_LISTED = {"Bachelor's": Degree.BACHELOR, "Master's": Degree.MASTER, "PhD": Degree.PHD}


def _listed_degrees(parts: Sequence[Sentence], degrees: Sequence[str]) -> Fact[Education]:
    """The title wins over the field of a list, and "MBA" is no answer for computer science."""
    said = education(parts)
    if said.status is not Status.UNKNOWN or not degrees:
        return said
    levels = tuple(level for name, level in _LISTED.items() if name in degrees)
    if not levels:
        return Fact(status=Status.UNCLEAR)
    return found(Education(levels, enrolled=True), method=Method.FIELD)


_GRADUATE = re.compile(r"\bgraduat(e|es|ing|ion)\b", re.IGNORECASE)
# Which year that is depends on the school, so these are "unclear".
_LAST_YEARS = re.compile(
    r"\b(must be in|only|students?|currently|completing|entering|you are)\b.{0,60}"
    r"\b(penultimate|final|last) year\b(?!['\u2019]s)"
    r"|\bend[- ]of[- ]stud(y|ies) internship|\bstage de fin d'études\b",
    re.IGNORECASE,
)
# "If you are not returning to school (you are graduating in August 2027), ..."
_ONLY_SOME = re.compile(r"^\W*if you('re| are)\b", re.IGNORECASE)
_LATER = re.compile(r"\b(or later|or after|onwards?|no earlier than|after)\b", re.IGNORECASE)
_EARLIER = re.compile(r"\b(or earlier|no later than|before|by)\b", re.IGNORECASE)


def graduation(parts: Sequence[Sentence]) -> Fact[Graduation]:
    for part in parts:
        if "high school" in part.text.casefold() or _ONLY_SOME.search(part.text):
            continue
        after = [
            part.text[match.end() : match.end() + 90]
            for match in _GRADUATE.finditer(part.text)
            if not part.is_optional(match)
        ]
        # "A graduate program ... with a graduation date of June 2028": use the mention that has a date.
        rest = next((text for text in after if periods(text)), None)
        if rest is None:
            continue
        dates = periods(rest)
        earliest = min(period.first for period in dates)
        latest = max(period.last for period in dates)
        if _LATER.search(rest):
            return found(Graduation(earliest, None), part.quote)
        if _EARLIER.search(rest):
            return found(Graduation(None, latest), part.quote)
        return found(Graduation(earliest, latest), part.quote)
    return next(
        (
            unclear(part.quote)
            for part in parts
            if (match := _LAST_YEARS.search(part.text)) and not part.is_optional(match)
        ),
        Fact(),
    )


_RETURN = re.compile(
    r"\breturn(ing)? to (\w+ )?(school|stud(y|ies)|degree|program|university|college|campus)\b(?! before)"
    r"|\b(semester|term)s? (of \w+ )?(remaining|left)\b",
    re.IGNORECASE,
)


def returns_to_school(parts: Sequence[Sentence]) -> Fact[bool]:
    for part in parts:
        if (match := _RETURN.search(part.text)) and not part.is_optional(match):
            return found(True, part.quote)
    return Fact()


_SCHOOL_NAME = r"(?P<school>University of (?:[A-Z][\w-]+ ?)+|(?:[A-Z][\w-]+ )+University)\b"
_ONLY_SCHOOL = re.compile(
    r"\b(?i:only open to|open only to|exclusively for|restricted to)\b.*?" + _SCHOOL_NAME
)


def school(parts: Sequence[Sentence]) -> Fact[str]:
    for part in parts:
        match = re.search(_SCHOOL_NAME, part.text) if part.in_title else _ONLY_SCHOOL.search(part.text)
        if match:
            return found(match["school"].strip(), part.quote)
    return Fact()


# --- Permission to work ---

_EQUAL_OPPORTUNITY = re.compile(
    r"\b(regardless|discriminat\w*|race|religion|protected (by|class|characteristic)|veteran status"
    r"|employment practice|faiths|cultures)\b",
    re.IGNORECASE,
)
_AUTHORIZED = re.compile(
    r"\b(authori[sz]ed|eligible|entitled|legally able|permitted|right|authori[sz]ation) (to|for) work\b"
    r"|\b(valid|legal|have) [\w ]{0,20}work (rights|permit|authori[sz]ation)\b|\bpermis de travail\b"
    r"|\bpermanent residen\w+( status)?,? or (a )?(valid )?work permit\b",
    re.IGNORECASE,
)
_CANADIANS_ONLY = re.compile(
    r"\b(canadian (citizen|permanent resident)|citizens? (of canada|or (a |lawful )?permanent residents?))",
    re.IGNORECASE,
)
# The government pays a part of these jobs, and only for citizens, permanent residents and refugees.
_SUBSIDY = re.compile(
    r"\b(SWPP|student work placement program|canada summer jobs|emplois d'été canada"
    r"|programme de stages pratiques pour étudiants)\b",
    re.IGNORECASE,
)
_SOME_SUBSIDY = re.compile(r"\b(wage subsid\w+|subventions? salariales?)\b", re.IGNORECASE)
_EXPORT = re.compile(
    r"\b(export (administration|control|law|license|regulation)s?|export-controlled|ITAR|controlled goods)\b",
    re.IGNORECASE,
)
_NATIONALITY = re.compile(r"\b(citizen\w*|nationalit\w*|nationals)\b", re.IGNORECASE)
_US_PERSON = re.compile(r"\b(must|qualify|required)\b.{0,80}\bU\.?S\.? persons?\b", re.IGNORECASE)
_SPONSOR = re.compile(
    r"\b(visas?|immigration|work permits?|employment)\s+sponsorship\b"
    r"|\bsponsor\w*\b.{0,30}\b(visas?|work permits?)\b|\bwithout (the need for )?sponsorship\b",
    re.IGNORECASE,
)
_NOT = re.compile(r"\b(not|unable|cannot|without|no|never)\b|n't\b", re.IGNORECASE)


def work_authorization(parts: Sequence[Sentence]) -> Fact[WorkAuthorization]:
    """The strictest rule the posting mentions."""
    answers: dict[WorkAuthorization, str] = {}
    body = [part for part in parts if not part.in_title and not _EQUAL_OPPORTUNITY.search(part.text)]
    for part in body:
        text = part.text
        authorized = _AUTHORIZED.search(text)
        if _US_PERSON.search(text):
            answers.setdefault(WorkAuthorization.CITIZEN_OR_RESIDENT, part.quote)
        elif _EXPORT.search(text) and _NATIONALITY.search(text):
            answers.setdefault(WorkAuthorization.EXPORT_CONTROL, part.quote)
        elif (
            _CANADIANS_ONLY.search(text)
            and not authorized
            and "work permit" not in text.casefold()
            and "preference" not in text.casefold()
        ):
            answers.setdefault(WorkAuthorization.CITIZEN_OR_RESIDENT, part.quote)
        elif _SUBSIDY.search(text):
            answers.setdefault(WorkAuthorization.SUBSIDY, part.quote)
        elif _SPONSOR.search(text):
            kind = WorkAuthorization.NO_SPONSORSHIP if _NOT.search(text) else WorkAuthorization.SPONSORSHIP
            answers.setdefault(kind, part.quote)
        elif authorized:
            answers.setdefault(WorkAuthorization.MUST_BE_AUTHORIZED, part.quote)
    for kind in WorkAuthorization:
        if kind in answers:
            return found(kind, answers[kind])
    unsure = (part for part in body if _NATIONALITY.search(part.text) or _SOME_SUBSIDY.search(part.text))
    return next((unclear(part.quote) for part in unsure), Fact())


# --- Other conditions ---

_COOP_PROGRAM = re.compile(
    r"\b(enrol\w*|registered|registration|inscrit\w*) (in|with|for|à|au|dans) .{0,30}\bco-?op\w* "
    r"(program\w*|work[- ]terms?)\b",
    re.IGNORECASE,
)
_CLEARANCE = re.compile(
    r"\b(security|secret|government|enhanced|reliability|CGP|NATO)( status| security)? clearance\b"
    r"|\bclearance under\b|\breliability status\b|\bcontrolled goods program\b"
    r"|\b(cote|habilitation) (de sécurité|sécuritaire)\b",
    re.IGNORECASE,
)
_PUBLICATIONS = re.compile(
    r"\bat least one (first-author )?(paper|publication)\b"
    r"|\brecord of publications?\b|\bpublication record\b|\btrack record\b.{0,30}\bpublications?\b"
    r"|^\W*((have|proven|strong|multiple|first-author) )*(publications?|papers?) (at|in)\b",
    re.IGNORECASE,
)
_OR_OTHER_PROOF = re.compile(r"\bopen-source\b|\bor (demonstrated|equivalent|substantial)\b", re.IGNORECASE)
_WAITING_LIST = re.compile(
    r"\bno (immediate|current) opening|\bfuture opportunity posting\b|\bpool of qualified candidates\b"
    r"|(?<!growing )(?<!diverse )\btalent pool\b|\bthis posting\b.{0,40}\btalent (pipeline|community)\b",
    re.IGNORECASE,
)


def _asks(
    pattern: re.Pattern[str], parts: Sequence[Sentence], unless: re.Pattern[str] | None = None
) -> Fact[bool]:
    """Found if the posting asks for it. A mere wish does not count."""
    for part in parts:
        match = pattern.search(part.text)
        if match and not part.is_optional(match) and not (unless and unless.search(part.text)):
            return found(True, part.quote)
    return Fact()


_NOW = r"(immediately|as soon as possible|asap|right away|immédiatement|dès que possible)\b"
_START_NOW = re.compile(
    rf"\bstart(s|ing)?( date| work(ing)?)?\W{{0,3}}(is )?{_NOW}"
    rf"|\b(available|availability|disponible)\W{{0,3}}{_NOW}"
    r"|\bimmediate (start|availability)\b",
    re.IGNORECASE,
)
_OPENING_NOW = re.compile(
    r"(?<!no )\b(immediate|urgent) ([\w/-]+ ){0,6}(openings?|vacanc(y|ies)|need|hire)\b", re.IGNORECASE
)


def starts_now(parts: Sequence[Sentence]) -> Fact[bool]:
    if (plain := _asks(_START_NOW, parts)).value:
        return plain
    return next((unclear(part.quote) for part in parts if _OPENING_NOW.search(part.text)), Fact())


_FRENCH_NAME = r"\b(french|français)\b"
_USES_LANGUAGE = (
    r"\b(fluen\w+|proficien\w+|bilingu\w+|command|mastery|communicat\w+|skills?|speak\w*|spoken|written|comfortable"
    r"|knowledge|conversational|maîtrise\w*|compétences?|connaissance|communiqu\w+|parl\w+|aisance|aise|fonctionnels?"
    r"|required|mandatory|needed|obligatoire|requis\w*|exig\w+)\b"
)
_ASKS_FRENCH = re.compile(
    rf"{_USES_LANGUAGE}.{{0,90}}{_FRENCH_NAME}|{_FRENCH_NAME}.{{0,60}}{_USES_LANGUAGE}"
    r"|\bbilingu\w+.{0,20}\b(required|mandatory|role|position)\b"
    rf"|^\W*({_FRENCH_NAME}\W+(english|anglais)|(english|anglais)\W+{_FRENCH_NAME})\W*$",
    re.IGNORECASE,
)
_BASIC_FRENCH = re.compile(
    r"\b(basic|beginner|elementary|some)(-level)? ([\w-]+ ){0,3}french\b"
    r"|\bfrench \W?(basic|beginner|elementary)\b"
    r"|\bnotions? (de |en )?français\b|\bfrançais (de base|débutant)\b"
    r"|\bfrench\b.{0,5}\bwilling\w* to learn\b",
    re.IGNORECASE,
)
_LANGUAGE_OPTIONAL = re.compile(
    r"\b(assets?|atouts?|advantages?|avantages?|a (big )?plus|un plus|prefer\w*|souhait\w*|nice to have"
    r"|not required|desirable)\b",
    re.IGNORECASE,
)
# "Candidates considered for a Quebec position must be fluent in French": the job is in other places too.
_ONLY_IN_QUEBEC = re.compile(
    r"\b(québec|quebec|montreal|montréal) (position|posting|role|location)s?\b", re.IGNORECASE
)
# "We avoid asking for a language other than French": Quebec wants this said when English is asked.
_FRENCH_WORKPLACE = re.compile(
    r"\bfrench-speaking work\b|\bother than french\b|\bautre\w* langue\w*.{0,25}\bque le français\b"
    r"|\boù le français\b",
    re.IGNORECASE,
)
_OTHER_LANGUAGES = (
    r"\b(?P<{}>Mandarin|Cantonese|Chinese|Spanish|German|Japanese|Korean|Portuguese|Italian|Arabic|Hindi|Punjabi"
    r"|Dutch|Hebrew|Russian|Turkish|Vietnamese|Tagalog)\b"
)
_FLUENT = r"(?i:\b(?:fluen\w+|proficien\w+|bilingual|speak\w*|spoken|native|required)\b)"
_ASKS_LANGUAGE = re.compile(
    rf"{_FLUENT}.{{0,50}}{_OTHER_LANGUAGES.format('after')}|{_OTHER_LANGUAGES.format('before')}.{{0,50}}{_FLUENT}"
)
_FRENCH_WORDS = re.compile(r"\b(le|la|les|des|du|et|en|une?|vous|nous|pour|avec|dans)\b", re.IGNORECASE)
_ENGLISH_WORDS = re.compile(r"\b(the|of|and|to|a|you|we|for|with|in|our|your)\b", re.IGNORECASE)


def french(parts: Sequence[Sentence]) -> Fact[bool]:
    """Unclear means that a little French can be enough."""
    maybe: list[str] = []
    for part in parts:
        if _FRENCH_WORKPLACE.search(part.text) or (
            _ONLY_IN_QUEBEC.search(part.text) and _ASKS_FRENCH.search(part.text)
        ):
            maybe.append(part.quote)
        elif basic := _BASIC_FRENCH.search(part.text):
            if not (part.is_optional(basic) or _LANGUAGE_OPTIONAL.search(part.text)):
                maybe.append(part.quote)
        elif (match := _ASKS_FRENCH.search(part.text)) and not (
            part.is_optional(match) or _LANGUAGE_OPTIONAL.search(part.text)
        ):
            return found(True, part.quote)
    if maybe:
        return unclear(maybe[0])
    # A posting with no English version is for somebody who reads French.
    text = " ".join(part.text for part in parts)
    if len(_FRENCH_WORDS.findall(text)) > len(_ENGLISH_WORDS.findall(text)):
        longest = max(parts, key=lambda part: len(_FRENCH_WORDS.findall(part.text)))
        return unclear(longest.quote)
    return Fact()


def other_language(parts: Sequence[Sentence]) -> Fact[str]:
    for part in parts:
        match = _ASKS_LANGUAGE.search(part.text)
        if match and not (part.is_optional(match) or _LANGUAGE_OPTIONAL.search(part.text)):
            return found(match["after"] or match["before"], part.quote)
    return Fact()


# --- Until when you can apply ---

_APPLY_BY = re.compile(
    r"\b(application deadline|deadline (to apply|for appl\w+)|clos(e|ing) date"
    r"|apply (\w+ ){0,3}(by|before|no later than|until)"
    r"|applications? (will )?(close|due|must be (received|submitted|in))[sd]?|(are|is) due"
    r"|(posting|position|role|job|window) (will )?(close|expire)s?"
    r"|submit \w+ (application|resume)\w* (by|before))\b",
    re.IGNORECASE,
)
_SOON_AFTER = 45


def deadline(parts: Sequence[Sentence], posting: Posting) -> Fact[date]:
    if posting.deadline:
        return found(posting.deadline, method=Method.FIELD)
    published = posting.published_at.date() if posting.published_at else None
    for part in parts:
        if match := _APPLY_BY.search(part.text):
            day = DAY.search(part.text, match.end(), match.end() + _SOON_AFTER)
            quote = part.quote
        elif _APPLY_BY.search(part.label):
            # A heading "Deadline to apply" with only the day under it.
            day = DAY.match(part.text)
            quote = f"{part.label}\n{part.quote}"
        else:
            continue
        if day:
            value = day_after(day, published)
            # Some companies write last year by mistake. Nothing closes before it opens.
            is_possible = value and (published is None or value >= published)
            return found(value, quote) if value and is_possible else unclear(quote)
    return Fact()
