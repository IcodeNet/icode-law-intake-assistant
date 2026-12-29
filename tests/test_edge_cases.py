"""Tests for the changes since the course (README.md, "Changes since the course"): edge cases the course's recorded
data never reaches. Each would crash the check, or let something through, in the course's solution; the rest show
that what passed before still passes."""

import copy
import json
from datetime import date

import pytest

from intake_assistant import cost, handover, image, infrastructure, intake

# Step 7.2: blank names, repeated labels for key dates, and a date inside a longer one.


def first_enquiry(change):
    enquiry = intake.load()["enquiries"][0]
    reply = json.loads(enquiry["reply"])
    change(reply)
    return {**enquiry, "reply": json.dumps(reply)}


def does_not_fit(enquiry):
    return (None, [f"The model's reply for {enquiry['id']} does not fit the form; send it to a person."])


@pytest.mark.parametrize("name", ["", " ", "\n", " \t\n "])
def test_a_party_with_a_blank_name_does_not_fit_the_form(name):
    enquiry = first_enquiry(lambda reply: reply["parties"].append({"name": name, "role": "other"}))
    assert intake.extract(enquiry) == does_not_fit(enquiry)


@pytest.mark.parametrize("label", ["", " ", "\n"])
def test_a_key_date_with_a_blank_label_does_not_fit_the_form(label):
    enquiry = first_enquiry(lambda reply: reply["key_dates"][0].update(what=label))
    assert intake.extract(enquiry) == does_not_fit(enquiry)


def test_an_iso_date_joined_to_a_time_does_not_back_the_date():
    assert not intake.holds("at 2027-02-12T09:00", date(2027, 2, 12))


def test_a_name_that_is_not_blank_is_kept_exactly_as_written():
    assert intake.Party(name=" Daniel Okoro\n", role="other").name == " Daniel Okoro\n"


def test_two_key_dates_with_the_same_label_do_not_fit_the_form():
    def repeat(reply):
        reply["key_dates"][1]["what"] = reply["key_dates"][0]["what"]

    enquiry = first_enquiry(repeat)
    assert intake.extract(enquiry) == does_not_fit(enquiry)


def test_a_date_inside_a_longer_one_does_not_back_it():
    quote = "before 12 February 2027"
    assert intake.holds(quote, date(2027, 2, 12))
    assert not intake.holds(quote, date(2027, 2, 2))
    assert not intake.holds("on 2027-02-123", date(2027, 2, 12))
    assert not intake.holds("by 112/02/2027", date(2027, 2, 12))

    def guess(reply):
        reply["key_dates"][0]["date"] = "2027-02-02"

    form, problems = intake.extract(first_enquiry(guess))
    assert form is None
    assert problems == [
        "The date for reply to the landlord is not in the enquiry's own words; leave it missing rather than guess."
    ]
    form, problems = intake.extract(first_enquiry(lambda reply: None))
    assert problems == [] and form["key dates"]["reply to the landlord"] == "2027-02-12"


# Step 7.3: GitHub's `write-all` shorthand for permissions.


def test_write_all_at_the_top_gives_every_job_a_cloud_token():
    workflow = {"permissions": "write-all", "jobs": {}}
    assert image.pipeline_problems(workflow) == [
        "Every job can ask for a cloud token; give id-token: write only to the deploy jobs."
    ]


def test_write_all_on_a_job_that_does_not_deploy_gives_it_a_cloud_token():
    workflow = {"jobs": {"build": {"permissions": "write-all", "steps": []}}}
    assert image.pipeline_problems(workflow) == ["build can ask for a cloud token but does not deploy."]


@pytest.mark.parametrize("permissions", ["read-all", {}, None, {"contents": "write"}, {"id-token": "read"}])
def test_other_permissions_give_no_cloud_token(permissions):
    assert not image.can_ask_for_token(permissions)
    assert image.pipeline_problems({"permissions": permissions, "jobs": {}}) == []


# Step 7.8: a field joined to its flag by "=".


def run(command):
    return handover.out_of_step({"entries": [{"task": "deploy", "command": command}]}, handover.pipeline())


@pytest.mark.parametrize(
    "command",
    [
        "gh workflow run deploy.yml --field=environment=staging --raw-field=digest=x",
        "gh workflow run deploy.yml -f=environment=staging -F=digest=x",
        "gh workflow run deploy.yml --field=environment=staging -f digest=x",
    ],
)
def test_a_field_joined_to_its_flag_gives_its_input(command):
    assert run(command) == []


def test_a_joined_field_the_workflow_does_not_have_is_named():
    assert run("gh workflow run deploy.yml -f environment=staging -f digest=x --field=image=y") == [
        "deploy: deploy.yml has no input image."
    ]


def test_a_joined_flag_with_no_key_gives_no_input():
    assert run("gh workflow run deploy.yml -f environment=staging --field=digest") == [
        "deploy: deploy.yml needs digest, and the runbook does not give it."
    ]


def test_a_field_flag_with_nothing_after_it_gives_no_input():
    assert handover.fields(["-f"]) == []
    assert handover.fields(["-f", "environment=staging", "--field"]) == ["environment"]


def test_a_flag_that_only_starts_like_a_field_flag_gives_no_input():
    assert handover.fields(["--fields=digest=x", "-fx=1"]) == []


# Step 7.6: the database must say it is private, and the 30-day rule must cover the declined documents.

PLAN = infrastructure.load("plan.json")


def changed(kind, change):
    plan = copy.deepcopy(PLAN)
    for resource in plan["resource_changes"]:
        if resource["type"] == kind:
            change(resource)
    return infrastructure.boundary_problems(plan)


