"""Step 7.5: the audit log. Module 4's chained log for the intake assistant: every view, export and change of an
enquiry recorded, one entry per enquiry, each holding the hash of the one before; and a check of a day's log against
the service's own record of what was asked, so an export left out of the log is found.

Everything here reads files in `intake_assistant/data/audit`: a day of the service's requests and two audit logs. No
database, no cloud and no network. Run it with `python -m intake_assistant.audit`.
"""

import hashlib
import json
from pathlib import Path
from typing import Any

HERE = Path(__file__).parent / "data" / "audit"

# The "previous hash" of the first entry: 64 zeros, the length of a SHA-256 hash in hexadecimal (step 4.5).
GENESIS = "0" * 64
# The actions on an enquiry that the brief says the log holds.
AUDITED = ("view", "export", "change")
# What an entry's hash covers, in this order.
FIELDS = ("position", "at", "who", "action", "enquiry")


def load(name: str) -> Any:
    """A JSON file from this module's data folder."""
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def entry_hash(fields: dict[str, Any], prev: str) -> str:
    """SHA-256, in lower-case hexadecimal, of the canonical JSON of `fields` with "prev": prev added: keys sorted, no
    spaces, text kept as it is, encoded as UTF-8 (step 4.5)."""
    text = json.dumps({**fields, "prev": prev}, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def broken_at(log: list[dict[str, Any]]) -> int | None:
    """The position of the first entry that does not follow from the one before (its position, its `prev` or its
    `hash` is not what the chain says), or None when the whole chain holds."""
    prev = GENESIS
    for number, entry in enumerate(log, start=1):
        fields = {name: entry.get(name) for name in FIELDS}
        if (
            entry.get("position") != number
            or entry.get("prev") != prev
            or entry.get("hash") != entry_hash(fields, prev)
        ):
            return number
        prev = entry["hash"]
    return None


def entries_for(event: dict[str, Any]) -> list[dict[str, Any]]:
    """The entries one of the service's requests must leave in the log: for an action in AUDITED, one entry
    {"at", "who", "action", "enquiry"} for each enquiry in the event's "enquiries", in order (an export of three
    enquiries is three entries); for any other action (a health check, a sign-in), none."""
    if event.get("action") not in AUDITED:
        return []
    return [
        {"at": event["at"], "who": event["who"], "action": event["action"], "enquiry": enquiry}
        for enquiry in event.get("enquiries") or []
    ]


def record(log: list[dict[str, Any]], entry: dict[str, Any]) -> dict[str, Any]:
    """Add one entry ({"at", "who", "action", "enquiry"}) to the end of `log`, chained, and give it: with "position"
    (counting from 1), "prev" (the last entry's hash, or GENESIS) and "hash" (entry_hash of FIELDS and prev), keys
    in the order of FIELDS then "prev" and "hash"."""
    prev = log[-1]["hash"] if log else GENESIS
    fields = {"position": len(log) + 1, **{name: entry[name] for name in FIELDS[1:]}}
    chained = {**fields, "prev": prev, "hash": entry_hash(fields, prev)}
    log.append(chained)
    return chained


def log_problems(events: list[dict[str, Any]], log: list[dict[str, Any]]) -> list[str]:
    """Why the day's log does not prove what happened. First, when the chain breaks (broken_at): "The audit log's
    chain breaks at entry <n>; someone has changed it." Then each entry that the events call for (entries_for, in the
    events' order) with no entry in the log holding the same "at", "who", "action" and "enquiry": "The <action> of
    <enquiry> by the person with object id <who> at <at> is not in the audit log." """
    problems = []
    broken = broken_at(log)
    if broken is not None:
        problems.append(f"The audit log's chain breaks at entry {broken}; someone has changed it.")
    logged = [tuple(entry.get(name) for name in FIELDS[1:]) for entry in log]
    for event in events:
        for needed in entries_for(event):
            if tuple(needed[name] for name in FIELDS[1:]) not in logged:
                problems.append(
                    f"The {needed['action']} of {needed['enquiry']} by the person with object id {needed['who']} at "
                    f"{needed['at']} is not in the audit log."
                )
    return problems


def demo() -> None:
    """The day's requests against the firm's audit log, and against the pilot's."""
    events = load("events.json")["events"]
    for name in ("log.json", "log-pilot.json"):
        print(f"{name}:")
        for line in log_problems(events, load(name)["entries"]) or ["Every view, export and change is in the log."]:
            print(" ", line)


if __name__ == "__main__":
    demo()
