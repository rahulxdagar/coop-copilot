"""Decides which postings are student jobs in Canada. Rules only, no AI."""

import re

from coop.models import Posting

_STUDENT_TITLE = re.compile(
    r"\b(interns?|internships?|co-?ops?|work[- ]terms?|stagiaires?|student|étudiante?)\b"
    # The French word for internship. "Late Stage" and "Stage Manager" are something else.
    r"|(^|[-\u2013\u2014|(]\s*)stage\b(?! manager)",
    re.IGNORECASE,
)
_STUDENT_TYPE = re.compile(r"\b(intern|internship|co-?op|student|stage|stagiaire)\b", re.IGNORECASE)

_CANADA = re.compile(
    r"\b(canada|ontario|british columbia|alberta|manitoba|saskatchewan|nova scotia|new brunswick|newfoundland"
    r"|prince edward island|qu[eé]bec|toronto|ottawa|montr[eé]al|vancouver|calgary|edmonton|waterloo"
    r"|kitchener|mississauga|markham|winnipeg|halifax|burnaby|oakville|brampton|guelph|kanata|gatineau|laval"
    r"|north york|etobicoke|saskatoon|regina|fredericton|moncton|kelowna)\b",
    re.IGNORECASE,
)
# "CA" is left out on purpose: in these fields it nearly always means California.
_PROVINCE_CODE = re.compile(r",\s*(ON|BC|QC|AB|MB|SK|NS|NB|NL|PE)\b")
_ELSEWHERE = re.compile(
    r"\b(california|washington|iowa|usa?|united states)\b|,\s*(CA|WA|IA)\b", re.IGNORECASE
)


def is_student_job(posting: Posting) -> bool:
    return bool(
        _STUDENT_TITLE.search(posting.title)
        or (posting.employment_type and _STUDENT_TYPE.search(posting.employment_type))
    )


def is_in_canada(posting: Posting) -> bool:
    return any(_is_canadian(location) for location in posting.locations)


def is_wanted(posting: Posting) -> bool:
    return is_student_job(posting) and is_in_canada(posting)


def _is_canadian(location: str) -> bool:
    if re.search(r"\b(?i:canada)\b|\bCAN\b", location) or _PROVINCE_CODE.search(location):
        return True
    # Ontario, California and Vancouver, Washington are real places too.
    return bool(_CANADA.search(location)) and not _ELSEWHERE.search(location)
