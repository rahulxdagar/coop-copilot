# What it costs

**Expected: about $0.50 a month, paid from the Free plan's credits.** The budget warns at $1, $3 and $5. The email
part runs since 2026-12-30 and the web app since 2026-12-31, but there is no bill yet, so this is still a calculation.

Prices are for Canada (Central), from the [public AWS price files](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/using-the-aws-price-list-bulk-api.html),
read on 2026-12-29 and 2026-12-30. A month here has 31 days: 744 checks of 97 boards and two lists on GitHub, and 248
checks of the four searches on Freehire, are 74,648 checks. For the web app it assumes one person who opens it 20 times a
day and saves 100 changes a day.

| What | How much we use in a month | Always free | Price after that | Cost |
| --- | --- | --- | --- | --- |
| S3, writing | up to 75,392, if every board changed every hour | | $0.0055 per 1,000 | up to $0.41 |
| S3, reading | about 151,000 | | $0.0044 per 10,000 | $0.07 |
| S3, storage | under 0.1 GB | | $0.025 per GB | $0.00 |
| SES | up to 200 emails: one every morning, and one when something changed | | $0.10 per 1,000 | $0.02 |
| SQS | about 875,000 requests, mostly Lambda asking for messages | 1,000,000 | $0.50 per million | $0 |
| Lambda, time | under 100,000 GB-seconds | 400,000 | $0.0000133 each | $0 |
| Lambda, calls | about 82,000 | 1,000,000 | $0.20 per million | $0 |
| DynamoDB | 15 reads and 10 writes a second, under 1 GB | 25 and 25, 25 GB | | $0 |
| Scheduler | 1,488 | 14,000,000 | $1.10 per million | $0 |
| CloudWatch alarms | 6 metrics | 10 | $0.10 each | $0 |
| CloudWatch logs | under 0.1 GB, kept for 7 days | 5 GB | $0.55 per GB | $0 |
| CloudFront | under 1 GB and 20,000 requests | 1 TB and 10,000,000 | $0.085 per GB | $0 |
| API Gateway, HTTP API | about 5,000 requests | | $1.11 per million | $0.01 |
| Cognito, Essentials | 1 person, and an email when you forget your password | 10,000 people | $0.015 each | $0 |
| SNS | an email when something breaks | 1,000 | $2.00 per 100,000 | $0 |
| Budgets, CloudFormation, IAM | | all | | $0 |

The time for Lambda is a calculation too. On 31 December 2026, with 90 boards and two searches on Freehire, a check of
everything took 33 GB-seconds (68 if nothing was known yet), Freehire 39 and the email 18. Since January 2027 there are
seven more boards, two more searches and about 60% more jobs to read. Freehire is free for one
person's own job search, see [boards.md](boards.md).

## What could make it expensive

- **A paid plan for Freehire**, if the app gets more users than one.
- **Many more boards.** Each one adds about 2,200 queue requests a month, so the free million is full at about 155.
- **A second queue that a function listens to.** Lambda asks a queue for messages all day, about 650,000 times a month,
  even when it is empty. Two of them are over the free million. A test allows only one.
- **More than 25 reads or writes a second in all tables together.** A test adds them up.
- **A key of our own for encryption** costs $1 a month. Everything uses the keys that AWS manages for free.
- **A kind of resource that nobody looked up.** A test has the list of the kinds above, and fails when there is a new
  one.

## Cost log

What AWS really charged, before credits. Filled in after each month.

| Month | Expected | Real | Notes |
| --- | --- | --- | --- |
| December 2026 | $0.00 | | Deployed on the evening of the 30th |
