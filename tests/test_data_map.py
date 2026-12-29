"""Tests for step 7.1. The firm's brief and data maps, and flows written here: no cloud and no network."""

import pytest

from intake_assistant.data_map import data_map_problems, flow_problems, load

BRIEF = load("brief.json")


def flow(data="client's name", to="intake database", region="eu-west-2", purpose="to reply", retention="30 days"):
    return {"data": data, "to": to, "region": region, "purpose": purpose, "retention": retention}


# flow_problems: one flow.


@pytest.mark.parametrize("region", ["eu-west-2", "uksouth", "ukwest", "UK South", "UK West", "United Kingdom"])
def test_a_flow_in_the_uk_with_a_purpose_and_a_retention_passes(region):
    assert flow_problems(flow(region=region)) == []


@pytest.mark.parametrize("region", ["eu-west-1", "us-east-1", "swedencentral", "West Europe", "Europe"])
def test_a_flow_outside_the_uk_is_named_as_written(region):
    assert flow_problems(flow(region=region)) == [f"client's name goes to intake database in {region}, outside the UK."]


@pytest.mark.parametrize("region", ["", "  ", None])
def test_a_flow_with_no_region_is_named(region):
    assert flow_problems(flow(region=region)) == [
        "client's name goes to intake database with no region; name where it is kept."
    ]


def test_a_flow_with_no_purpose_or_retention_is_named_for_each():
    assert flow_problems(flow(purpose=" ", retention=None)) == [
        "client's name goes to intake database with no purpose; say why it is needed.",
        "client's name in intake database has no retention; say how long it is kept.",
    ]


# data_map_problems: the whole map against the brief.


def test_the_firms_data_map_meets_the_brief():
    assert data_map_problems(load("data-map.json"), BRIEF) == []


def test_the_pilots_data_map_does_not():
    assert data_map_problems(load("data-map-pilot.json"), BRIEF) == [
        "client's phone number is not in the data map; say where it goes.",
        "other parties' names is not in the data map; say where it goes.",
        "key dates is not in the data map; say where it goes.",
        "client's name in pilot database has no retention; say how long it is kept.",
        "enquiry text goes to the model (the engineer's own API key) in us-east-1, outside the UK.",
        "client's email address goes to usage analytics with no region; name where it is kept.",
        "client's email address goes to usage analytics with no purpose; say why it is needed.",
        "client's email address in usage analytics has no retention; say how long it is kept.",
    ]


def test_an_empty_map_misses_everything_in_the_brief_in_order():
    found = data_map_problems({"flows": []}, {"personal_data": ["b", "a"]})
    assert found == ["b is not in the data map; say where it goes.", "a is not in the data map; say where it goes."]


def test_an_item_is_mapped_only_by_its_exact_name():
    found = data_map_problems({"flows": [flow(data="Client's name")]}, {"personal_data": ["client's name"]})
    assert found == ["client's name is not in the data map; say where it goes."]


def test_every_flow_of_one_item_is_checked():
    flows = [flow(data="enquiry text"), flow(data="enquiry text", to="the model", region="eastus")]
    assert data_map_problems({"flows": flows}, {"personal_data": ["enquiry text"]}) == [
        "enquiry text goes to the model in eastus, outside the UK."
    ]
