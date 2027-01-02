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
import {
  Architecture,
  Code,
  type FunctionProps,
  Function as Lambda,
  Runtime,
} from "aws-cdk-lib/aws-lambda";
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

/** Every open job, for the web app. The name is in `backend/src/coop/aws.py` too. */
export const JOBS_FILE = "jobs.json.gz";

/** A small function with the code of the backend, whose log is gone after a week. */
export function pythonFunction(
  scope: Construct,
  name: string,
  props: Pick<FunctionProps, "description" | "handler" | "timeout" | "environment" | "memorySize">,
) {
  return new Lambda(scope, name, {
    memorySize: 512,
    ...props,
    code: Code.fromAsset(CODE, { exclude: ["**/__pycache__"] }),
    runtime: Runtime.PYTHON_3_14,
    architecture: Architecture.ARM_64,
    logGroup: new LogGroup(scope, `${name}Log`, {
      retention: RetentionDays.ONE_WEEK,
      removalPolicy: RemovalPolicy.DESTROY,
    }),
  });
}

/** Checks the job boards every hour and emails the new jobs. */
export class AlertsStack extends Stack {
  readonly bucket: Bucket;
  readonly table: Table;
  readonly problems: Topic;

  constructor(scope: Construct, id: string, props: StackProps) {
    super(scope, id, {
      ...props,
      description: "Co-op Copilot: checks job boards, emails new jobs",
    });
    const email = emailParameter(this);

    // What we know about each board, and all jobs in one file. The teardown script empties it, so that deleting the
    // stack by accident fails instead of losing the data.
    const bucket = new Bucket(this, "Bucket", {
      blockPublicAccess: BlockPublicAccess.BLOCK_ALL,
      encryption: BucketEncryption.S3_MANAGED,
      enforceSSL: true,
      removalPolicy: RemovalPolicy.DESTROY,
    });

    // Your profile, your tracker, and which jobs were emailed. 25 reads and 25 writes a second are free for the whole account.
    const table = new Table(this, "Users", {
      partitionKey: { name: "pk", type: AttributeType.STRING },
      sortKey: { name: "sk", type: AttributeType.STRING },
      billingMode: BillingMode.PROVISIONED,
      readCapacity: 15,
      writeCapacity: 10,
      removalPolicy: RemovalPolicy.DESTROY,
    });

    // Freehire takes the longest: about 26 pages in a minute.
    const checkTime = Duration.minutes(3);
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

    const lambda = (
      name: string,
      description: string,
      timeout: Duration,
      environment: Record<string, string>,
      memorySize = 512,
    ) =>
      pythonFunction(this, name, {
        description,
        handler: `coop.aws.${name.toLowerCase()}`,
        timeout,
        environment,
        memorySize,
      });

    const dispatch = lambda("Dispatch", "Puts every board on the queue", Duration.seconds(30), {
      QUEUE_URL: boards.queueUrl,
    });
    const work = lambda("Work", "Checks one board", checkTime, {
      BUCKET: bucket.bucketName,
      QUEUE_URL: boards.queueUrl,
    });
    // It reads about 5,000 postings. With more memory Lambda also gives more processor, so it takes less time.
    const digest = lambda(
      "Digest",
      "Emails the new jobs",
      Duration.minutes(5),
      { BUCKET: bucket.bucketName, TABLE: table.tableName, EMAIL: email, TIME_ZONE },
      1024,
    );

    // Each function may do only what it needs.
    boards.grantSendMessages(dispatch);
    work.addEventSource(
      new SqsEventSource(boards, { batchSize: 1, reportBatchItemFailures: true }),
    );
    bucket.grantRead(work, "boards/*");
    bucket.grantPut(work, "boards/*");
    bucket.grantRead(digest);
    bucket.grantPut(digest, JOBS_FILE);
    table.grant(
      digest,
      "dynamodb:GetItem",
      "dynamodb:Query",
      "dynamodb:PutItem",
      "dynamodb:UpdateItem",
      "dynamodb:DeleteItem",
    );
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

    this.bucket = bucket;
    this.table = table;
    this.problems = topic;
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
