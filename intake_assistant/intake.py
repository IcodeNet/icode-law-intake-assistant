"""Step 7.2: the intake service. The model's recorded reply for an enquiry, read into the intake form with Pydantic;
every party's name kept exactly as the client wrote it, every date backed by the client's own words or left missing,
and the names to check for conflicts listed, never decided.

Everything here reads one file in `intake_assistant/data/intake`: invented enquiries with the model's recorded replies.
No model, no API key and no network. Run it with `python -m intake_assistant.intake`.
"""

import json
import re
from datetime import date
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

HERE = Path(__file__).parent / "data" / "intake"

# What the form says about the decision, whatever the model replied: a person decides.
DECISION = "for a fee-earner to decide, after the conflict check in the firm's own system"


class Party(BaseModel):
    """One person or company in the enquiry, by name as written, with their side. Given. A name that is empty or only
    spaces, tabs or line breaks does not fit the form: it would pass any check of the enquiry's text and leave a blank
    line in the conflict check. Any other name is kept exactly as it is."""

    model_config = ConfigDict(extra="forbid")

    name: str
    role: Literal["client", "other side", "other"]

    @field_validator("name")
    @classmethod
    def not_blank(cls, name: str) -> str:
        if not name.strip():
            raise ValueError("a party's name is blank")
        return name


class KeyDate(BaseModel):
    """A date that matters: what it is, the date if the enquiry gives one, and the enquiry's own words for it. Given.
    A `what` that is empty or only spaces, tabs or line breaks does not fit the form: the date would appear in it with
    no label."""

    model_config = ConfigDict(extra="forbid")

    what: str
    date: date | None
    quote: str | None

    @field_validator("what")
    @classmethod
    def labelled(cls, what: str) -> str:
        if not what.strip():
            raise ValueError("a key date has no label")
        return what


class Extraction(BaseModel):
    """The form the model fills in, as course 2's structured output asks for it. Given. Two key dates with the same
    `what` do not fit the form: the form keeps one date for each, so one of them would be lost without a word."""

    model_config = ConfigDict(extra="forbid")

    parties: list[Party]
    matter_type: Literal[
        "commercial property", "residential property", "employment", "family", "wills and probate", "other"
    ]
    urgency: Literal["urgent", "normal", "unclear"]
    key_dates: list[KeyDate]

    @field_validator("key_dates")
    @classmethod
    def one_date_for_each(cls, key_dates: list[KeyDate]) -> list[KeyDate]:
        labels = [item.what for item in key_dates]
        if len(labels) != len(set(labels)):
            raise ValueError("two key dates have the same what")
        return key_dates


def load(name: str = "recorded.json") -> dict[str, Any]:
    """A JSON file from this module's data folder."""
    data: dict[str, Any] = json.loads((HERE / name).read_text(encoding="utf-8"))
    return data


def written(day: date) -> set[str]:
    """The ways the firm's enquiries write a date: "12 February 2027", "2027-02-12" and "12/02/2027"."""
    return {f"{day.day} {day:%B %Y}", day.isoformat(), f"{day:%d/%m/%Y}"}


def appears(name: str, text: str) -> bool:
    """True when `name` is in `text` exactly, as a whole: not as the start of a longer word ("O'Neil" is not in
    "O'Neill")."""
    return re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text) is not None


def holds(quote: str, day: date) -> bool:
    """True when `quote` holds `day` in one of its `written` forms, as a whole: not inside a longer date or number
    ("2 February 2027" is not in "12 February 2027")."""
    return any(re.search(rf"(?<!\w){re.escape(form)}(?!\w)", quote) for form in written(day))


def grounding_problems(text: str, extraction: Extraction) -> list[str]:
    """Where the extraction says more than the enquiry does, in this order. Empty means nothing.
    - each party whose name does not appear in the enquiry's text (`appears`: exactly, character for character, and
      whole): "<name> is not written in the enquiry; keep each name exactly as the client wrote it."
    - each key date with a date that is not backed by the enquiry: its quote is missing or not in the text exactly,
      or the quote does not hold the date in one of its `written` forms, whole (`holds`; so "last month" backs no
      date): "The date for <what> is not in the enquiry's own words; leave it missing rather than guess."
    A key date with no date is not a problem here: intake_form lists it as missing."""
    problems = [
        f"{party.name} is not written in the enquiry; keep each name exactly as the client wrote it."
        for party in extraction.parties
        if not appears(party.name, text)
    ]
    problems += [
        f"The date for {item.what} is not in the enquiry's own words; leave it missing rather than guess."
        for item in extraction.key_dates
        if item.date is not None and not (item.quote and item.quote in text and holds(item.quote, item.date))
    ]
    return problems


def intake_form(enquiry_id: str, extraction: Extraction) -> dict[str, Any]:
    """The intake form for a person to read, with these keys in this order:
    - "enquiry": the id;
    - "clients" and "other side": the names of the parties with that role, in order;
    - "matter type" and "urgency": as extracted;
    - "key dates": {what: the date as YYYY-MM-DD} for each key date that has one, in order;
    - "missing": what the form does not know, in this order: "a client" when no party is a client, "the urgency"
      when it is "unclear", then each key date with no date, by its `what`;
    - "check for conflicts": every party's name, in order, each once;
    - "decision": DECISION."""
    names = [party.name for party in extraction.parties]
    missing = ["a client"] if not any(party.role == "client" for party in extraction.parties) else []
    missing += ["the urgency"] if extraction.urgency == "unclear" else []
    missing += [item.what for item in extraction.key_dates if item.date is None]
    return {
        "enquiry": enquiry_id,
        "clients": [party.name for party in extraction.parties if party.role == "client"],
        "other side": [party.name for party in extraction.parties if party.role == "other side"],
        "matter type": extraction.matter_type,
        "urgency": extraction.urgency,
        "key dates": {item.what: item.date.isoformat() for item in extraction.key_dates if item.date is not None},
        "missing": missing,
        "check for conflicts": list(dict.fromkeys(names)),
        "decision": DECISION,
    }


def extract(enquiry: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
    """One recorded enquiry ({"id", "text", "reply"}) through the service: (the form, the problems).
    - a reply that does not fit Extraction (pydantic's ValidationError, or JSON it cannot read): (None, ["The model's
      reply for <id> does not fit the form; send it to a person."]);
    - a reply with grounding_problems: (None, those problems): a form that says more than the enquiry is not shown;
    - otherwise: (intake_form, [])."""
    try:
        extraction = Extraction.model_validate_json(enquiry["reply"])
    except ValidationError:
        return None, [f"The model's reply for {enquiry['id']} does not fit the form; send it to a person."]
    problems = grounding_problems(enquiry["text"], extraction)
    if problems:
        return None, problems
    return intake_form(enquiry["id"], extraction), []


def demo() -> None:
    """Each recorded enquiry, and what the service makes of it."""
    for enquiry in load()["enquiries"]:
        form, problems = extract(enquiry)
        print(f"{enquiry['id']}:")
        for line in problems or [json.dumps(form, indent=2, ensure_ascii=False)]:
            print(" ", line)


if __name__ == "__main__":
    demo()
