"""Cuts a posting into sentences and marks the ones that are only "nice to have"."""

import re
from collections.abc import Iterator
from dataclasses import dataclass

from coop.models import Posting

# Two lowercase letters or digits before the full stop, so "B.S. or M.S. Degree" stays whole.
# Some postings forget the space after it ("Summer 2028.You are"), so the space is optional.
_SENTENCE_END = re.compile(r"(?<=[a-z0-9)%][a-z0-9)%][.!?])\s*(?=[A-ZÀ-Ý])")

_OPTIONAL_HEADING = re.compile(
    r"^\W*(preferred|nice[- ]to[- ]have|bonus|good to have|desired|assets?\b|you might also have|en plus"
    r"|atouts?|it's a bonus|these qualifications.* nice to have|requirements\W+nice to have)",
    re.IGNORECASE,
)
_OTHER_HEADING = re.compile(
    r"^\W*(about|additional|application|basic|benefits|candidate|compensation|duration|employment|equal|hourly|how"
    r"|job|key|location|minimum|our|pay|perks|position|qualifications|required|requirements|responsibilities"
    r"|salary|start date|the role|total rewards|use of ai|what|who|why|work model)\b",
    re.IGNORECASE,
)
_LONGEST_HEADING = 60

_OPTIONAL_BEFORE = re.compile(r"\b(prefer|ideally|bonus|nice to have|encouraged|idéalement)", re.IGNORECASE)
_OPTIONAL_AFTER = re.compile(
    r"^\W*(is |are |would be )?(strongly |highly )?(preferred|an? (strong )?(plus|asset|bonus)|nice to have)"
    r"|(preferred|an? (strong )?(plus|asset|bonus)|nice to have|atout)\W*$",
    re.IGNORECASE,
)


# Postings mix curly and straight punctuation. Each character is swapped for exactly one other, so a position
# in the plain text is the same position in the original.
_PLAIN = str.maketrans("\u2018\u2019\u2010\u2011\u2013\u2014", "''----")


@dataclass(frozen=True, slots=True)
class Sentence:
    quote: str
    """The exact words of the posting."""
    text: str
    """The same words with plain dashes and apostrophes, for matching."""
    in_title: bool = False
    in_optional_section: bool = False
    label: str = ""
    """The short line above it, such as "Duration"."""

    def is_optional(self, match: re.Match[str]) -> bool:
        """Whether these words are a wish, as in "PhD preferred", and not a requirement."""
        before = self.text[: match.start()].rsplit(";", 1)[-1]
        after = self.text[match.end() :].split(";", 1)[0]
        return (
            self.in_optional_section
            or bool(_OPTIONAL_BEFORE.search(before))
            or bool(_OPTIONAL_AFTER.search(after))
        )


def sentences(posting: Posting) -> Iterator[Sentence]:
    yield Sentence(posting.title, posting.title.translate(_PLAIN), in_title=True)
    optional = False
    label = ""
    for original in posting.text.split("\n"):
        line = original.translate(_PLAIN)
        if len(line) <= _LONGEST_HEADING and not line.endswith("."):
            if _OPTIONAL_HEADING.search(line):
                optional = True
            elif line.endswith(":") or _OTHER_HEADING.search(line):
                optional = False
        begin = 0
        for end in [*(match.start() for match in _SENTENCE_END.finditer(line)), len(line)]:
            quote = original[begin:end].strip()
            if quote:
                yield Sentence(quote, quote.translate(_PLAIN), in_optional_section=optional, label=label)
            begin = end
        label = original if len(line) <= _LONGEST_HEADING else ""
