import { CfnOutput, Duration, Fn, RemovalPolicy, Stack, type StackProps } from "aws-cdk-lib";
import { HttpApi, HttpMethod, HttpStage } from "aws-cdk-lib/aws-apigatewayv2";
import { HttpJwtAuthorizer } from "aws-cdk-lib/aws-apigatewayv2-authorizers";
import { HttpLambdaIntegration } from "aws-cdk-lib/aws-apigatewayv2-integrations";
import {
  AllowedMethods,
  CachePolicy,
  Distribution,
  HeadersFrameOption,
  HeadersReferrerPolicy,
  OriginRequestPolicy,
  PriceClass,
  ResponseHeadersPolicy,
  ViewerProtocolPolicy,
} from "aws-cdk-lib/aws-cloudfront";
import { HttpOrigin, S3BucketOrigin } from "aws-cdk-lib/aws-cloudfront-origins";
import { Alarm, TreatMissingData } from "aws-cdk-lib/aws-cloudwatch";
import { SnsAction } from "aws-cdk-lib/aws-cloudwatch-actions";
import {
  AccountRecovery,
  CfnManagedLoginBranding,
  FeaturePlan,
  ManagedLoginVersion,
  OAuthScope,
  UserPool,
} from "aws-cdk-lib/aws-cognito";
import type { Table } from "aws-cdk-lib/aws-dynamodb";
import { BlockPublicAccess, Bucket, BucketEncryption } from "aws-cdk-lib/aws-s3";
import type { Topic } from "aws-cdk-lib/aws-sns";
import type { Construct } from "constructs";
import { JOBS_FILE, pythonFunction } from "./alerts.ts";

interface Props extends StackProps {
  /** Where the hourly run leaves the jobs. */
  bucket: Bucket;
  table: Table;
  /** Who hears about problems. */
  problems: Topic;
}

