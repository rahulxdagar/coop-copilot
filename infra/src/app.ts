import { App, Tags } from "aws-cdk-lib";
import { AlertsStack } from "./alerts.ts";
import { BudgetStack } from "./budget.ts";
import { GitHubStack } from "./github.ts";

/** Kept apart from the start, so that the budget exists before anything that could cost something. */
export function build(app = new App()) {
  // The account is the one you are signed in to. Without one, everything except deploying still works.
  const env = { region: "ca-central-1", account: process.env.CDK_DEFAULT_ACCOUNT };

  const stacks = {
    budget: new BudgetStack(app, "CoopBudget", { env }),
    alerts: new AlertsStack(app, "CoopAlerts", { env }),
    github: new GitHubStack(app, "CoopGitHub", { env }),
  };
  Tags.of(app).add("project", "coop-copilot");
  return stacks;
}

if (import.meta.main) build();