def test_the_firms_plan_still_passes():
    assert infrastructure.boundary_problems(PLAN) == []


def test_a_database_whose_public_access_is_known_only_after_apply_is_reported():
    def unknown(resource):
        del resource["change"]["after"]["publicly_accessible"]
        resource["change"]["after_unknown"] = {"publicly_accessible": True}

    assert changed("aws_db_instance", unknown) == [
        "aws_db_instance.intake may have a public address: publicly_accessible is known only after apply; set it to "
        "false."
    ]


@pytest.mark.parametrize("value", ["missing", None, "false"])
def test_a_database_that_does_not_say_false_is_reported(value):
    def unsaid(resource):
        if value == "missing":
            del resource["change"]["after"]["publicly_accessible"]
        else:
            resource["change"]["after"]["publicly_accessible"] = value

    assert changed("aws_db_instance", unsaid) == [
        "aws_db_instance.intake does not say it is private; set publicly_accessible to false."
    ]


def rule(resource):
    return resource["change"]["after"]["rule"][0]


LIFECYCLE = "aws_s3_bucket_lifecycle_configuration"
NOT_DELETED = ["aws_s3_bucket_lifecycle_configuration.documents does not delete documents after 30 days."]


def test_a_30_day_rule_for_other_documents_does_not_delete_the_declined_ones():
    assert changed(LIFECYCLE, lambda resource: rule(resource).update(filter=[{"prefix": "unrelated/"}])) == NOT_DELETED


def test_a_30_day_rule_for_other_documents_beside_a_disabled_one_for_the_declined_does_not_count():
    def swap(resource):
        other = {**copy.deepcopy(rule(resource)), "id": "other", "filter": [{"prefix": "unrelated/"}]}
        rule(resource)["status"] = "Disabled"
        resource["change"]["after"]["rule"].append(other)

    assert changed(LIFECYCLE, swap) == NOT_DELETED


@pytest.mark.parametrize("filter_", [[], [{}], [{"prefix": ""}], [{"prefix": "declined"}], [{"prefix": None}]])
def test_a_30_day_rule_for_the_whole_bucket_or_a_wider_prefix_would_delete_accepted_matters_too(filter_):
    assert changed(LIFECYCLE, lambda resource: rule(resource).update(filter=filter_)) == NOT_DELETED


def test_a_30_day_rule_inside_the_declined_folder_counts():
    assert changed(LIFECYCLE, lambda resource: rule(resource).update(filter=[{"prefix": "declined/2027/"}])) == []


def test_a_30_day_rule_filtered_by_tag_does_not_cover_every_declined_document():
    tagged = [{"prefix": "declined/", "tag": [{"key": "kind", "value": "letter"}]}]
    assert changed(LIFECYCLE, lambda resource: rule(resource).update(filter=tagged)) == NOT_DELETED


# Step 7.7: a forecast alert is not an alert on actual spend.


def test_a_budget_with_only_forecast_alerts_has_no_alert_on_actual_spend():
    plan = cost.load("plan.json")
    for resource in plan["resource_changes"]:
        after = resource["change"]["after"] or {}
        if "notification" not in after:
            continue
        after["notification"] = [
            note
            for note in after["notification"]
            if (note.get("notification_type") or note.get("threshold_type")) not in ("ACTUAL", "Actual")
        ]
    assert cost.budget_problems(plan, cost.load("estimate.json")["estimates"]) == [
        "aws_budgets_budget.intake has no alert on actual spend.",
        "azurerm_consumption_budget_resource_group.model has no alert on actual spend.",
    ]


def test_a_prefix_filter_in_the_shape_terraform_writes_covers_the_declined_documents():
    # terraform show -json writes every setting of a filter block, the empty ones too.
    written = [
        {"prefix": "declined/", "tag": [], "and": [], "object_size_greater_than": None, "object_size_less_than": None}
    ]
    assert changed(LIFECYCLE, lambda resource: rule(resource).update(filter=written)) == []


@pytest.mark.parametrize(("prefix", "found"), [("declined/", []), ("unrelated/", NOT_DELETED)])
def test_a_rules_own_older_prefix_is_read_too(prefix, found):
    def older(resource):
        rule(resource).pop("filter", None)
        rule(resource)["prefix"] = prefix

    assert changed(LIFECYCLE, older) == found


@pytest.mark.parametrize(("older", "filtered"), [("declined/", "unrelated/"), ("unrelated/", "declined/")])
def test_a_rule_whose_older_prefix_and_filter_prefix_disagree_does_not_count(older, filtered):
    # A rule with both prefixes, one of them outside declined/: the check cannot tell which one applies, so the rule
    # might delete documents outside declined/, and it does not count. Terraform's provider does not write this
    # shape, but a plan file edited by hand could hold it.
    def both(resource):
        rule(resource)["prefix"] = older
        rule(resource)["filter"] = [{"prefix": filtered}]

    assert changed(LIFECYCLE, both) == NOT_DELETED


def test_unknown_reads_the_settings_of_the_resource_named():
    plan = {
        "resource_changes": [
            {"address": "aws_db_instance.other", "change": {"after_unknown": {"publicly_accessible": True}}},
            {"address": "aws_db_instance.intake", "change": {"after_unknown": {"endpoint": True}}},
        ]
    }
    assert infrastructure.unknown(plan, "aws_db_instance.intake") == {"endpoint": True}
    assert infrastructure.unknown(plan, "aws_db_instance.missing") == {}
