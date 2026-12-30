import { CfnOutput, Duration, RemovalPolicy, Stack, type StackProps, TimeZone } from "aws-cdk-lib";
import {
  Alarm,
  ComparisonOperator,
  type IMetric,
  MathExpression,
  TreatMissingData,
} from "aws-cdk-lib/aws-cloudwatch";
import { SnsAction } from "aws-cdk-lib/aws-cloudwatch-actions";
import { AttributeType, BillingMode, Table } from "aws-cdk-lib/aws-dynamodb";
import { Architecture, Code, Function as Lambda, Runtime } from "aws-cdk-lib/aws-lambda";
import { SqsEventSource } from "aws-cdk-lib/aws-lambda-event-sources";
import { LogGroup, RetentionDays } from "aws-cdk-lib/aws-logs";
import { BlockPublicAccess, Bucket, BucketEncryption } from "aws-cdk-lib/aws-s3";
import {
  ContextAttribute,
  Schedule,
  ScheduleExpression,
  ScheduleTargetInput,
} from "aws-cdk-lib/aws-scheduler";
import { LambdaInvoke } from "aws-cdk-lib/aws-scheduler-targets";
import { EmailIdentity, Identity } from "aws-cdk-lib/aws-ses";
import { Topic } from "aws-cdk-lib/aws-sns";
import { EmailSubscription } from "aws-cdk-lib/aws-sns-subscriptions";
import { Queue } from "aws-cdk-lib/aws-sqs";
import type { Construct } from "constructs";
import { emailParameter } from "./budget.ts";

const TIME_ZONE = "America/Toronto";
const CODE = new URL("../../backend/src", import.meta.url).pathname;

/** Not on the hour, when everybody else's programs run. */
const CHECK_AT_MINUTE = "7";
const EMAIL_AT_MINUTE = "27";

