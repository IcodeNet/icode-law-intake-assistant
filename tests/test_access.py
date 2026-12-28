"""Tests for step 7.4. The secret store's recorded answers, the claims of signed-in people and the enquiries, and ones
written here: no cloud, no identity provider and no network."""

import pytest

from intake_assistant.access import (
    FEE_EARNERS,
    INTAKE_OFFICERS,
    MODEL_KEY,
    MissingSecret,
    access,
    can_read,
    load,
    model_key,
)

ANSWERS = load("store.json")["answers"]
PEOPLE = load("people.json")["people"]
NEW, EMPLOYMENT, PROPERTY = load("enquiries.json")["enquiries"]
PROPERTY_TEAM = "5d6e7f80-1a2b-4c3d-8e4f-5a6b7c8d9e10"


def answer(value="k", stages=("AWSCURRENT",), name=MODEL_KEY):
    return {"Name": name, "SecretString": value, "VersionStages": list(stages)}


# model_key: the current value, or no start.


def test_the_current_value_is_read_not_the_previous_one():
    assert model_key(ANSWERS) == "acme-demo-model-key-new"
    assert model_key(list(reversed(ANSWERS))) == "acme-demo-model-key-new"


@pytest.mark.parametrize(
    "answers",
    [[], [answer(stages=("AWSPREVIOUS",))], [answer(value="")], [answer(name="acme-law/intake/other")]],
)
def test_no_current_value_means_no_start(answers):
    with pytest.raises(MissingSecret, match="acme-law/intake/model-key is not in the secret store"):
        model_key(answers)


def test_a_value_in_two_stages_is_current():
    assert model_key([answer("v2", ("AWSPENDING", "AWSCURRENT"))]) == "v2"


# access: what a person's groups give them.


def test_each_persons_access():
    assert access(PEOPLE["intake officer"]) == (True, frozenset())
    assert access(PEOPLE["property fee-earner"]) == (False, frozenset({"property"}))
    assert access(PEOPLE["fee-earner with no team"]) == (False, frozenset())
    assert access(PEOPLE["IT"]) == (False, frozenset())


def test_a_team_counts_only_for_a_fee_earner():
    assert access({"groups": [PROPERTY_TEAM]}) == (False, frozenset())
    assert access({"groups": [FEE_EARNERS, PROPERTY_TEAM]}) == (False, frozenset({"property"}))


@pytest.mark.parametrize("groups", [None, "3c1e7a52-0b6d-4f0e-9a41-5d2b8c7e1f01", {"a": 1}])
def test_groups_that_are_not_a_list_give_nothing(groups):
    assert access({"groups": groups}) == (False, frozenset())


# can_read: who reads which enquiry.


def test_an_intake_officer_reads_new_enquiries_only():
    assert can_read(PEOPLE["intake officer"], NEW)
    assert not can_read(PEOPLE["intake officer"], EMPLOYMENT)


def test_a_fee_earner_reads_their_own_teams_enquiries_only():
    assert can_read(PEOPLE["employment fee-earner"], EMPLOYMENT)
    assert not can_read(PEOPLE["employment fee-earner"], PROPERTY)
    assert not can_read(PEOPLE["property fee-earner"], EMPLOYMENT)
    assert not can_read(PEOPLE["property fee-earner"], NEW)


def test_nobody_else_reads_an_enquiry():
    for enquiry in (NEW, EMPLOYMENT, PROPERTY):
        assert not can_read(PEOPLE["IT"], enquiry)
        assert not can_read(PEOPLE["fee-earner with no team"], enquiry)
        assert not can_read({}, enquiry)


def test_both_roles_together_read_both():
    both = {"groups": [INTAKE_OFFICERS, FEE_EARNERS, PROPERTY_TEAM]}
    assert can_read(both, NEW) and can_read(both, PROPERTY) and not can_read(both, EMPLOYMENT)
