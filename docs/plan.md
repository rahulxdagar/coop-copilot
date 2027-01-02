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

Phase 1, running since 2026-12-30:

```
EventBridge Scheduler (every hour at :07)
  -> Dispatch function -> SQS FIFO queue, one message per company, one group per job service
                            -> Work function
                                 1. read what we know about the company from S3
                                 2. ask its board, sending the last ETag (304 = nothing changed)
                                 3. compare, and write back only if something changed
                            -> after 3 failures: dead-letter queue -> alarm
EventBridge Scheduler (every hour at :27)
  -> Digest function -> reads all companies from S3, merges doubles, writes one file with all jobs for the web app
                     -> reads the profile from DynamoDB, applies the rules, puts the best fit first
                     -> claims each new job in DynamoDB -> SES email, and once a day one with all open jobs
CloudWatch alarms -> SNS email. The budget is a stack of its own, deployed first.
```

The private web app, running since 2026-12-31:

```
Browser -> CloudFront -> private S3 bucket (React app)
                      -> /api/* -> API Gateway HTTP API (checks the Cognito token, throttled)
                                     -> Answer function -> DynamoDB (profile, tracker), S3 (the file with all jobs)
        -> Cognito login page (authorization code with PKCE)
```

Phases 3 and 4: Titan embeddings -> S3 Vectors; Nova Lite writes answers from retrieved text only.

### Main decisions

- **Jobs live in S3, one small file per company, and not in DynamoDB.** The first plan had a `jobs` table. Then the first
  real run found 70 open jobs, which the email function reads in under a second. A table with an index would add cost and
  code and answer no question that the files cannot. With the lists there are about 2,900 open jobs, and reading them takes
  3 seconds on a laptop, so the files still do. A table comes back when there are many users.
- **One queue message per company, one group per job service.** The queue gives out one message per group at a time, so
  each service gets one request at a time, as promised. The price: a board that fails holds up the others of its service
  for up to three tries.
- **A job is closed only after it is missing from two successful fetches.** An outage must not look like closures.
- **Every extracted fact carries `value`, `status`, `quote` and `method`.** The quote must appear word for word in
  the posting, otherwise the fact is shown as "unknown". This also blocks most invented AI answers.
- **Postings are data, not instructions.** Nova gets no tools, and its output must match a fixed schema.
- **Claim, then send.** A conditional write records the job as claimed before the email goes out. If a crash
  happens in between, an email may be missed and logged, but never sent twice.

### The private web app

- **Two versions of one app.** The public demo keeps everything in the browser. The private one has the same pages, but
  keeps your data in your account. The demo's build has none of the login code, and CI checks that.
- **One login, and nobody can sign up.** `cloud.py login` makes the user `owner`. The profile and the tracker of `owner`
  are the ones that the emails use. A second person would get an empty partition of their own.
- **The app never sees the password.** You type it on Cognito's page. The app keeps a token for 30 days in the browser's
  storage, and gets hourly tokens with it, which stay in memory. Code in the page could read that storage, so the page may
  only run its own code: the Content-Security-Policy allows no inline scripts and no other addresses.
- **A change goes to an outbox in the browser, then to the server**, one entry per job, 0.8 seconds after the last key.
  Without a connection it waits there, and the page says so. Every change can be sent twice without harm. If two devices
  change the same job, the last one wins.
- **Everything has one address**, so there are no rules about other origins, and the API's answers are never cached.
- **Still to do when there is a second person:** a button that deletes the account and all its data. For now
  `cloud.py remove` does that for everything.

## Data model

| Where | Key | Holds |
| --- | --- | --- |
| S3 | `boards/<service>-<company>.json` | ETag, and each open job with its text, first day seen, and how often it was missing |
| S3 | `jobs.json.gz` | Every open job with what it asks, written every hour for the web app |
| DynamoDB `Users` | `USER#name` + `SENT#job` | Which jobs were emailed |
| DynamoDB `Users` | `USER#name` + `PROFILE` | Your answers |
| DynamoDB `Users` | `USER#name` + `APP#job` | One job you follow, with your notes and a copy of the posting, compressed |

