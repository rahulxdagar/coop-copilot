from coop.plaintext import html_to_text


def test_one_line_per_paragraph_and_bullet() -> None:
    html = "<h2>You have</h2><ul><li>Python</li><li><p>3+ years</p></li></ul>Apply<br>now"
    assert html_to_text(html) == "You have\nPython\n3+ years\nApply\nnow"


def test_inline_tags_do_not_split_a_sentence() -> None:
    assert html_to_text("Maximum <b>3 years</b> of\n  experience") == "Maximum 3 years of experience"


def test_entities_and_odd_spaces_become_normal_text() -> None:
    assert html_to_text("R&amp;D&nbsp;&nbsp;team") == "R&D team"


def test_scripts_and_styles_are_dropped() -> None:
    assert html_to_text("<style>p{}</style>Hello<script>alert(1)</script>") == "Hello"
