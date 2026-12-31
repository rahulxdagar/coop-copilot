import pytest

from coop.fit import GOOD, STRONG, Level, fit, main_kind
from coop.skills import Kind, Skill


def skill(name: str, kind: Kind = Kind.SOFTWARE, *, in_title: bool = False) -> Skill:
    return Skill(name, kind, in_title, name)


def test_the_points_count_what_you_have_and_what_is_missing() -> None:
    found = fit([skill("Java", in_title=True), skill("SQL", Kind.DATA), skill("Go")], {"Java", "SQL"})
    assert found is not None
    assert found.points == 3 * 2 + 2 - 1
    assert (found.have, found.missing, found.level) == (("Java", "SQL"), ("Go",), Level.GOOD)


def test_the_core_of_another_job_costs_more() -> None:
    chips = [skill("Python", Kind.ANY), skill("Verilog", Kind.OTHER)]
    found = fit(chips, {"Python"})
    assert found is not None
    assert (found.points, found.level) == (2 - 4, Level.LONG_SHOT)


def test_a_job_that_is_not_sure_is_never_a_strong_fit() -> None:
    names = [f"skill {number}" for number in range(STRONG)]
    skills = [skill(name) for name in names]
    sure, unsure = fit(skills, names), fit(skills, names, is_sure=False)
    assert sure is not None
    assert unsure is not None
    assert (sure.level, unsure.level) == (Level.STRONG, Level.GOOD)
    assert sure.points == unsure.points


def test_without_skills_there_is_no_fit() -> None:
    assert fit([skill("Java")], ()) is None


def test_a_posting_that_names_no_skill_is_a_long_shot() -> None:
    found = fit([], {"Java"})
    assert found is not None
    assert (found.level, found.points) == (Level.LONG_SHOT, 0)
    assert GOOD > 0


@pytest.mark.parametrize(
    ("skills", "kind"),
    [
        ([], Kind.SOFTWARE),
        ([skill("Java"), skill("SQL", Kind.DATA)], Kind.SOFTWARE),
        ([skill("Java"), skill("SQL", Kind.DATA, in_title=True)], Kind.DATA),
        ([skill("Java"), skill("SQL", Kind.DATA), skill("LLMs", Kind.AI, in_title=True)], Kind.AI),
        ([skill("Python", Kind.ANY), skill("Verilog", Kind.OTHER)], Kind.SOFTWARE),
    ],
)
def test_main_kind(skills: list[Skill], kind: Kind) -> None:
    assert main_kind(skills) is kind
