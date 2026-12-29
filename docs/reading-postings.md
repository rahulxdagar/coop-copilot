# How requirements are read

A posting is plain text written for people. Fixed rules look for nine things in it: term length, start date, years of
experience, education, graduation date, returning to school, a specific school, permission to work, and the last day to
apply.

## The rules never guess

Every answer has one of three states:

| State | Meaning | Example |
| --- | --- | --- |
| Found | The wording is plain | "Duration: 4, 8 or 12 months" gives 4 to 12 months |
| Unclear | The posting mentions it, but the rules cannot tell what it means, or it says two different things | A title says summer 2027 and the text says winter 2027 |
| Unknown | Nothing about it was found | |

Found and unclear answers always come with the exact sentence. The sentence is cut out of the posting, never rewritten.

Some cases that need care:

- **A wish is not a requirement.** "PhD preferred", and everything under a heading such as "Nice to have", is not held
  against you.
- **Similar words, other meaning.** "Graduating in winter 2027" is not a start date, "3+ years completed" is not work
  experience, and "regardless of citizenship" is not a work permit rule.
- **Two languages.** Some Quebec postings are in French, so the main rules know both.

## The last day to apply

Most companies never give one. Some write it in the text, and Greenhouse has a field for it, which wins over the text.

- "Apply by January 5" has no year. It means the first January 5 after the job was posted.
- A deadline from before the job was posted is a typing mistake, so it is "unclear" and you see the sentence.
- Greenhouse gives a moment, such as 3 AM in Toronto, and not a day. The app shows the last full day.

## Conflicts

The facts are compared with a profile (`backend/profile.example.json`). A **conflict** means that the posting, taken
word for word, rules you out. A **check** means that it depends on something else, such as your nationality under US
export rules. A conflict never hides a job. It shows the sentence, and you decide.

## Measured on 29 December 2026

The rules were written against the 70 open jobs on the 40 boards. Then they were run on 95 student postings from 36
company boards that had never been used before, most of them in the US:

- **204 of 235 answers were right (87%)**, by a first review of each answer against its sentence. 12 of the 31 wrong
  ones came from one company that repeats the same text.
- The most common mistakes were "bachelor's or higher" read as bachelor's only, and pay tables read as requirements.
  Those were fixed afterwards, so the number above is from before the fixes.
- In 8,059 postings of all kinds, all 11,264 quotes appear word for word in their posting.
- One posting takes about 3 milliseconds.
- In the same 8,059 postings, 113 gave a deadline: 64 in the text and 49 in the field. Each date from the text was compared
  with its sentence, and all were right. None of the 44 open software jobs for students gave one.

This is a first measurement. A set of postings labelled by hand, with precision and recall, is planned for Phase 3.

## Known limits

- A requirement in unusual words is missed, and then shows as "unknown". Always read the posting before applying.
- Year of study ("3rd or 4th year students") and minimum grades are not read yet.
- When a job offers two sets of dates, the start is "unclear" and only the first length is used.
