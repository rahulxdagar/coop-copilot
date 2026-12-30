import { App } from "aws-cdk-lib";
import { Match, Template } from "aws-cdk-lib/assertions";
import { describe, expect, it } from "vitest";
import { build } from "../src/app.ts";

const stacks = build(new App());
const alerts = Template.fromStack(stacks.alerts);
const all = [Template.fromStack(stacks.budget), alerts, Template.fromStack(stacks.github)];

type Resource = { Type: string; Properties?: Record<string, unknown> };
const resources = all.flatMap(
  (template) => Object.values(template.toJSON().Resources ?? {}) as Resource[],
);
const ofType = (type: string) =>
  resources.filter((one) => one.Type === type).map((one) => one.Properties ?? {});

describe("the $0 budget", () => {
  it("only uses kinds of resources whose price was looked up", () => {
    // A new kind has to be added here by hand, after a look at its price in docs/costs.md.
    const known = new Set([
      "AWS::Budgets::Budget",
      "AWS::CloudWatch::Alarm",
      "AWS::DynamoDB::Table",
      "AWS::IAM::OIDCProvider",
      "AWS::IAM::Policy",
      "AWS::IAM::Role",
      "AWS::Lambda::EventSourceMapping",
      "AWS::Lambda::Function",
      "AWS::Logs::LogGroup",
      "AWS::S3::Bucket",
      "AWS::S3::BucketPolicy",
      "AWS::SES::EmailIdentity",
      "AWS::SNS::Subscription",
      "AWS::SNS::Topic",
      "AWS::SNS::TopicPolicy",
      "AWS::SQS::Queue",
      "AWS::SQS::QueuePolicy",
      "AWS::Scheduler::Schedule",
    ]);
    expect(resources.map((one) => one.Type).filter((type) => !known.has(type))).toEqual([]);
  });

  it("stays inside what is always free", () => {
    const capacity = ofType("AWS::DynamoDB::Table").flatMap((table) => [
      table.ProvisionedThroughput as { ReadCapacityUnits: number; WriteCapacityUnits: number },
      ...((table.GlobalSecondaryIndexes ?? []) as { ProvisionedThroughput: never }[]).map(
        (index) => index.ProvisionedThroughput,
      ),
    ]);
    const sum = (unit: "ReadCapacityUnits" | "WriteCapacityUnits") =>
      capacity.reduce((total, one) => total + one[unit], 0);
    expect(sum("ReadCapacityUnits")).toBeLessThanOrEqual(25);
    expect(sum("WriteCapacityUnits")).toBeLessThanOrEqual(25);

    // Each queue that a function listens to costs about 650,000 of the 1,000,000 free requests.
    expect(ofType("AWS::Lambda::EventSourceMapping")).toHaveLength(1);

    const metrics = ofType("AWS::CloudWatch::Alarm").flatMap((alarm) =>
      ((alarm.Metrics ?? [{ MetricStat: {} }]) as { MetricStat?: object }[]).filter(
        (one) => one.MetricStat,
      ),
    );
    expect(metrics.length).toBeLessThanOrEqual(10);
  });

  it("keeps logs for a week, for every function", () => {
    const logs = ofType("AWS::Logs::LogGroup");
    expect(logs.map((log) => log.RetentionInDays)).toEqual([7, 7, 7]);
    for (const lambda of ofType("AWS::Lambda::Function")) {
      expect(lambda.LoggingConfig).toMatchObject({ LogGroup: { Ref: expect.any(String) } });
    }
  });

  it("warns about costs as if there were no credits", () => {
    all[0]?.hasResourceProperties("AWS::Budgets::Budget", {
      Budget: {
        BudgetLimit: { Amount: 5, Unit: "USD" },
        CostTypes: { IncludeCredit: false },
      },
    });
  });
});

describe("privacy", () => {
  it("has a bucket that nobody else can read", () => {
    alerts.hasResourceProperties("AWS::S3::Bucket", {
      PublicAccessBlockConfiguration: {
        BlockPublicAcls: true,
        BlockPublicPolicy: true,
        IgnorePublicAcls: true,
        RestrictPublicBuckets: true,
      },
    });
  });

  it("gives no function more than it needs", () => {
    const statements = ofType("AWS::IAM::Policy").flatMap(
      (policy) =>
        (policy.PolicyDocument as { Statement: { Action: string | string[]; Resource: unknown }[] })
          .Statement,
    );
    expect(statements.length).toBeGreaterThan(5);
    for (const { Action, Resource } of statements) {
      expect([Action].flat()).not.toContain("*");
      expect([Action].flat().filter((action) => /^\w+:\*$/.test(action))).toEqual([]);
      expect(Resource).not.toBe("*");
    }
    // Only the function that sends email can change the table, and not even that one can read it.
    alerts.resourcePropertiesCountIs(
      "AWS::IAM::Policy",
      {
        PolicyDocument: {
          Statement: Match.arrayWith([
            Match.objectLike({ Action: Match.arrayWith(["dynamodb:PutItem"]) }),
          ]),
        },
      },
      1,
    );
  });

  it("has no email address in the code", () => {
    expect(JSON.stringify(all.map((template) => template.toJSON()))).not.toMatch(
      /\w@\w+\.(com|ca)/,
    );
  });

  it("lets only this repository deploy, and only after an approval", () => {
    const [role] = ofType("AWS::IAM::Role").filter((one) =>
      JSON.stringify(one.AssumeRolePolicyDocument).includes("githubusercontent"),
    );
    expect(role?.AssumeRolePolicyDocument).toMatchObject({
      Statement: [
        {
          Condition: {
            StringEquals: {
              "token.actions.githubusercontent.com:sub":
                "repo:rahulxdagar@56422428/coop-copilot@1516956250:environment:aws",
            },
          },
        },
      ],
    });
  });
});

describe("the queue", () => {
  it("tries a board three times and gives a crashed check time to end", () => {
    alerts.hasResourceProperties("AWS::SQS::Queue", {
      FifoQueue: true,
      ContentBasedDeduplication: true,
      VisibilityTimeout: 540,
      RedrivePolicy: { maxReceiveCount: 3 },
    });
    alerts.hasResourceProperties("AWS::Lambda::EventSourceMapping", {
      BatchSize: 1,
      FunctionResponseTypes: ["ReportBatchItemFailures"],
    });
  });

  it("tells each run apart, so that a double start is dropped but the next hour is not", () => {
    alerts.hasResourceProperties("AWS::Scheduler::Schedule", {
      Target: { Input: '{"run":"<aws.scheduler.scheduled-time>"}' },
    });
  });
});