/** Checks the job boards every hour and emails the new jobs. */
export class AlertsStack extends Stack {
  constructor(scope: Construct, id: string, props: StackProps) {
    super(scope, id, {
      ...props,
      description: "Co-op Copilot: checks job boards, emails new jobs",
    });
    const email = emailParameter(this);

    // What we know about each board, and your profile. The teardown script empties it, so that deleting the
    // stack by accident fails instead of losing the data.
    const bucket = new Bucket(this, "Bucket", {
      blockPublicAccess: BlockPublicAccess.BLOCK_ALL,
      encryption: BucketEncryption.S3_MANAGED,
      enforceSSL: true,
      removalPolicy: RemovalPolicy.DESTROY,
    });

    // Which jobs were emailed. 25 reads and 25 writes a second are free for the whole account.
    const table = new Table(this, "Users", {
      partitionKey: { name: "pk", type: AttributeType.STRING },
      sortKey: { name: "sk", type: AttributeType.STRING },
      billingMode: BillingMode.PROVISIONED,
      readCapacity: 5,
      writeCapacity: 5,
      removalPolicy: RemovalPolicy.DESTROY,
    });

    const checkTime = Duration.seconds(90);
    const failed = new Queue(this, "FailedBoards", {
      fifo: true,
      enforceSSL: true,
      retentionPeriod: Duration.days(3),
    });
    // First in, first out per job service: one request at a time to each of them.
    const boards = new Queue(this, "Boards", {
      fifo: true,
      contentBasedDeduplication: true,
      enforceSSL: true,
      // AWS advises six times the function's time limit.
      visibilityTimeout: Duration.seconds(6 * checkTime.toSeconds()),
      // An older check is pointless, because there is a newer one.
      retentionPeriod: Duration.hours(3),
      deadLetterQueue: { queue: failed, maxReceiveCount: 3 },
    });

    const code = Code.fromAsset(CODE, { exclude: ["**/__pycache__"] });
    const lambda = (
      name: string,
      about: string,
      timeout: Duration,
      environment: Record<string, string>,
    ) =>
      new Lambda(this, name, {
        description: about,
        code,
        handler: `coop.aws.${name.toLowerCase()}`,
        runtime: Runtime.PYTHON_3_14,
        architecture: Architecture.ARM_64,
        memorySize: 512,
        timeout,
        environment,
        logGroup: new LogGroup(this, `${name}Log`, {
          retention: RetentionDays.ONE_WEEK,
          removalPolicy: RemovalPolicy.DESTROY,
        }),
      });

    const dispatch = lambda("Dispatch", "Puts every board on the queue", Duration.seconds(30), {
      QUEUE_URL: boards.queueUrl,
    });
    const work = lambda("Work", "Checks one board", checkTime, {
      BUCKET: bucket.bucketName,
      QUEUE_URL: boards.queueUrl,
    });
    const digest = lambda("Digest", "Emails the new jobs", Duration.minutes(2), {
      BUCKET: bucket.bucketName,
      TABLE: table.tableName,
      EMAIL: email,
      TIME_ZONE,
    });

    // Each function may do only what it needs.
    boards.grantSendMessages(dispatch);
    work.addEventSource(
      new SqsEventSource(boards, { batchSize: 1, reportBatchItemFailures: true }),
    );
    bucket.grantRead(work, "boards/*");
    bucket.grantPut(work, "boards/*");
    bucket.grantRead(digest);
    table.grant(digest, "dynamodb:PutItem", "dynamodb:UpdateItem", "dynamodb:DeleteItem");
    new EmailIdentity(this, "Address", { identity: Identity.email(email) }).grantSendEmail(digest);

    this.every(CHECK_AT_MINUTE, "CheckBoards", dispatch, { run: ContextAttribute.scheduledTime });
    this.every(EMAIL_AT_MINUTE, "SendEmail", digest, {});

    const topic = new Topic(this, "Problems", {
      displayName: "Co-op Copilot problem",
      enforceSSL: true,
    });
    topic.addSubscription(new EmailSubscription(email));
    const alarm = (name: string, alarmDescription: string, metric: IMetric, silence = false) =>
      new Alarm(this, name, {
        alarmDescription,
        metric,
        threshold: 1,
        evaluationPeriods: silence ? 3 : 1,
        comparisonOperator: silence
          ? ComparisonOperator.LESS_THAN_THRESHOLD
          : ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
        treatMissingData: silence ? TreatMissingData.BREACHING : TreatMissingData.NOT_BREACHING,
      }).addAlarmAction(new SnsAction(topic));
    const hourly = { period: Duration.hours(1), statistic: "Sum" };
    alarm(
      "BoardFailed",
      "A board did not answer three times in a row. The log of the Work function says which one.",
      failed.metricApproximateNumberOfMessagesVisible({
        period: Duration.minutes(5),
        statistic: "Maximum",
      }),
    );
    alarm(
      "FunctionFailed",
      "A function crashed. Its log says why.",
      new MathExpression({
        expression: "dispatch + work + digest",
        usingMetrics: {
          dispatch: dispatch.metricErrors(hourly),
          work: work.metricErrors(hourly),
          digest: digest.metricErrors(hourly),
        },
        period: hourly.period,
      }),
    );
    alarm(
      "NothingRuns",
      "No board was checked for three hours.",
      work.metricInvocations(hourly),
      true,
    );

    new CfnOutput(this, "BucketName", { value: bucket.bucketName });
    new CfnOutput(this, "TableName", { value: table.tableName });
    new CfnOutput(this, "DispatchName", { value: dispatch.functionName });
    new CfnOutput(this, "DigestName", { value: digest.functionName });
  }

  private every(minute: string, name: string, target: Lambda, input: Record<string, string>) {
    new Schedule(this, name, {
      schedule: ScheduleExpression.cron({ minute, timeZone: TimeZone.of(TIME_ZONE) }),
      target: new LambdaInvoke(target, {
        input: ScheduleTargetInput.fromObject(input),
        // If this hour does not work, the next one comes soon.
        retryAttempts: 2,
        maxEventAge: Duration.minutes(15),
      }),
    });
  }
}
