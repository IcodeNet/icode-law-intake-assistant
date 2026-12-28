"""Tests for the changes since the course (README.md, "Changes since the course"): edge cases the course's recorded
data never reaches. Each would crash the check, or let something through, in the course's solution."""

import json

import pytest

from intake_assistant import handover, image, intake

# Step 7.2: a party with an empty name.


def reply_with_party(name):
    enquiry = intake.load()["enquiries"][0]
    reply = json.loads(enquiry["reply"])
    reply["parties"].append({"name": name, "role": "other"})
    return {**enquiry, "reply": json.dumps(reply)}


def test_a_party_with_an_empty_name_does_not_fit_the_form():
    enquiry = reply_with_party("")
    assert intake.extract(enquiry) == (
        None,
        [f"The model's reply for {enquiry['id']} does not fit the form; send it to a person."],
    )


def test_a_party_whose_name_is_only_spaces_is_still_not_written_in_the_enquiry():
    form, problems = intake.extract(reply_with_party(" "))
    assert form is None
    assert problems == ["  is not written in the enquiry; keep each name exactly as the client wrote it."]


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


def test_a_flag_that_only_starts_like_a_field_flag_gives_no_input():
    assert handover.fields(["--fields=digest=x", "-fx=1"]) == []