- Later also `RESUME#..` and `MATCH#..`. One person's data is one partition. Capacity is 15 reads and 10 writes a second,
  of the 25 and 25 that are always free.
- The user id always comes from the verified login token, never from the request. Deleting an account removes one
  partition, one S3 prefix and the Cognito user.

## Estimated monthly cost: about $0.50 of credits

The calculation is in [costs.md](costs.md). It was about $1 in the first plan, most of it for Nova, which is on hold. The
later phases add about $0.25: embeddings and S3 Vectors $0.15, resume matching and answers with Nova Lite $0.10.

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
- Never run `aws signup`, which came with CLI 2.41. It
  [makes the "new" kind of account](https://docs.aws.amazon.com/accounts/latest/reference/getting-started.html).
- Budgets update up to three times a day and warn only. They must be set to exclude credits, or they will read $0.

## Risks

| Risk | Plan |
| --- | --- |
| New accounts are sometimes refused Bedrock access (forum reports, not AWS docs) | Rules work without AI. Test Nova on day one, then open a free account support case |
| Few Canadian internships on these boards. A 5-board probe found 2,119 postings, 60 intern/co-op by title, 4 in Canada | Choose the boards by measured Canadian intern postings, 97 so far, and add three lists that also know the large employers, see [boards.md](boards.md). It still adds to other searches and does not replace them |
| Freehire has more than half of the jobs, and is free for one's own search only | The company boards work without it. Take it out, or pay for a plan, before a second person gets a login |
| Free plan service list: AWS publishes one for the "new" sign-up only. It does not name S3 Vectors separately | Confirm each service on the first small deployment |
| Account closes after six months | Local demo mode, data export and teardown are built in Phase 1 |
| SES sandbox: verified addresses only, 200 emails a day. Mail may land in spam | At most one email per run, and a mail filter. The first six really landed in spam |
| Tested only against imitated AWS services, which are more forgiving than the real ones | Deploy the budget first, then watch the first two hourly runs |
| Nova Lite is an older model (December 2024), currently Active | Model id is a config value. AWS gives at least 6 months of legacy notice |

## Phase 1 order of work

1. ~~Repo setup, tests, lint, secret scanning~~ Done
2. ~~Find and verify about 40 boards by calling them, save trimmed sample responses~~ Done, and 50 more on 31 December, see
   [boards.md](boards.md)
3. ~~Three fetchers, normalizing, new/changed/closed detection~~ Done
4. ~~Rule-based extraction with quotes and conflict flags~~ Done, see [reading-postings.md](reading-postings.md)
5. Nova step: **on hold since 2026-12-29.** In the 44 open software jobs the rules left only 10 facts unclear, and only
   1 of those could be answered from its text. A model would add cost and risk for almost no gain. To be checked again
   when there are more jobs
6. ~~Email digest (one entry when a job is posted twice)~~ Done. ~~Local demo mode~~ Done, it is the web app with
   made-up jobs. ~~Export~~ Done, AWS writes the same file every hour
7. ~~CDK stacks and tests, CI, copy and teardown command~~ Done, see [deploy.md](deploy.md)
8. ~~Account setup, budget alerts, then the first deployment after approval~~ Done on 2026-12-30

On 2026-12-31 the app got three more lists of jobs and an order by skills, see [fit.md](fit.md). It is the simple start of
Phase 3: names of skills, no resume text and no model.

The job feed and the application tracker of Phase 2 were built early, on 2026-12-29. They double as the demo mode.

## Application tracker

- **Stored in the browser in the demo, and in DynamoDB in the private version**, one item per person and job. The
  downloaded copy has the same shape in both, so it is the way to move over.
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
- **One job is one square tile**, on the wall and in the list. The wall has the best 60, and a phone shows 35 of them.
- **The list starts with 20 jobs in each group.** All of them at once made every change of an answer slow.
- **Motion shows what changed**: a tile flips when its verdict changes, and a job slides to its new group. People who ask
  their device for less motion get none.
- **Checked on 2026-12-29** with axe-core 4: no violations on the feed, an open posting, a filtered feed, the keyboard
  list, the tracker, an open application, an empty tracker, and the phone views. An automatic check finds only part of the problems, so a test with a screen reader is still
  to do.