/** The private web app: the same pages as the public demo, with real jobs, behind a login for one person. */
export class SiteStack extends Stack {
  constructor(scope: Construct, id: string, { bucket, table, problems, ...props }: Props) {
    super(scope, id, { ...props, description: "Co-op Copilot: the private web app" });

    // Only the built web app, which is public code. Nothing personal is ever in here.
    const files = new Bucket(this, "Files", {
      blockPublicAccess: BlockPublicAccess.BLOCK_ALL,
      encryption: BucketEncryption.S3_MANAGED,
      enforceSSL: true,
      removalPolicy: RemovalPolicy.DESTROY,
    });

    const people = new UserPool(this, "People", {
      // Nobody can make an account. `cloud.py login` makes the only one.
      selfSignUpEnabled: false,
      signInAliases: { username: true, email: true },
      standardAttributes: { email: { required: true, mutable: true } },
      passwordPolicy: {
        minLength: 12,
        requireLowercase: false,
        requireUppercase: false,
        requireDigits: false,
        requireSymbols: false,
        tempPasswordValidity: Duration.days(3),
      },
      accountRecovery: AccountRecovery.EMAIL_ONLY,
      // The plan is free for the first 10,000 people.
      featurePlan: FeaturePlan.ESSENTIALS,
      userInvitation: {
        emailSubject: "Your login for Co-op Copilot",
        emailBody:
          "Your user name is {username} and your first password is {####}<br><br>It works for 3 days. When you log in, you choose your own.",
      },
      removalPolicy: RemovalPolicy.DESTROY,
    });
    // The address has to be unique in the region. This part of the stack's id is random, and says nothing
    // about the account.
    const random = Fn.select(0, Fn.split("-", Fn.select(2, Fn.split("/", this.stackId))));
    const login = people.addDomain("Login", {
      cognitoDomain: { domainPrefix: `coop-copilot-${random}` },
      managedLoginVersion: ManagedLoginVersion.NEWER_MANAGED_LOGIN,
    });

    const api = new HttpApi(this, "Api", {
      description: "Jobs, profile and tracker",
      createDefaultStage: false,
    });
    new HttpStage(this, "Stage", {
      httpApi: api,
      stageName: "$default",
      autoDeploy: true,
      // Far more than one person needs, and far less than what costs money.
      throttle: { rateLimit: 10, burstLimit: 20 },
    });

    const headers = new ResponseHeadersPolicy(this, "Headers", {
      securityHeadersBehavior: {
        contentSecurityPolicy: {
          // Job postings are untrusted. If one ever got past React, the browser would still not run it.
          contentSecurityPolicy: [
            "default-src 'none'",
            "script-src 'self'",
            "style-src 'self'",
            "font-src 'self'",
            "img-src 'self'",
            `connect-src 'self' ${login.baseUrl()}`,
            "base-uri 'none'",
            "form-action 'none'",
            "frame-ancestors 'none'",
          ].join("; "),
          override: true,
        },
        contentTypeOptions: { override: true },
        frameOptions: { frameOption: HeadersFrameOption.DENY, override: true },
        referrerPolicy: { referrerPolicy: HeadersReferrerPolicy.NO_REFERRER, override: true },
        strictTransportSecurity: { accessControlMaxAge: Duration.days(365), override: true },
      },
    });
    const everywhere = {
      viewerProtocolPolicy: ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
      responseHeadersPolicy: headers,
    };
    const web = new Distribution(this, "Web", {
      comment: "Co-op Copilot",
      defaultRootObject: "index.html",
      priceClass: PriceClass.PRICE_CLASS_100,
      defaultBehavior: { ...everywhere, origin: S3BucketOrigin.withOriginAccessControl(files) },
      additionalBehaviors: {
        "/api/*": {
          ...everywhere,
          origin: new HttpOrigin(Fn.select(2, Fn.split("/", api.apiEndpoint))),
          allowedMethods: AllowedMethods.ALLOW_ALL,
          // The answers are personal, so no copy of them stays anywhere.
          cachePolicy: CachePolicy.CACHING_DISABLED,
          originRequestPolicy: OriginRequestPolicy.ALL_VIEWER_EXCEPT_HOST_HEADER,
        },
      },
    });
    const address = `https://${web.distributionDomainName}/`;

    const browser = people.addClient("Browser", {
      // Anybody can read the code of a web page, so it has no secret. PKCE takes the place of one.
      generateSecret: false,
      authFlows: { userSrp: true },
      oAuth: {
        flows: { authorizationCodeGrant: true },
        scopes: [OAuthScope.OPENID],
        callbackUrls: [address],
        logoutUrls: [address],
      },
      preventUserExistenceErrors: true,
      accessTokenValidity: Duration.hours(1),
      idTokenValidity: Duration.hours(1),
      refreshTokenValidity: Duration.days(30),
    });
    // Without a style the login page does not open.
    new CfnManagedLoginBranding(this, "LoginStyle", {
      userPoolId: people.userPoolId,
      clientId: browser.userPoolClientId,
      useCognitoProvidedValues: true,
    });

    const answer = pythonFunction(this, "Answer", {
      description: "Answers the web app",
      handler: "coop.site.api",
      timeout: Duration.seconds(15),
      environment: { BUCKET: bucket.bucketName, TABLE: table.tableName },
    });
    bucket.grantRead(answer, JOBS_FILE);
    table.grant(
      answer,
      "dynamodb:GetItem",
      "dynamodb:Query",
      "dynamodb:PutItem",
      "dynamodb:DeleteItem",
    );

    const authorizer = new HttpJwtAuthorizer("LoggedIn", people.userPoolProviderUrl, {
      jwtAudience: [browser.userPoolClientId],
    });
    const integration = new HttpLambdaIntegration("Answer", answer);
    for (const [method, path] of [
      [HttpMethod.GET, "/api/jobs"],
      [HttpMethod.GET, "/api/mine"],
      [HttpMethod.POST, "/api/changes"],
    ] as const) {
      api.addRoutes({
        path,
        methods: [method],
        integration,
        authorizer,
        // Only the access token has scopes. The id token, which says who you are, opens nothing.
        authorizationScopes: [OAuthScope.OPENID.scopeName],
      });
    }

    new Alarm(this, "WebAppFailed", {
      alarmDescription: "The function behind the web app crashed. Its log says why.",
      metric: answer.metricErrors({ period: Duration.minutes(5), statistic: "Sum" }),
      threshold: 1,
      evaluationPeriods: 1,
      treatMissingData: TreatMissingData.NOT_BREACHING,
    }).addAlarmAction(new SnsAction(problems));

    new CfnOutput(this, "SiteAddress", { value: address });
    new CfnOutput(this, "SiteBucketName", { value: files.bucketName });
    new CfnOutput(this, "LoginAddress", { value: login.baseUrl() });
    new CfnOutput(this, "ClientId", { value: browser.userPoolClientId });
    new CfnOutput(this, "PoolId", { value: people.userPoolId });
  }
}
