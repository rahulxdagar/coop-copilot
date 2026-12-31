import { App, Tags } from "aws-cdk-lib";
import { AlertsStack } from "./alerts.ts";
import { BudgetStack } from "./budget.ts";
import { GitHubStack } from "./github.ts";
import { SiteStack } from "./site.ts";

/** Kept apart from the start, so that the budget exists before anything that could cost something. */
export function build(app = new App()) {
  // The account is the one you are signed in to. Without one, everything except deploying still works.
  const env = { region: "ca-central-1", account: process.env.CDK_DEFAULT_ACCOUNT };

  const budget = new BudgetStack(app, "CoopBudget", { env });
  const alerts = new AlertsStack(app, "CoopAlerts", { env });
  const { bucket, table, problems } = alerts;
  const stacks = {
    budget,
    alerts,
    site: new SiteStack(app, "CoopSite", { env, bucket, table, problems }),
    github: new GitHubStack(app, "CoopGitHub", { env }),
  };
  Tags.of(app).add("project", "coop-copilot");
  return stacks;
}

if (import.meta.main) build();
