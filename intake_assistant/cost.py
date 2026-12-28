"""Step 7.7: cost and alerts. Module 6 for the intake assistant: each budget set from step 6.1's estimate with room
to spare, and each with an owner at the firm, an alert on actual spend and one on forecast spend.

Everything here reads files in `intake_assistant/data/cost`: two recorded plans and the estimate. No cloud, no billing
data and no network. Run it with `python -m intake_assistant.cost`.
"""

import json
from decimal import ROUND_CEILING, Decimal
from pathlib import Path
from typing import Any

HERE = Path(__file__).parent / "data" / "cost"

# Room above the estimate that a budget leaves, in percent: what the estimate cannot see (step 6.1) fits in it.
HEADROOM = 20
# The people who own the firm's bill (step 6.2).
OWNERS = {
    "priya.shah@acme-law.example": "Priya Shah, the firm's IT manager",
    "tom.reid@acme-law.example": "Tom Reid, the firm's practice manager",
}


def load(name: str) -> dict[str, Any]:
    """A JSON file from this module's data folder."""
    data: dict[str, Any] = json.loads((HERE / name).read_text(encoding="utf-8"))
    return data


def budgets(plan: dict[str, Any]) -> list[tuple[str, Decimal, list[tuple[str, list[str]]]]]:
    """(address, amount, alerts) for each budget the plan leaves in place, in its order. An AWS budget's amount is
    `limit_amount` and an Azure budget's `amount`; each alert is (kind, emails), kind "actual" or "forecast", as step
    6.2 reads them (only alerts on spend going up, and an enabled Azure alert)."""
    found = []
    for change in plan.get("resource_changes") or []:
        after, type_ = change["change"].get("after"), change.get("type")
        if change.get("mode") != "managed" or after is None:
            continue
        alerts: list[tuple[str, list[str]]] = []
        if type_ == "aws_budgets_budget":
            for note in after.get("notification") or []:
                if note.get("comparison_operator") == "GREATER_THAN":
                    kind = "forecast" if note.get("notification_type") == "FORECASTED" else "actual"
                    alerts.append((kind, list(note.get("subscriber_email_addresses") or [])))
            found.append((change["address"], Decimal(str(after["limit_amount"])), alerts))
        elif type_ == "azurerm_consumption_budget_resource_group":
            for note in after.get("notification") or []:
                if note.get("operator") in ("GreaterThan", "GreaterThanOrEqualTo") and note.get("enabled") is not False:
                    kind = "forecast" if note.get("threshold_type") == "Forecasted" else "actual"
                    alerts.append((kind, list(note.get("contact_emails") or [])))
            found.append((change["address"], Decimal(str(after["amount"])), alerts))
    return found


def budget_amount(estimate: Decimal, headroom: int = HEADROOM) -> Decimal:
    """The least budget for an estimate: the estimate plus `headroom` percent, worked exactly (multiplied before it
    is divided), then rounded up to a whole unit, never down: 47.03 with 20% is 56.436, so 57."""
    return (estimate * (100 + headroom) / 100).to_integral_value(rounding=ROUND_CEILING)


def budget_problems(plan: dict[str, Any], estimates: dict[str, Any]) -> list[str]:
    """Why the intake assistant's budgets cannot be handed over, for each budget in the plan's order:
    - no estimate for it in `estimates` (by address): "<address> has no estimate; price it with step 6.1."
    - otherwise, an amount below budget_amount of its estimate: "<address> is <amount> <currency>, below the
      estimate of <estimate> <currency> with 20% to spare (<least> <currency>)."
    - no alert that reaches anyone in OWNERS: "<address> has no owner at the firm; send its alerts to Priya Shah or
      Tom Reid."
    - no actual-spend alert: "<address> has no alert on actual spend."
    - no forecast alert: "<address> has no alert on forecast spend."
    The amount is written as the plan holds it, and the least as a whole number."""
    problems = []
    for address, amount, alerts in budgets(plan):
        estimate = estimates.get(address)
        if estimate is None:
            problems.append(f"{address} has no estimate; price it with step 6.1.")
        else:
            least = budget_amount(Decimal(estimate["amount"]))
            if amount < least:
                problems.append(
                    f"{address} is {amount} {estimate['currency']}, below the estimate of {estimate['amount']} "
                    f"{estimate['currency']} with 20% to spare ({least} {estimate['currency']})."
                )
        if not any(email in OWNERS for _, emails in alerts for email in emails):
            problems.append(f"{address} has no owner at the firm; send its alerts to Priya Shah or Tom Reid.")
        if not any(kind == "actual" for kind, _ in alerts):
            problems.append(f"{address} has no alert on actual spend.")
        if not any(kind == "forecast" for kind, _ in alerts):
            problems.append(f"{address} has no alert on forecast spend.")
    return problems


def demo() -> None:
    """The intake assistant's budgets, and the engineer's first draft of them."""
    estimates = load("estimate.json")["estimates"]
    for name in ("plan.json", "plan-pilot.json"):
        print(f"{name}:")
        for line in budget_problems(load(name), estimates) or ["Each budget covers its estimate, with an owner."]:
            print(" ", line)


if __name__ == "__main__":
    demo()
