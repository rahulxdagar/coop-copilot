# How jobs are put in order

There are several hundred open software, data and AI jobs at a time. [The rules](reading-postings.md) say which of them
rule you out. The fit says which of the others to read first, and which resume to send.

## Skills

A posting is searched for 119 names: 47 about software, 23 about data, 20 about AI, 6 that all of them use, such as
Python, and 23 that are the core of a different job, such as chip design. Other ways to write a name count too, so
"k8s" is Kubernetes, and some names count only when they are written exactly, so that "go" is not Go.

It is a fixed list, so the same words always give the same answer, and each skill can show the words that it came from.
A skill that is not on the list is not seen.

Your own list is in your profile. In the web app you change it under "I have … skills", or by pressing a skill in a
posting, and the jobs move right away.

## Points

| The posting names | Points |
| --- | ---: |
| A skill that you have | 2 |
| A skill that you don't have | -1 |
| The core of a different job, which you don't have | -4 |

A skill in the title counts three times. From 12 points a job is a **strong fit**, from 2 points a **good fit**, and below
that a **long shot**. A job is never a strong fit if only its title is known, or if it probably starts before you can.

Inside each group, jobs that name a start come first and jobs that want somebody right away come last. Then the points
decide, and then the date. The emails use the same order.

The fit never hides a job, and it never changes what the rules say. A strong fit can still have something to check.

## Which resume

You can name one resume for each kind of job: software, data and AI. Each job shows how much of it is about each of the
three, and names the resume for the largest part. Data and AI are added up first, and compared with software. When you
press "I applied", that name goes into your tracker, where you can change it.

## Tested on 31 December 2026

An earlier project had 466 job postings, each judged as a strong, good or weak fit for one real person. **A language
model made those judgments, not a person**, so this shows that the points agree with it, not that they are right.

The points were chosen on one half. This is the other half, 233 jobs:

| This app says | Jobs | Judged strong | Judged good | Judged weak |
| --- | ---: | ---: | ---: | ---: |
| Strong fit | 78 | 52 | 23 | 3 |
| Good fit | 81 | 22 | 45 | 14 |
| Long shot | 74 | 3 | 22 | 49 |

So nearly every strong fit was worth reading, but 25 of the 74 long shots were too. Look at them when you have time.

The kind of resume, software or AI, was the same in 184 of 233 jobs (79%). Always saying "software" would have been right
in 129. The earlier project also had a mixed resume, for 30 of these jobs. Skills alone do not show when that one is
better, so the app shows the mix and leaves it to you.
