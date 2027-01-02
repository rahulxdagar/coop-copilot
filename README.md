# Co-op Copilot

Finding a co-op in Canada as an international student means checking dozens of career pages, then reading each
posting for the one line that rules you out: a graduation date, a work authorization rule, "maximum 3 years of
experience". Co-op Copilot checks the pages every hour and points at that line.

**[Try the demo](https://rahulxdagar.github.io/coop-copilot/)**, with made-up companies. Nothing to install.

![The job feed: a profile sentence, a wall of job tiles, and a posting with the words that rule you out](docs/images/feed.png)

> **Status: early.** The hourly check, the email and the private web app run on AWS since the end of December 2026. The
> private web app shows real jobs behind a login for one person. The companies in the pictures and in the demo are made
> up.

## What works today

**It finds software, data and AI jobs.** It reads [90 company boards and three lists](docs/boards.md). On 31 December 2026
they had 2,930 open student jobs in Canada, and 839 different ones were about software, data or AI. Only these are shown.
A job that is in several places is shown once.

**It puts the jobs that fit you first.** It compares the skills that a posting names with yours, and tells you which of your
resumes to send. In a test with 233 jobs that a language model had judged before, 75 of the 78 "strong fits" were judged
strong or good. [How the fit works](docs/fit.md).

**It reads the requirements and shows what speaks against you**, with the words from the posting:

```
DoorDash: Software Engineer, Intern (Summer 2027) - TOR
  Toronto, ON | starts May 2027, 3 months
  CONFLICT: Asks for at most 2 years of experience, you have 4
    "You are pursuing a B.S. or M.S. Degree in Computer Science or equivalent, have no more than 2 years of full-time
     work experience, and are graduating between Fall 2027 to Summer 2028."
```

It knows the traps for international students, such as jobs that are paid by a program for citizens and permanent
residents. What it cannot read plainly is marked "check", never "fine".
[How it works, how it was measured, and what it misses](docs/reading-postings.md).

**It emails every open job once a day, and new ones within the hour.** Both leave out the jobs that rule you out. You also
hear when a job in your tracker closes or gets a new last day to apply. Nothing is called new twice: each job is claimed in
a log before the email goes out. If something breaks in between, a new job can be missed until the next morning, and the
log shows which one. A job that is posted under two ids counts as one.

**It shows the jobs in a web app.** Your profile is one sentence with blanks. Change an answer, and every job is
checked again on the spot: tiles on the wall flip, and jobs move between "strong fit" and "the wording rules you out".
Open a job to see each requirement, and press one to jump to the marked words in the posting. Press a skill that a
posting names to add it to yours. It fits a phone screen, and works with only a keyboard.

**It keeps track of your applications.** Star a job and it goes to a board with five stages: saved, applied, interview,
offer and closed. The page starts with what to do today: a deadline, a follow-up, an interview. Drag a job to its next
stage, or onto a day to plan it. Each job keeps your notes, the resume version you sent, and a copy of the posting,
because companies often take a posting down before the interview. In the demo everything stays in your browser, and you
can download a copy.

**The private version is the same on every device.** It has one login. Each change goes to a list in the browser first and
then to the server, so a note that you write without a connection arrives later.

![The tracker: two things to do today, a calendar of four weeks, and a board with five stages](docs/images/tracker.png)

The check is written twice, in Python for the email and in TypeScript for the browser. Both must give the same answers
to [one shared set of cases](web/src/profile/cases.json). In a one-time comparison on 18,664 real postings with 5
profiles, they never differed.

## Run the demo yourself

It is also [online](https://rahulxdagar.github.io/coop-copilot/). To run it on your computer you need
[Node 24](https://nodejs.org) or later, but no account and no AWS.

```sh
cd web
npm ci
npm run demo
```

## Use it with real jobs

You also need [uv](https://docs.astral.sh/uv/), which installs the right Python version for you.

```sh
cd backend
uv run coop poll                                             # check every board
mkdir -p .local && cp profile.example.json .local/profile.json   # then edit it
uv run coop jobs                                             # best fit first, conflicts last
uv run coop jobs --all                                       # every student job
uv run coop digest                                           # write the email with new software jobs
uv run coop export                                           # one file with all jobs, for the web app
cd ../web && npm ci && npm run dev                           # the web app, now with the real jobs
```

Your profile and the jobs stay in `backend/.local`, which Git ignores. A build of the web app only ever contains the
made-up jobs.

## What it will do

| Phase | Feature | Status |
| --- | --- | --- |
| 1 | Collect postings hourly, pull out the requirements, email new matches | In progress |
| 2 | Web app: job feed, application tracker, login | Running, for one person |
| 3 | Match a resume to a posting, with evidence for every point | Planned |
| 4 | Answer newcomer questions from official pages only, with sources | Planned |

## Rules it follows

- **Unknown is an answer.** Every extracted requirement carries the exact words it came from. If those words are not
  in the posting, the app shows "unknown", not a guess.
- **Public addresses only.** Greenhouse, Lever, Ashby, Recruitee and Workable publish APIs for this. So does Freehire, which
  is free only for your own job search. Two more lists are files on GitHub. No scraping of LinkedIn or Indeed, and no
  pages behind a login.
- **Polite polling.** One request at a time per service, and unchanged boards are not downloaded again.
- **An outage is not a closed job.** A job counts as closed only after it is missing twice in a row.
- **No auto-apply.**

## How it runs

Every hour, a schedule starts a Lambda function that puts one message per company on an SQS queue. A second function
takes them, one at a time for each job service, asks the company's board, and saves what changed to S3. Twenty minutes
later a third function reads everything and emails the new jobs. DynamoDB makes sure that no job is sent twice.

The private web app comes from a bucket that only CloudFront can read. You log in with Cognito, and API Gateway checks
that login before a fourth function answers. Your profile and your tracker are in DynamoDB, where the emails use the same
profile.

It is written in AWS CDK, in one Canadian region, for [about $0.50 a month](docs/costs.md) (calculated, not measured yet).
The first check of all boards and lists on AWS took 81 seconds, and reading the 2,900 jobs takes the email function 18
seconds.

- [How to deploy it, and how to take it down again](docs/deploy.md)
- [The full design, data model and risks](docs/plan.md)

To try the private version without AWS, with an imitated login and storage that forgets everything:

```sh
(cd infra && npm ci && npm run synth)          # for the security headers
(cd web && npm ci && npm run build:private)
cd backend && uv run python scripts/local_site.py
```

## Run the checks

```sh
cd backend
uv run ruff format --check . && uv run ruff check .
uv run mypy
uv run pytest

cd ../web
npm run check
npm test

cd ../infra
npm run check
npm test
npm run synth
```
