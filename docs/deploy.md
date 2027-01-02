# Putting it on AWS

> Followed with a new account on 2026-12-30, up to and including step 6. Step 7 and the removal are tested only against
> imitated services so far.

You need [Node 24](https://nodejs.org) and [uv](https://docs.astral.sh/uv/). The Free plan lasts six months from the day
you sign up and cannot be extended, so sign up when you want to start. What it costs: [costs.md](costs.md).

## 1. Make the account

In the browser. AWS asks for an email address, a phone number, an address and a payment card. The Free plan
[does not charge the card](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html).

AWS checks the card with a hold of $1, which disappears after 3 to 5 days.

1. Open [the sign-up page](https://signin.aws.amazon.com/signup?request_type=register). Its heading must be **Sign up for
   AWS (advanced)**. Ignore its link to "Sign up for AWS (new)", and never run `aws signup`. Both put the account in an
   organization, and in the United States.
2. Choose the **Free** plan. If it is not offered, stop there and do not finish.
3. If it asks for a support plan, choose Basic, which is free.
4. Wait for the email that says the account is active. It can take minutes or a day.

Never join an AWS organization or turn on Control Tower. Both
[end the Free plan](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html) without asking.

## 2. Protect it

The email address you signed up with is the root user, which can do everything. Use it for these steps and then not again.

1. Top right, **Security credentials**, **Assign MFA device**: add a passkey or an authenticator app. Make no access keys.
2. Top right, **Account**, **IAM user and role access to Billing information**, **Edit**: activate it. Only the root user
   can do this, and without it the new user cannot see the bill.
3. Open **IAM**, **Users**, **Create user**. Give it access to the console, and attach the policies
   `AdministratorAccess` and `SignInLocalDevelopmentAccess`. Save the sign-in address that the last page shows.
4. Sign out, sign in as the new user, and add a passkey or an authenticator app to it as well.

## 3. Sign in on your computer

```sh
brew install awscli
aws login                      # opens the browser. Region: ca-central-1
aws sts get-caller-identity    # should show the new user, not "root"
aws freetier get-account-plan-state --region us-east-1    # should say FREE, with the credits and the last day
```

There are no keys to store. The sign-in ends after at most 12 hours, or with `aws logout`.

## 4. Budget first

```sh
cd infra
npm ci
npx cdk bootstrap              # what CDK needs: a bucket, five roles, an empty image store
npx cdk deploy CoopBudget --parameters Email=you@example.com
```

The budget emails you at $1, $3 and $5 in a month, counted as if there were no credits. It only warns and stops nothing,
and AWS adds up the costs just a few times a day.

## 5. The app

```sh
npx cdk diff CoopAlerts        # everything it would make
npx cdk deploy CoopAlerts --parameters Email=you@example.com
```

Two emails arrive, and **both need a click**: one lets the app send from your address, the other lets it tell you about
problems. Then send your profile and start the first check:

```sh
cd ../backend
uv run python scripts/cloud.py profile
uv run python scripts/cloud.py start
```

At 27 minutes past the hour, the first email should arrive. There are two kinds:

- **Every morning at 8:27, one with every open job** that does not rule you out, even if nothing is new. New ones come first,
  then those that close within a week, then those in Ottawa and at energy companies, then the rest by fit. Jobs that you
  applied to are left out. If it does not work, the next hour tries again. On the first day it comes at the first :27 after
  8 in the morning, also in the evening.
- **In any other hour, one only if something changed**: new jobs (the 40 that fit best, and the number of the others), a job
  in your tracker that is no longer listed, or a new last day to apply for one that you saved.

The hour is `MORNING` in `backend/src/coop/aws.py`. The city and the energy companies are in `backend/src/coop/interests.py`.

**Look in the spam folder.** The email says it is from you, but Amazon sent it, and mail services distrust that. In Gmail,
make a filter for the subject `co-op` from your own address, with "Never send it to Spam".

## 6. The private web app (optional)

The same pages as the demo, with the real jobs, behind a login that only you have.

```sh
cd infra
npx cdk deploy CoopAlerts CoopSite    # CloudFront takes some minutes
cd ../backend
uv run python scripts/cloud.py profile
uv run python scripts/cloud.py site                       # builds the web app and puts it online
uv run python scripts/cloud.py login you@example.com      # emails you a first password
```

`site` prints the address. The email comes from `no-reply@verificationemail.com`, so look in the spam folder too. Log in
with the user name `owner` or your email address, and choose your own password. The jobs are there after the next email
run, at 27 minutes past the hour.

If it says that your account must be verified before you can use CloudFront, open a support case under **Account and
billing**, which is free, and try again after the answer.

After a change to the web app, only `cloud.py site` is needed. To bring a tracker from another browser, use **Download a
copy** there and **Load a copy** here.

## 7. Deploy from GitHub (optional)

GitHub gets no key. It proves which repository is asking, and AWS gives it access for an hour.

1. `npx cdk deploy CoopGitHub` prints a `RoleArn`.
2. On GitHub, **Settings**, **Environments**, make one named `aws`. Add yourself as a required reviewer, allow only the
   branch `main`, and save the `RoleArn` as a secret named `AWS_ROLE`.
3. **Actions**, **Deploy**, **Run workflow**, then approve it.

In a fork, first change `REPOSITORY` in [github.ts](../infra/src/github.ts).

## When something breaks

An email says which of these it was:

| Alarm | Meaning | What to do |
| --- | --- | --- |
| BoardFailed | One board did not answer three times | Usually nothing. If it comes back every hour, the company moved: see the log of the Work function |
| FunctionFailed | A function crashed | Its log has the error |
| WebAppFailed | The function behind the web app crashed | The log of the Answer function has the error |
| NothingRuns | No check for three hours | Look at the schedules and the Dispatch function |

Logs: CloudWatch, Log groups. They are kept for 7 days and never hold your profile or email address.

## Take it all down

```sh
cd backend
uv run python scripts/cloud.py copy      # only saves a copy
uv run python scripts/cloud.py remove    # saves a copy, asks, and removes everything
```

The copy goes to `backend/.local/aws-<date>`, and `uv run coop --data <that folder> jobs` can read it. The web app can
load `tracker.json` from it. `remove` also deletes your login, and leaves other apps in the account alone.

Do this before the six months end. The account then closes, and
[AWS deletes everything 90 days later](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html).
