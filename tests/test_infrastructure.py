"""Tests for step 7.6. Recorded plans and plans written here, read as data: no Terraform, no cloud and no network."""

import pytest

from intake_assistant.infrastructure import ALLOW, boundary_problems, load, residency_problems

DECISIONS = load("decisions.json")["decisions"]
DEPLOYMENT = "azurerm_cognitive_deployment.extraction"


def resource(address, after, actions=("create",)):
    type_ = address.split(".")[-2]
    return {"address": address, "mode": "managed", "type": type_, "change": {"actions": list(actions), "after": after}}


def plan(*resources):
    return {"resource_changes": list(resources)}


def firewall(*hosts, kind="ALLOWLIST"):
    source = {"generated_rules_type": kind, "target_types": ["TLS_SNI"], "targets": list(hosts)}
    return resource(
        "aws_networkfirewall_rule_group.egress", {"rule_group": [{"rules_source": [{"rules_source_list": [source]}]}]}
    )


def lifecycle(days=30, status="Enabled"):
    rule = {"id": "declined", "status": status, "filter": [{"prefix": "declined/"}], "expiration": [{"days": days}]}
    return resource("aws_s3_bucket_lifecycle_configuration.documents", {"rule": [rule]})


def deployment(kind="Standard"):
    return resource(DEPLOYMENT, {"sku": [{"name": kind, "capacity": 10}]})


# residency_problems: the UK, the model included.


def test_the_intake_plan_is_in_the_uk():
    assert residency_problems(load("plan.json"), DECISIONS) == []


def test_the_pilots_model_is_outside_the_uk_twice_over():
    assert residency_problems(load("plan-pilot.json"), DECISIONS) == [
        "azurerm_cognitive_account.intake is in swedencentral, outside the UK.",
        "azurerm_cognitive_deployment.extraction is a GlobalStandard deployment, which can process prompts outside the "
        "UK.",
    ]


@pytest.mark.parametrize("kind", ["GlobalStandard", "DataZoneStandard", "DeveloperTier", None])
def test_only_a_type_that_processes_in_the_geography_passes(kind):
    found = residency_problems(plan(deployment(kind)), DECISIONS)
    assert found == [f"{DEPLOYMENT} is a {kind} deployment, which can process prompts outside the UK."]
    assert residency_problems(plan(deployment("ProvisionedManaged")), DECISIONS) == []


def test_a_model_deployment_needs_a_recorded_check_of_its_model():
    assert residency_problems(plan(deployment()), {}) == [
        f"{DEPLOYMENT} has no recorded check that its model is offered as a Standard deployment in UK South."
    ]


def test_every_other_resource_is_in_a_uk_region_or_named():
    found = residency_problems(
        plan(
            resource("aws_s3_bucket.a", {"region": "eu-west-1"}),
            resource("azurerm_storage_account.b", {"location": "UK South"}),
            resource("aws_db_instance.c", {}),
        ),
        {},
    )
    assert found == [
        "aws_s3_bucket.a is in eu-west-1, outside the UK.",
        "aws_db_instance.c has no region; set its region or location.",
    ]


# boundary_problems: private, three hosts, 30 days.


def test_the_intake_plan_is_private_and_limited():
    assert boundary_problems(load("plan.json")) == []


def test_a_public_database_and_an_open_model_account_are_named():
    found = boundary_problems(
        plan(
            resource("aws_db_instance.intake", {"publicly_accessible": True}),
            resource("azurerm_cognitive_account.intake", {}),
            resource("azurerm_cognitive_account.other", {"public_network_access_enabled": True}),
            resource("azurerm_cognitive_account.closed", {"public_network_access_enabled": False}),
        )
    )
    assert found == [
        "aws_db_instance.intake has a public address.",
        "azurerm_cognitive_account.intake can be reached from the internet; set public_network_access_enabled to "
        "false.",
        "azurerm_cognitive_account.other can be reached from the internet; set public_network_access_enabled to false.",
    ]


def test_the_allow_list_is_exactly_the_three_hosts_in_any_order():
    assert boundary_problems(plan(firewall(*reversed(ALLOW)))) == []
    assert boundary_problems(plan(firewall(*ALLOW, ".openai.azure.com", "example.com"))) == [
        "aws_networkfirewall_rule_group.egress allows .openai.azure.com, example.com as well as the service's three "
        "hosts."
    ]
    assert boundary_problems(plan(firewall(ALLOW[0]))) == [
        f"aws_networkfirewall_rule_group.egress does not allow {ALLOW[1]}, {ALLOW[2]}."
    ]


def test_a_deny_list_allows_none_of_the_hosts():
    assert boundary_problems(plan(firewall(*ALLOW, kind="DENYLIST"))) == [
        f"aws_networkfirewall_rule_group.egress does not allow {', '.join(ALLOW)}."
    ]


@pytest.mark.parametrize(("days", "status"), [(365, "Enabled"), (29, "Enabled"), (30, "Disabled")])
def test_documents_are_deleted_after_30_days_by_an_enabled_rule(days, status):
    assert boundary_problems(plan(lifecycle(days, status))) == [
        "aws_s3_bucket_lifecycle_configuration.documents does not delete documents after 30 days."
    ]
    assert boundary_problems(plan(lifecycle())) == []


def test_a_deleted_resource_is_not_checked():
    gone = resource("aws_db_instance.old", None, actions=("delete",))
    assert boundary_problems(plan(gone)) == [] and residency_problems(plan(gone), {}) == []
