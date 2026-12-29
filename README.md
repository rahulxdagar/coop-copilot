# Co-op Copilot

Finding a co-op in Canada as an international student means checking dozens of career pages, then reading each
posting for the one line that rules you out: a graduation date, a work authorization rule, "maximum 3 years of
experience". Co-op Copilot checks the pages every hour and points at that line.

> **Status: early.** The collector works on a laptop. It does not read the requirements or send email yet, and nothing
> is deployed.

## What works today

On 29 December 2026 it checked [40 company boards](docs/boards.md) in 39 seconds, read about 3,000 postings, and found
**70 open student jobs in Canada**. When it ran again, all 40 boards answered "nothing changed", so nothing was
downloaded or reported twice.

Try it. You only need [uv](https://docs.astral.sh/uv/), which installs the right Python version for you:

```sh
cd backend
uv run coop poll   # check every board, and show new, changed and closed jobs
uv run coop jobs   # list the open jobs
```

## What it will do

| Phase | Feature | Status |
| --- | --- | --- |
| 1 | Collect postings hourly, pull out the requirements, email new matches | In progress |
| 2 | Web app: job feed, saved jobs, application tracker | Planned |
| 3 | Match a resume to a posting, with evidence for every point | Planned |
| 4 | Answer newcomer questions from official pages only, with sources | Planned |

## Rules it follows

- **Unknown is an answer.** Every extracted requirement carries the exact words it came from. If those words are not
  in the posting, the app shows "unknown", not a guess.
- **Public job board APIs only.** Greenhouse, Lever and Ashby publish APIs for this. No scraping of LinkedIn or
  Indeed, and no pages behind a login.
- **Polite polling.** One request at a time per service, and unchanged boards are not downloaded again.
- **An outage is not a closed job.** A job counts as closed only after it is missing twice in a row.
- **No auto-apply.**

## How it will run

EventBridge Scheduler starts a Lambda function every hour. It puts one message per company on an SQS queue, and a
second function fetches each board, compares it with the last copy in S3, and saves only what changed to DynamoDB.
The infrastructure is written in AWS CDK, in one Canadian region, for about $1 a month (estimated, not measured yet).

The full design, data model, costs and risks are in [docs/plan.md](docs/plan.md).

## Run the checks

```sh
cd backend
uv run ruff format --check . && uv run ruff check .
uv run mypy
uv run pytest
```
