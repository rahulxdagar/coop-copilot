# What it costs

**Expected: about $0.20 a month, paid from the Free plan's credits.** The budget warns at $1, $3 and $5. The app
runs since 2026-12-30, but there is no bill yet, so this is still a calculation.

Prices are for Canada (Central), from the [public AWS price files](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/using-the-aws-price-list-bulk-api.html),
read on 2026-12-29. A month here has 31 days: 744 checks of 40 boards are 29,760 board checks.

| What | How much we use in a month | Always free | Price after that | Cost |
| --- | --- | --- | --- | --- |
| S3, writing | up to 29,760, if every board changed every hour | | $0.0055 per 1,000 | up to $0.17 |
| S3, reading | 60,264 | | $0.0044 per 10,000 | $0.03 |
| S3, storage | under 0.1 GB | | $0.025 per GB | $0.00 |
| SES | about 100 emails | | $0.10 per 1,000 | $0.01 |
| SQS | about 740,000 requests, mostly Lambda asking for messages | 1,000,000 | $0.50 per million | $0 |
| Lambda, time | under 25,000 GB-seconds (the first check of all boards took 31, the email 2.5) | 400,000 | $0.0000133 each | $0 |
| Lambda, calls | about 31,000 | 1,000,000 | $0.20 per million | $0 |
| DynamoDB | 5 reads and 5 writes a second, under 1 GB | 25 and 25, 25 GB | | $0 |
| Scheduler | 1,488 | 14,000,000 | $1.10 per million | $0 |
| CloudWatch alarms | 5 metrics | 10 | $0.10 each | $0 |
| CloudWatch logs | under 0.1 GB, kept for 7 days | 5 GB | $0.55 per GB | $0 |
| SNS | an email when something breaks | 1,000 | $2.00 per 100,000 | $0 |
| Budgets, CloudFormation, IAM | | all | | $0 |

## What could make it expensive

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
