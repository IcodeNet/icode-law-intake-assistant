"""Tests for step 7.7. Recorded plans, the estimate, and budgets written here: no cloud and no network."""

from decimal import Decimal

import pytest

from intake_assistant.cost import budget_amount, budget_problems, budgets, load

ESTIMATES = load("estimate.json")["estimates"]
IT = "priya.shah@acme-law.example"
AWS = "aws_budgets_budget.intake"


def aws(limit="600", notes=(("ACTUAL", IT), ("FORECASTED", IT))):
    after = {
        "limit_amount": limit,
        "notification": [
            {"comparison_operator": "GREATER_THAN", "notification_type": kind, "subscriber_email_addresses": [email]}
            for kind, email in notes
        ],
    }
    return {
        "resource_changes": [
            {"address": AWS, "mode": "managed", "type": "aws_budgets_budget", "change": {"after": after}}
        ]
    }


# budget_amount: the estimate with room to spare, rounded up.


@pytest.mark.parametrize(
    ("estimate", "least"), [("47.03", 57), ("487.43", 585), ("50", 60), ("0.01", 1), ("100.00", 120)]
)
def test_the_least_budget_is_rounded_up_to_a_whole_unit(estimate, least):
    assert budget_amount(Decimal(estimate)) == Decimal(least)


def test_the_headroom_can_be_given():
    assert budget_amount(Decimal("100"), 0) == Decimal("100")
    assert budget_amount(Decimal("100"), 35) == Decimal("135")


def test_an_amount_that_comes_out_whole_is_not_rounded_up_further():
    # 2.5 with 20% is exactly 3, so the least budget is 3, not 4.
    assert budget_amount(Decimal("2.5")) == Decimal("3")


# budget_problems: every budget covers its estimate and has an owner.


def test_the_intake_assistants_budgets_pass():
    assert budget_problems(load("plan.json"), ESTIMATES) == []
    assert [(address, amount) for address, amount, _ in budgets(load("plan.json"))] == [
        (AWS, Decimal("600")),
        ("azurerm_consumption_budget_resource_group.model", Decimal("60")),
    ]


def test_the_first_draft_is_refused():
    assert budget_problems(load("plan-pilot.json"), ESTIMATES) == [
        "aws_budgets_budget.intake is 450 USD, below the estimate of 487.43 USD with 20% to spare (585 USD).",
        "azurerm_consumption_budget_resource_group.model has no owner at the firm; send its alerts to Priya Shah or "
        "Tom Reid.",
    ]


def test_a_budget_exactly_at_the_least_passes_and_one_unit_below_does_not():
    assert budget_problems(aws("585"), ESTIMATES) == []
    assert budget_problems(aws("584"), ESTIMATES) == [
        "aws_budgets_budget.intake is 584 USD, below the estimate of 487.43 USD with 20% to spare (585 USD)."
    ]


def test_a_budget_with_no_owner_is_refused():
    found = budget_problems(
        aws(notes=(("ACTUAL", "sam.okafor@northgate-ai.example"), ("FORECASTED", "x@y.example"))), ESTIMATES
    )
    assert found == ["aws_budgets_budget.intake has no owner at the firm; send its alerts to Priya Shah or Tom Reid."]


def test_a_budget_with_no_forecast_alert_is_refused():
    assert budget_problems(aws(notes=(("ACTUAL", IT),)), ESTIMATES) == [
        "aws_budgets_budget.intake has no alert on forecast spend."
    ]


def test_a_budget_with_no_estimate_is_named():
    assert budget_problems(aws(), {}) == ["aws_budgets_budget.intake has no estimate; price it with step 6.1."]
