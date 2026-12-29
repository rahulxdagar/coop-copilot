# Co-op Copilot: plan

Status: **approved on 2026-12-29, Phase 1 in progress**. Facts checked against AWS docs and public price files on 2026-12-29.

## Region: ca-central-1 (Canada Central)

| Need | In ca-central-1? |
| --- | --- |
| S3 Vectors | Yes ([regions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-vectors-regions-quotas.html)) |
| Nova Lite | Yes, with the `ca.amazon.nova-lite-v1:0` profile. It only routes between Canada Central and Calgary ([card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-lite.html)) |
| Titan Text Embeddings V2 | Yes, in-Region ([card](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-titan-text-embeddings-v2.html)) |
| Lambda, API Gateway, SQS, Scheduler, DynamoDB, Cognito, SES | Yes, each has a ca-central-1 price list |

Not chosen: Nova Micro (not offered here) and Nova 2 Lite (routes through the US, and costs about 5 times more
for input and 12 times more for output than Nova Lite).

## Architecture

```
EventBridge Scheduler (hourly)
  -> Dispatcher Lambda -> SQS, one message per company board -> (3 failures) dead-letter queue
                           -> Worker Lambda
                                1. fetch the board, sending the last ETag (304 = nothing to do)
                                2. normalize, compare with the last snapshot in S3
                                3. extract facts with rules
                                4. ask Nova Lite only about unclear facts (cached, daily cap)
                                5. write only new, changed and closed Canadian intern/co-op jobs
EventBridge Scheduler (hourly, 20 minutes later) -> Digest Lambda -> SES email

Browser -> CloudFront -> private S3 (React app)
        -> API Gateway HTTP API (Cognito token check, throttled) -> API Lambda -> DynamoDB / S3
Phases 3 and 4: Titan embeddings -> S3 Vectors; Nova Lite writes answers from retrieved text only
```

### Main decisions

- **Compare snapshots in S3, write only differences to DynamoDB.** One board can hold 800+ postings and 14 MB of
  JSON. Rewriting everything hourly would exceed the free 25 write units.
- **One queue message per company.** One broken board retries alone and never blocks the others.
- **A job is closed only after it is missing from two successful fetches.** An outage must not look like closures.
- **Every extracted fact carries `value`, `status`, `quote` and `method`.** The quote must appear word for word in
  the posting, otherwise the fact is shown as "unknown". This also blocks most invented AI answers.
- **Postings are data, not instructions.** Nova gets no tools, and its output must match a fixed schema.
- **Claim, then send.** A conditional write records the job as claimed before the email goes out. If a crash
  happens in between, an email may be missed and logged, but never sent twice.

## Data model (DynamoDB, provisioned)

| Table | Key | Holds |
| --- | --- | --- |
| `jobs` | `JOB#source#board#id` | Posting, content hash, first seen, closed date, extracted facts |
| `jobs` | `BOARD#source#board` | ETag, last success, error count |
| `jobs` | `AI#contentHash` | Cached Nova result |
| `jobs` | `CAP#date` | Counter that enforces the daily Nova limit |
| `users` | `USER#id` + `PROFILE` / `JOB#..` / `SENT#..` / `RESUME#..` / `MATCH#..` | One person's data, in one partition |

- `jobs` has one index: open jobs by first-seen date.
- Capacity: `jobs` 5/5, its index 5/5, `users` 5/5. Total **15 read / 15 write** of the free 25/25.
- The user id always comes from the verified login token, never from the request. Deleting an account removes one
  partition, one S3 prefix and the Cognito user.

## Estimated monthly cost: about $1 of credits

Assumes 40 boards polled hourly (29,200 worker runs), 50 Nova calls a day and one user.

| Item | Working | Cost |
| --- | --- | --- |
| Nova Lite | 1,500 calls x (2,500 in + 300 out) at $0.064 / $0.256 per million | $0.36 |
| S3 | up to 29,200 snapshot writes at $0.0055 per 1,000, plus reads and under 1 GB | up to $0.20 |
| Embeddings and S3 Vectors (phases 3 and 4) | about 1M tokens at $0.10 per million, tiny index | $0.15 |
| Resume matching and Q&A with Nova Lite | light personal use | $0.10 |
| API Gateway and SES | 20,000 requests, 100 emails | $0.04 |
| Lambda | about 146,000 GB-s of 400,000 always free | $0 |
| SQS | about 660,000 idle polls of 1M always free. A second polled queue would go over | $0 |
| DynamoDB, Cognito, CloudFront, Scheduler, CloudWatch | inside always-free limits | $0 |

