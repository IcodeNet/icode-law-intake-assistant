"""Tests for step 7.8. The pipeline's workflows, the runbooks and the handover lists, and ones written here: no
GitHub, no cloud and no network."""

import copy

import pytest

from intake_assistant.handover import load, open_items, out_of_step, pipeline

WORKFLOWS = pipeline()
RUNBOOK = load("runbook.json")
HANDOVER = load("handover.json")


def runbook(*commands):
    return {"entries": [{"task": f"task {n}", "command": command} for n, command in enumerate(commands, start=1)]}


# out_of_step: the runbook against the pipeline's inputs.


def test_the_pipelines_inputs():
    assert WORKFLOWS["deploy.yml"] == {"environment": True, "digest": True}
    assert WORKFLOWS["rollback.yml"] == {"environment": True, "digest": True, "from": True}


def test_the_current_runbook_is_in_step():
    assert out_of_step(RUNBOOK, WORKFLOWS) == []


def test_the_old_runbook_is_out_of_step():
    assert out_of_step(load("runbook-old.json"), WORKFLOWS) == [
        "deploy: deploy.yml has no input image.",
        "deploy: deploy.yml needs digest, and the runbook does not give it.",
        "roll back: rollback.yml needs from, and the runbook does not give it.",
    ]


def test_a_workflow_the_pipeline_no_longer_has_is_named():
    assert out_of_step(runbook("gh workflow run release.yml -f digest=x"), WORKFLOWS) == [
        "task 1: the pipeline has no workflow release.yml."
    ]


def test_every_field_flag_counts_and_a_field_with_no_value_does_not():
    assert out_of_step(runbook("gh workflow run deploy.yml --field environment=staging -F digest=x"), WORKFLOWS) == []
    assert out_of_step(runbook("gh workflow run deploy.yml -f environment=staging -f digest"), WORKFLOWS) == [
        "task 1: deploy.yml needs digest, and the runbook does not give it."
    ]


def test_other_commands_are_not_the_pipelines():
    assert out_of_step(runbook("az ad group member add --group g --member-id x", "gh run list"), WORKFLOWS) == []


# open_items: the checklist.


def test_the_handover_can_be_signed_off():
    assert open_items(HANDOVER, RUNBOOK, WORKFLOWS) == []


def test_the_first_proposal_has_every_kind_of_open_item():
    assert open_items(load("handover-pilot.json"), load("runbook-old.json"), WORKFLOWS) == [
        "The restore drill took 145 minutes, over the 120 the firm allows.",
        "GitHub organisation acme-law is owned by sam.okafor@northgate-ai.example.",
        "Nobody at the firm has run 'restore a backup'.",
        "deploy: deploy.yml has no input image.",
        "deploy: deploy.yml needs digest, and the runbook does not give it.",
        "roll back: rollback.yml needs from, and the runbook does not give it.",
    ]


@pytest.mark.parametrize(("down", "lost", "open_"), [(120, 15, 0), (121, 15, 1), (120, 16, 1), (200, 60, 2)])
def test_the_drill_is_held_to_both_targets_on_their_lines(down, lost, open_):
    handover = copy.deepcopy(HANDOVER)
    handover["drill"] = {"down_minutes": down, "lost_minutes": lost}
    assert len(open_items(handover, RUNBOOK, WORKFLOWS)) == open_
    if lost > 15:
        assert f"The restore drill lost {lost} minutes of data, over the 15 the firm allows." in open_items(
            handover, RUNBOOK, WORKFLOWS
        )


def test_an_entry_nobody_has_run_is_open():
    handover = copy.deepcopy(HANDOVER)
    del handover["tried"]["add a user"]
    assert open_items(handover, RUNBOOK, WORKFLOWS) == ["Nobody at the firm has run 'add a user'."]


def test_an_owner_whose_address_only_ends_like_the_firms_is_not_the_firm():
    handover = copy.deepcopy(HANDOVER)
    handover["owners"]["Budget aws_budgets_budget.intake"] = "tom@notacme-law.example"
    assert open_items(handover, RUNBOOK, WORKFLOWS) == [
        "Budget aws_budgets_budget.intake is owned by tom@notacme-law.example."
    ]
