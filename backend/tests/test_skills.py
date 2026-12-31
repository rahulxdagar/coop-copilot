"""Unless a comment says "made up", every text here is from a real posting seen in December 2026."""

import pytest

from coop.models import Posting, Source
from coop.skills import _NAMES, Kind, find_skills


def skills(text: str, title: str = "Intern") -> dict[str, str]:
    """The names that were found, with the words of the posting."""
    found = find_skills(Posting(Source.LEVER, "b", "1", "C", title, (), "", text))
    return {skill.name: skill.words for skill in found}


@pytest.mark.parametrize(
    ("text", "names"),
    [
        (
            "programming languages: C, C++, Java, JavaScript, SQL, Ruby, Rust, Lua, Haskell",
            {"C", "C++", "Java", "JavaScript", "SQL", "Ruby", "Rust"},
        ),
        ("Experience with PyTorch, Hugging Face or LangChain", {"PyTorch"}),
        ("Build data pipelines in Python and Spark", {"Data engineering", "Python", "Spark"}),
        ("Node.js, Next.js, Vue.js and ASP.NET", {"Node.js", "Next.js", "Vue", ".NET"}),  # made up
        ("Développement logiciel en Java", {"Software development", "Java"}),  # made up
    ],
)
def test_skills_are_found(text: str, names: set[str]) -> None:
    assert names <= skills(text).keys()


def test_the_words_are_as_the_posting_writes_them() -> None:
    found = skills("Knowledge of React.js and ci/cd", title="Front-End Developer Co-op")
    assert (found["React"], found["CI/CD"], found["Front end"]) == ("React.js", "ci/cd", "Front-End")


@pytest.mark.parametrize(
    "text",
    [
        "Go above and beyond, and go to market with us",
        "The rest of the team is in Ottawa",
        "The salary is $30 CAD per hour",
        "See https://example.com/python.html or write to java@example.net",
        "Employees of class C receive a bonus. R is a letter.",
        "We train the model, serving many customers",
    ],
)
def test_common_words_are_not_skills(text: str) -> None:  # made up
    assert skills(text) == {}


def test_a_skill_in_the_title_is_marked_and_comes_first() -> None:
    [first, *others] = find_skills(
        Posting(Source.LEVER, "b", "1", "C", "Python Intern", (), "", "SQL and Python")
    )
    assert (first.name, first.in_title) == ("Python", True)
    assert [(skill.name, skill.in_title) for skill in others] == [("SQL", False)]


def test_every_name_has_one_kind() -> None:
    names = [name for group in _NAMES.values() for name in group]
    assert len(names) == len(set(names))
    assert set(_NAMES) == set(Kind)