CloudFront must use pay-as-you-go. Its flat-rate plans are
[not open to Free Tier accounts](https://docs.aws.amazon.com/PricingPlanManager/latest/UserGuide/plans.html).

## AWS account facts

- Use **Sign up for AWS (advanced)**. The "new" sign-up
  [automatically creates an AWS Organization and IAM Identity Center](https://docs.aws.amazon.com/accounts/latest/reference/sign-up-for-aws.html),
  and it puts Canadian users in
  [us-east-2 with no choice of Region](https://docs.aws.amazon.com/accounts/latest/reference/project-regions.html).
  Leaving it later [requires the Paid plan](https://docs.aws.amazon.com/accounts/latest/reference/activate-advanced-features.html).
- The advanced sign-up [asks for a payment method](https://docs.aws.amazon.com/accounts/latest/reference/getting-started.html).
  The [Free plan does not charge it](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html).
- The Free plan lasts six months from sign-up, cannot be extended, and is only for people who have
  [never had an AWS account](https://aws.amazon.com/free/free-tier-faqs/).
- CLI sign-in: [`aws login`](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sign-in.html) (CLI 2.32 or
  later). It gives temporary credentials for up to 12 hours.
- Budgets update up to three times a day and warn only. They must be set to exclude credits, or they will read $0.

## Risks

| Risk | Plan |
| --- | --- |
| New accounts are sometimes refused Bedrock access (forum reports, not AWS docs) | Rules work without AI. Test Nova on day one, then open a free account support case |
| Few Canadian internships on these boards. A 5-board probe found 2,119 postings, 60 intern/co-op by title, 4 in Canada | Choose the 40 boards by measured Canadian intern postings. Many large employers use other systems, so this adds to other searches and does not replace them |
| Free plan service list: AWS publishes one for the "new" sign-up only. It does not name S3 Vectors separately | Confirm each service on the first small deployment |
| Account closes after six months | Local demo mode, data export and teardown are built in Phase 1 |
| SES sandbox: verified addresses only, 200 emails a day. Mail may land in spam | One digest per run, and a mail filter |
| Nova Lite is an older model (December 2024), currently Active | Model id is a config value. AWS gives at least 6 months of legacy notice |

## Phase 1 order of work

1. ~~Repo setup, tests, lint, secret scanning~~ Done
2. ~~Find and verify about 40 boards by calling them, save trimmed sample responses~~ Done, see [boards.md](boards.md)
3. ~~Three fetchers, normalizing, new/changed/closed detection~~ Done
4. ~~Rule-based extraction with quotes and conflict flags~~ Done, see [reading-postings.md](reading-postings.md)
5. Nova step: **on hold since 2026-12-29.** In the 44 open software jobs the rules left only 10 facts unclear, and only
   1 of those could be answered from its text. A model would add cost and risk for almost no gain. To be checked again
   when there are more jobs
6. ~~Email digest (one entry when a job is posted twice)~~ Done. ~~Local demo mode~~ Done, it is the web app with
   made-up jobs. ~~Export~~ Done for local data. The same file will be filled from AWS once that exists
7. CDK stacks and tests, CI, teardown command
8. Account setup, budget alerts, then the first deployment after approval

The job feed and the application tracker of Phase 2 were built early, on 2026-12-29. They double as the demo mode, and
they need no AWS account, so the six months of the Free plan have not started yet.

## Application tracker

- **Stored in the browser for now**, one list of applications. With the login it moves to DynamoDB, one item per user and
  job. The downloaded copy has the same shape, so it can be the way to move over.
- **Each application holds a copy of its posting.** Companies take postings down, often before the interview.
- **One date per job, and its meaning follows the stage**: apply by, follow up on, interview on, answer by. Moving to
  "applied" plans a follow-up in a week. A new stage starts with a new date.
- **Nothing asks "are you sure?"** Every change can be undone for six seconds. The star never removes a job that has
  notes. A stored list that cannot be read is put aside, not overwritten.
- **Everything works without dragging**, because a phone and a keyboard cannot drag: each card has a button for its next
  step, and an open job has all stages and dates.

## Web app: how it looks and why

Bold poster headlines, flat colour bands, square corners and thick lines, inspired by
[Canadian WP Site](https://www.canadianwpsite.ca/free-sample/), with its own colours, type, words and logo.

- **Three colours carry meaning.** Blue: nothing speaks against you. Yellow: look here, the words of the posting or a
  date that is close. Red: the words
  rule you out. Red also always comes with a strike, a sign or a sentence, for people who cannot tell the colours apart.
- **One job is one square tile**, on the wall and in the list.
- **Motion shows what changed**: a tile flips when its verdict changes, and a job slides to its new group. People who ask
  their device for less motion get none.
- **Checked on 2026-12-29** with axe-core 4: no violations on the feed, an open posting, a filtered feed, the keyboard
  list, the tracker, an open application, an empty tracker, and the phone views. An automatic check finds only part of the problems, so a test with a screen reader is still
  to do.
