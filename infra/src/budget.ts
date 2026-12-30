import { CfnParameter, Stack, type StackProps } from "aws-cdk-lib";
import { CfnBudget } from "aws-cdk-lib/aws-budgets";
import type { Construct } from "constructs";

export const DOLLARS_A_MONTH = 5;

/** Emails you when the month gets more expensive than planned. A budget only warns, it stops nothing. */
export class BudgetStack extends Stack {
  constructor(scope: Construct, id: string, props: StackProps) {
    super(scope, id, { ...props, description: "Co-op Copilot: warns about costs" });

    const address = emailParameter(this);
    const warn = (notificationType: "ACTUAL" | "FORECASTED", threshold: number) => ({
      notification: { notificationType, threshold, comparisonOperator: "GREATER_THAN" },
      subscribers: [{ subscriptionType: "EMAIL", address }],
    });
    new CfnBudget(this, "Budget", {
      budget: {
        budgetName: "coop-copilot-month",
        budgetType: "COST",
        timeUnit: "MONTHLY",
        budgetLimit: { amount: DOLLARS_A_MONTH, unit: "USD" },
        // Credits pay for everything. If they counted, the budget would always see $0.
        costTypes: { includeCredit: false, includeRefund: false },
      },
      notificationsWithSubscribers: [
        warn("ACTUAL", 20),
        warn("ACTUAL", 60),
        warn("ACTUAL", 100),
        warn("FORECASTED", 100),
      ],
    });
  }
}

/** Given when you deploy, so that the address is never in the code. AWS remembers it for the next time. */
export function emailParameter(stack: Stack): string {
  return new CfnParameter(stack, "Email", {
    description: "Where the emails go",
    allowedPattern: "[^@\\s]+@[^@\\s]+\\.[^@\\s]+",
  }).valueAsString;
}
