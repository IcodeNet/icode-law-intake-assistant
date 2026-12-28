"""Tests for step 7.2. Invented enquiries and the model's recorded replies, and replies written here: no model and no
network."""

import json
from datetime import date

from intake_assistant.intake import DECISION, Extraction, KeyDate, Party, extract, grounding_problems, intake_form, load

ENQUIRIES = load()["enquiries"]
TEXT = ENQUIRIES[0]["text"]


def extraction(parties=(("Daniel Okoro", "client"),), dates=(), urgency="urgent", matter="commercial property"):
    return Extraction(
        parties=[Party(name=name, role=role) for name, role in parties],
        matter_type=matter,
        urgency=urgency,
        key_dates=[KeyDate(what=what, date=day, quote=quote) for what, day, quote in dates],
    )


# grounding_problems: nothing the enquiry does not say.


def test_names_and_dates_from_the_enquiry_pass():
    found = extraction(
        parties=[("Daniel Okoro", "client"), ("Harrow Street Properties Ltd", "other side")],
        dates=[("reply", date(2027, 2, 12), "before 12 February 2027")],
    )
    assert grounding_problems(TEXT, found) == []


def test_a_name_changed_in_any_way_is_named():
    for changed in ("daniel okoro", "Dan Okoro", "Daniel  Okoro", "Harrow Street Properties Limited"):
        found = grounding_problems(TEXT, extraction(parties=[(changed, "client")]))
        assert found == [f"{changed} is not written in the enquiry; keep each name exactly as the client wrote it."]


def test_a_name_that_is_only_the_start_of_a_longer_one_is_not_written():
    text = "My brother, Patrick O'Neill, is contesting the will."
    assert grounding_problems(text, extraction(parties=[("Patrick O'Neil", "other side")])) != []
    assert grounding_problems(text, extraction(parties=[("Patrick O'Neill", "other side")])) == []


def test_a_date_must_be_written_in_the_enquirys_own_words():
    guessed = extraction(parties=(), dates=[("date of death", date(2026, 12, 1), "last month")])
    assert grounding_problems("She died last month.", guessed) == [
        "The date for date of death is not in the enquiry's own words; leave it missing rather than guess."
    ]
    not_there = extraction(parties=(), dates=[("lease ends", date(2027, 3, 31), "on 31 March 2027")])
    assert grounding_problems("The lease ends soon.", not_there) != []
    no_quote = extraction(dates=[("lease ends", date(2027, 3, 31), None)])
    assert grounding_problems(TEXT, no_quote) != []


def test_a_quote_that_names_another_date_does_not_back_it():
    wrong = extraction(dates=[("lease ends", date(2027, 3, 30), "on 31 March 2027")])
    assert grounding_problems(TEXT, wrong) != []


def test_each_written_form_of_a_date_backs_it():
    for quote in ("by 12 February 2027", "by 2027-02-12", "by 12/02/2027"):
        found = extraction(parties=(), dates=[("reply", date(2027, 2, 12), quote)])
        assert grounding_problems(f"Please reply {quote}.", found) == [], quote


def test_a_missing_date_is_not_a_problem_here():
    assert grounding_problems(TEXT, extraction(dates=[("dismissal", None, "on Friday")])) == []


# intake_form: what a person reads.


def test_the_form_for_the_lease_enquiry():
    form, problems = extract(ENQUIRIES[0])
    assert problems == []
    assert form == {
        "enquiry": "ENQ-2027-0142",
        "clients": ["Daniel Okoro", "Anjali Mistry"],
        "other side": ["Harrow Street Properties Ltd"],
        "matter type": "commercial property",
        "urgency": "urgent",
        "key dates": {"reply to the landlord": "2027-02-12", "lease ends": "2027-03-31"},
        "missing": [],
        "check for conflicts": ["Daniel Okoro", "Anjali Mistry", "Harrow Street Properties Ltd"],
        "decision": DECISION,
    }


def test_what_the_form_does_not_know_is_listed_as_missing_never_filled_in():
    form = intake_form(
        "E1", extraction(parties=[("A", "other side")], urgency="unclear", dates=[("hearing", None, None)])
    )
    assert form["missing"] == ["a client", "the urgency", "hearing"]
    assert form["key dates"] == {} and form["clients"] == []


def test_every_name_is_listed_for_the_conflict_check_once_and_nothing_is_decided():
    found = extraction(parties=[("A", "client"), ("B", "other side"), ("C", "other"), ("A", "other")])
    form = intake_form("E1", found)
    assert form["check for conflicts"] == ["A", "B", "C"]
    assert form["decision"] == DECISION
    assert list(form) == [
        "enquiry",
        "clients",
        "other side",
        "matter type",
        "urgency",
        "key dates",
        "missing",
        "check for conflicts",
        "decision",
    ]


# extract: the recorded enquiries through the service.


def test_a_changed_name_and_a_guessed_date_keep_the_form_back():
    assert extract(ENQUIRIES[1]) == (
        None,
        [
            "Eileen O'Neil is not written in the enquiry; keep each name exactly as the client wrote it.",
            "The date for date of death is not in the enquiry's own words; leave it missing rather than guess.",
        ],
    )


def test_a_reply_that_does_not_fit_the_form_goes_to_a_person():
    assert extract(ENQUIRIES[2]) == (
        None,
        ["The model's reply for ENQ-2027-0144 does not fit the form; send it to a person."],
    )
    broken = {"id": "E9", "text": "", "reply": "not json"}
    assert extract(broken) == (None, ["The model's reply for E9 does not fit the form; send it to a person."])
    extra = json.loads(ENQUIRIES[3]["reply"]) | {"decision": "take it on"}
    assert extract({**ENQUIRIES[3], "reply": json.dumps(extra)})[0] is None


def test_a_missing_date_is_shown_as_missing():
    form, problems = extract(ENQUIRIES[3])
    assert problems == [] and form["missing"] == ["dismissal"] and form["key dates"] == {}
