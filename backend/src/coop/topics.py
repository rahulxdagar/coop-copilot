"""Decides whether a job is about software, data or AI. The app shows only those."""

import re
from enum import StrEnum

from coop.models import Posting


class Topic(StrEnum):
    SOFTWARE = "software"
    """Software, data and AI."""
    OTHER = "other"
    UNSURE = "unsure"
    """An internship program for every team, so it can have software jobs."""


# These contain the words below, but are other jobs.
_LOOKS_LIKE_SOFTWARE = re.compile(
    r"\b((business|sales|talent|product|content|curriculum|real estate|land|community) develop(ment|er)s?"
    r"|data (entry|cent(er|re)s?)|web content|développement des affaires)\b",
    re.IGNORECASE,
)
_SOFTWARE = re.compile(
    # Software
    r"\b(software|logiciels?|develop(er|ers|ment)|développ\w*|programm(er|ing|eur|euse)|full[- ]?stack"
    r"|back[- ]?end|front[- ]?end|web|mobile|android|devops|site reliability|cloud|infrastructure|platforms?"
    r"|cyber\w*|application security|security engineer\w*|compilers?|distributed systems?|systems? analyst"
    r"|forward deployed|java|python|qa|quality assurance|test automation|computer science|informatique"
    r"|information technology|firmware|embedded"
    # Data
    r"|data (engineer|scien|analy|platform|quality|governance|architect|management|warehous|visuali)\w*"
    r"|data specialists?|données|databases?|analytics|business intelligence|quantitative\w*"
    # AI
    r"|machine learning|deep learning|reinforcement learning|artificial intelligence"
    r"|intelligence artificielle|gen ?ai|ai (\w+ )?engineer\w*|computer vision|nlp|llms?"
    r"|applied (scien|research)\w*|research engineer\w*)\b",
    re.IGNORECASE,
)
_OTHER = re.compile(
    r"\b(mechanical|electrical|electromechanical|mechatronics|civil|chemical|mining|geolog\w*|rf|analog"
    r"|silicon|physical design|hardware|asic|soc|dft|(digital|product|content|ux|graphic) design\w*"
    r"|(design|digital|systems?) verification|environmental|manufacturing|industriali[sz]ation|supply chain"
    r"|(product|program|project) manage\w*|(product )?applications engineer\w*|ux research\w*"
    r"|finance|financial|accounting|comptabilité|audit|legal|economics|marketing|sales|gtm|customer success"
    r"|human resources|hr|hris|recruit\w*|communications?|events?|business|operations|administration|social"
    r"|policy|health|safety|energy|therm(al|ique)|desktop support|génie (mécanique|électrique|civil))\b",
    re.IGNORECASE,
)
# These count only if nothing else in the title points to another job, as in "AI Hardware".
_SOFTWARE_HINT = re.compile(r"\b(AI|IA|ML|IT|BI|iOS|SRE|SDE|SWE|GPU|MScAC|[Dd]ata|Quality Engineer\w*)\b")
# A title such as "Research Intern" does not say it, but a text that names three of these does.
_TOOLS = re.compile(
    r"\b(python|java|javascript|typescript|kotlin|swift|rust|golang|sql|react|pytorch|tensorflow|linux|git|docker"
    r"|kubernetes|apis?|algorithms?|algorithmes?|llms?|coding|programming|programmation"
    r"|computer science|informatique|machine learning|reinforcement learning|deep learning|ai agents?|agentic"
    r"|software (?:engineer\w*|develop\w*)|data (?:pipelines?|structures?|analysis|engineering|science))\b"
    r"|(?<!\w)c(?:\+\+|#)",
    re.IGNORECASE,
)
_TOOLS_NEEDED = 3
_ANY_TEAM = re.compile(
    r"\W*((20\d\d|summer|winter|fall|spring|january|may|september|internships?|interns?|co-?ops?|students?|programs?"
    r"|programmes?|tech(nology)?|opportunit(y|ies)|experience|general|various|positions?|assessed)\W*)+",
    re.IGNORECASE,
)
# Some employers call every student job one: "Civil Maintenance Development Student" is not about software.
_DEVELOPMENT_STUDENT = re.compile(r"\bdevelopment (?=students?\b)", re.IGNORECASE)


def topic(posting: Posting) -> Topic:
    title = _LOOKS_LIKE_SOFTWARE.sub("business", _DEVELOPMENT_STUDENT.sub("", posting.title))
    if _SOFTWARE.search(title):
        return Topic.SOFTWARE
    if _OTHER.search(title):
        return Topic.OTHER
    if _SOFTWARE_HINT.search(title):
        return Topic.SOFTWARE
    if len({match[0].casefold() for match in _TOOLS.finditer(posting.text)}) >= _TOOLS_NEEDED:
        return Topic.SOFTWARE
    return Topic.UNSURE if _ANY_TEAM.fullmatch(title) else Topic.OTHER
