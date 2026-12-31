# How requirements are read

A posting is plain text written for people. Fixed rules look for 16 things in it: term length, start date, years of
experience, education, graduation date, returning to school, a specific school, permission to work, the last day to
apply, whether they want somebody right away, French, another language, a co-op program, a security clearance, published
research papers, and whether there is a job at all or only a list for later.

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
export rules, or that the posting mentions something in words that the rules cannot read. Only a job without either is
shown under "nothing against you".

The web app shows the jobs with a conflict last, with the sentence, and you decide. The email only counts them.

Two rules for international students are not obvious from the words of a posting:

- **Some jobs are paid by a program.** The [Student Work Placement Program](https://www.canada.ca/en/employment-social-development/programs/student-work-placements-wage-subsidies/student-work-placements-stem-business.html)
  and Canada Summer Jobs are only for citizens, permanent residents and refugees. A posting often gives just the name.
- **A co-op work permit** is [no longer needed since April 1, 2026](https://www.canada.ca/en/immigration-refugees-citizenship/services/study-canada/work/intern.html)
  for a work placement that the study program requires. Read that page for the conditions.

## Only software, data and AI

A job has to show that it is about one of these. The title counts first, so "Business Development Intern" and
"Mechanical Engineering Intern" are out. When a title such as "Research Intern" does not say it, the text must name at
least three tools or subjects, such as Python, SQL and machine learning.

Which of these jobs fit you best is a separate question: see [fit.md](fit.md).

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

That was with the first nine facts. The rules have changed a lot since, so the 87% is not a number for the rules of today.

## Checked again on 31 December 2026

- In 18,664 postings of all kinds, all 31,057 quotes appear word for word in their posting.
- The Python and the TypeScript version of the check gave the same answer for each of them, with 5 profiles.
- For one real profile, every job that was ruled out was read next to its sentence, and so were the sentences about
  requirements in every job with "nothing against you". The mistakes that this showed are fixed. There is no new accuracy
  number, because the same postings were used to improve the rules.

The same day the app got 839 jobs instead of 105, see [boards.md](boards.md). The jobs that were ruled out, and the
warnings, were read again next to their sentences. That showed more mistakes, such as "international" read as "intern", or
the age of the company read as years of experience. Each one was fixed, with a test made from the real sentence.

A set of postings labelled by hand, with precision and recall, is planned for Phase 3.

## Known limits

- A requirement in unusual words is missed, and then shows as "unknown". Always read the posting before applying.
- "Final year" and "penultimate year" only give a "check". "3rd or 4th year students" and minimum grades are not read.
- **Some jobs have no text**, only a title from a list. Then everything except the season and the degree is "unknown", and the
  first thing to check is the posting itself.
- A range of experience such as "1 to 2 years" is only a "check" if you have more. A plain limit, such as "at most 2 years",
  is a conflict.
- When a job offers two sets of dates, the start is "unclear" and only the first length is used.
