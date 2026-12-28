"""Tests for step 7.5. A recorded day of requests and two audit logs, and logs written here: no database and no
network."""

import copy

from intake_assistant.audit import GENESIS, broken_at, entries_for, entry_hash, load, log_problems, record

EVENTS = load("events.json")["events"]
LOG = load("log.json")["entries"]
WHO = "22222222-2222-4222-8222-222222222222"


def event(action="view", enquiries=("ENQ-1",), at="2027-02-15T09:00:00Z", who=WHO):
    return {"at": at, "who": who, "action": action, "enquiries": list(enquiries)}


def built(*events):
    log = []
    for item in events:
        for entry in entries_for(item):
            record(log, entry)
    return log


# entries_for: what each request must leave in the log.


def test_a_view_and_a_change_each_leave_one_entry():
    assert entries_for(event()) == [{"at": "2027-02-15T09:00:00Z", "who": WHO, "action": "view", "enquiry": "ENQ-1"}]
    assert [e["action"] for e in entries_for(event("change"))] == ["change"]


def test_an_export_leaves_one_entry_per_enquiry():
    found = entries_for(event("export", ["ENQ-1", "ENQ-2", "ENQ-3"]))
    assert [entry["enquiry"] for entry in found] == ["ENQ-1", "ENQ-2", "ENQ-3"]
    assert {entry["action"] for entry in found} == {"export"}


def test_a_request_that_touches_no_enquiry_leaves_none():
    assert entries_for(event("health", [])) == []
    assert entries_for(event("sign-in", ["ENQ-1"])) == []


# record: each entry chained to the one before.


def test_the_first_entry_follows_genesis_and_the_next_follows_it():
    log = []
    first = record(log, entries_for(event())[0])
    second = record(log, entries_for(event("change"))[0])
    assert [first["position"], second["position"]] == [1, 2]
    assert first["prev"] == GENESIS and second["prev"] == first["hash"]
    fields = {name: first[name] for name in ("position", "at", "who", "action", "enquiry")}
    assert first["hash"] == entry_hash(fields, GENESIS)
    assert list(first) == ["position", "at", "who", "action", "enquiry", "prev", "hash"]
    assert log == [first, second]


def test_the_firms_log_is_the_days_requests_recorded():
    assert built(*EVENTS) == LOG
    assert broken_at(LOG) is None


# log_problems: the log against what happened.


def test_the_firms_log_holds_the_whole_day():
    assert log_problems(EVENTS, LOG) == []


def test_the_pilots_log_misses_the_change_and_every_enquiry_exported():
    assert log_problems(EVENTS, load("log-pilot.json")["entries"]) == [
        "The change of ENQ-2027-0142 by the person with object id 11111111-1111-4111-8111-111111111111 at "
        "2027-02-15T09:05:40Z is not in the audit log.",
        f"The export of ENQ-2027-0150 by the person with object id {WHO} at 2027-02-15T16:45:27Z is not in the audit "
        "log.",
        f"The export of ENQ-2027-0151 by the person with object id {WHO} at 2027-02-15T16:45:27Z is not in the audit "
        "log.",
        f"The export of ENQ-2027-0153 by the person with object id {WHO} at 2027-02-15T16:45:27Z is not in the audit "
        "log.",
    ]


def test_an_entry_for_another_person_or_time_does_not_count():
    log = built(event(who="someone-else"), event(at="2027-02-15T09:00:01Z"))
    assert len(log_problems([event()], log)) == 1


def test_an_edited_entry_breaks_the_chain():
    edited = copy.deepcopy(LOG)
    edited[1]["who"] = "nobody"
    assert log_problems([], edited) == ["The audit log's chain breaks at entry 2; someone has changed it."]


def test_a_removed_entry_breaks_the_chain():
    assert broken_at(LOG[:2] + LOG[3:]) == 3
    assert broken_at(LOG[1:]) == 1
