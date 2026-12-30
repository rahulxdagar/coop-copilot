import { CfnOutput, Duration, Stack, type StackProps } from "aws-cdk-lib";
import {
  OidcProviderNative,
  PolicyStatement,
  Role,
  WebIdentityPrincipal,
} from "aws-cdk-lib/aws-iam";
import type { Construct } from "constructs";

/**
 * GitHub puts the numbers in for repositories made after July 15, 2026. A name can be given up and taken by
 * somebody else, a number cannot.
 */
const REPOSITORY = "rahulxdagar@56422428/coop-copilot@1516956250";
export const ENVIRONMENT = "aws";
const ISSUER = "token.actions.githubusercontent.com";

/** Lets GitHub Actions deploy without any stored key: GitHub proves who it is, and gets access for an hour. */
export class GitHubStack extends Stack {
  constructor(scope: Construct, id: string, props: StackProps) {
    super(scope, id, { ...props, description: "Co-op Copilot: lets GitHub Actions deploy" });

    const provider = new OidcProviderNative(this, "GitHub", {
      url: `https://${ISSUER}`,
      clientIds: ["sts.amazonaws.com"],
    });
    const role = new Role(this, "Deploy", {
      description: "For the deploy workflow, after you approve it on GitHub",
      maxSessionDuration: Duration.hours(1),
      assumedBy: new WebIdentityPrincipal(provider.oidcProviderArn, {
        StringEquals: {
          [`${ISSUER}:aud`]: "sts.amazonaws.com",
          [`${ISSUER}:sub`]: `repo:${REPOSITORY}:environment:${ENVIRONMENT}`,
        },
      }),
    });
    // CDK's own roles do the work. This one may only ask for them.
    role.addToPrincipalPolicy(
      new PolicyStatement({
        actions: ["sts:AssumeRole"],
        resources: [`arn:aws:iam::${this.account}:role/cdk-hnb659fds-*-${this.region}`],
      }),
    );
    new CfnOutput(this, "RoleArn", { value: role.roleArn });
  }
}
