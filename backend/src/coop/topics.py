"""Sorts postings into software jobs, other jobs, and titles that do not say."""

import re
from enum import StrEnum

from coop.models import Posting


class Topic(StrEnum):
    SOFTWARE = "software"
    OTHER = "other"
    UNSURE = "unsure"


# These contain software words but are not software jobs.
_NOT_SOFTWARE = re.compile(
    r"\b(business development|sales engineer\w*|développement des affaires)\b", re.IGNORECASE
)
_SOFTWARE = re.compile(
    r"\b(software|logiciels?|develop(er|ers|ment)|développ\w*|programm(er|ing)|full[- ]?stack|back[- ]?end"
    r"|front[- ]?end|web|mobile|devops|site reliability|cloud|infrastructure|platforms?|databases?"
    r"|cyber ?security|security|machine learning|deep learning|artificial intelligence|computer vision|nlp"
    r"|robotics|firmware|embedded|compilers?|forward deployed|java|python|qa|quality assurance"
    r"|computer science|data (engineer\w*|scien\w*|platform|analy\w*)|research engineer\w*)\b",
    re.IGNORECASE,
)
_SOFTWARE_SHORT = re.compile(r"\b(AI|ML|IT|iOS|SRE|SDE|GPU|MScAC)\b")
_OTHER = re.compile(
    r"\b(mechanical|electrical|electromechanical|mechatronics|civil|chemical|mining|geolog\w*|rf|analog"
    r"|silicon|physical design|hardware|digital design|design verification|digital verification|asic"
    r"|environmental|manufacturing|supply chain|finance|financial|accounting|comptabilité|audit|legal"
    r"|economics|marketing|sales|human resources|hr|recruit\w*|communications?|events?|graphic"
    r"|product design\w*|business|operations|administration|social|policy|health|safety|energy)\b",
    re.IGNORECASE,
)


def topic(posting: Posting) -> Topic:
    title = _NOT_SOFTWARE.sub("business", posting.title)
    if _SOFTWARE.search(title) or _SOFTWARE_SHORT.search(title):
        return Topic.SOFTWARE
    return Topic.OTHER if _OTHER.search(title) else Topic.UNSURE
