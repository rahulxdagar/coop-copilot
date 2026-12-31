import { App } from "aws-cdk-lib";
import { Template } from "aws-cdk-lib/assertions";
import { describe, expect, it } from "vitest";
import { build } from "../src/app.ts";

const stacks = build(new App());
const alerts = Template.fromStack(stacks.alerts);
const site = Template.fromStack(stacks.site);
const all = [Template.fromStack(stacks.budget), alerts, site, Template.fromStack(stacks.github)];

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
      "AWS::ApiGatewayV2::Api",
      "AWS::ApiGatewayV2::Authorizer",
      "AWS::ApiGatewayV2::Integration",
      "AWS::ApiGatewayV2::Route",
      "AWS::ApiGatewayV2::Stage",
      "AWS::Budgets::Budget",
      "AWS::CloudFront::Distribution",
      "AWS::CloudFront::OriginAccessControl",
      "AWS::CloudFront::ResponseHeadersPolicy",
      "AWS::CloudWatch::Alarm",
      "AWS::Cognito::ManagedLoginBranding",
      "AWS::Cognito::UserPool",
      "AWS::Cognito::UserPoolClient",
      "AWS::Cognito::UserPoolDomain",
      "AWS::DynamoDB::Table",
      "AWS::IAM::OIDCProvider",
      "AWS::IAM::Policy",
      "AWS::IAM::Role",
      "AWS::Lambda::EventSourceMapping",
      "AWS::Lambda::Function",
      "AWS::Lambda::Permission",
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
    expect(logs.map((log) => log.RetentionInDays)).toEqual([7, 7, 7, 7]);
    for (const lambda of ofType("AWS::Lambda::Function")) {
      expect(lambda.LoggingConfig).toMatchObject({ LogGroup: { Ref: expect.any(String) } });
    }
  });

  it("uses the plan for logins that is free, and slows down anybody who asks too much", () => {
    site.hasResourceProperties("AWS::Cognito::UserPool", { UserPoolTier: "ESSENTIALS" });
    site.hasResourceProperties("AWS::ApiGatewayV2::Stage", {
      DefaultRouteSettings: { ThrottlingRateLimit: 10, ThrottlingBurstLimit: 20 },
    });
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
  it("has no bucket that anybody else can read", () => {
    const buckets = ofType("AWS::S3::Bucket");
    expect(buckets).toHaveLength(2);
    for (const bucket of buckets) {
      expect(bucket.PublicAccessBlockConfiguration).toEqual({
        BlockPublicAcls: true,
        BlockPublicPolicy: true,
        IgnorePublicAcls: true,
        RestrictPublicBuckets: true,
      });
    }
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
  });

  it("lets only two functions into the table, and neither can read or empty all of it at once", () => {
    const actions = (template: Template) =>
      Object.values(template.findResources("AWS::IAM::Policy")).flatMap(({ Properties }) =>
        Properties.PolicyDocument.Statement.flatMap(({ Action }: { Action: string | string[] }) =>
          [Action].flat().filter((action) => action.startsWith("dynamodb:")),
        ),
      );
    expect(actions(alerts).sort()).toEqual([
      "dynamodb:DeleteItem",
      "dynamodb:GetItem",
      "dynamodb:PutItem",
      "dynamodb:Query",
      "dynamodb:UpdateItem",
    ]);
    expect(actions(site).sort()).toEqual([
      "dynamodb:DeleteItem",
      "dynamodb:GetItem",
      "dynamodb:PutItem",
      "dynamodb:Query",
    ]);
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

describe("the private web app", () => {
  it("answers nobody without a login", () => {
    const routes = ofType("AWS::ApiGatewayV2::Route");
    expect(routes.map((route) => route.RouteKey).sort()).toEqual([
      "GET /api/jobs",
      "GET /api/mine",
      "POST /api/changes",
    ]);
    for (const route of routes) {
      expect(route).toMatchObject({
        AuthorizationType: "JWT",
        AuthorizerId: { Ref: expect.any(String) },
        AuthorizationScopes: ["openid"],
      });
    }
  });

  it("lets nobody make an account", () => {
    site.hasResourceProperties("AWS::Cognito::UserPool", {
      AdminCreateUserConfig: { AllowAdminCreateUserOnly: true },
    });
  });

  it("logs in with a code that is of no use to anybody else, and keeps no secret in the page", () => {
    site.hasResourceProperties("AWS::Cognito::UserPoolClient", {
      AllowedOAuthFlows: ["code"],
      GenerateSecret: false,
      PreventUserExistenceErrors: "ENABLED",
    });
  });

  it("runs only its own code, and nobody can put it into another page", () => {
    const [policy] = ofType("AWS::CloudFront::ResponseHeadersPolicy");
    const text = JSON.stringify(policy);
    expect(text).toContain("default-src 'none'; script-src 'self'; style-src 'self'");
    expect(text).toContain("frame-ancestors 'none'");
    expect(text).not.toContain("unsafe");
  });

  it("keeps no copy of personal answers in the network, and only talks over https", () => {
    const [{ DistributionConfig: config } = {}] = ofType("AWS::CloudFront::Distribution") as {
      DistributionConfig: Record<string, never>;
    }[];
    const disabled = "4135ea2d-6df8-44a3-9df3-4b5a84be39ad"; // The id of AWS's CachingDisabled.
    expect(config?.CacheBehaviors).toMatchObject([
      { PathPattern: "/api/*", CachePolicyId: disabled, ViewerProtocolPolicy: "redirect-to-https" },
    ]);
    expect(config?.DefaultCacheBehavior).toMatchObject({
      ViewerProtocolPolicy: "redirect-to-https",
    });
  });
});

describe("the queue", () => {
  it("tries a board three times and gives a crashed check time to end", () => {
    alerts.hasResourceProperties("AWS::SQS::Queue", {
      FifoQueue: true,
      ContentBasedDeduplication: true,
      VisibilityTimeout: 1080,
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
