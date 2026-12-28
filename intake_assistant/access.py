"""Step 7.4: secrets, sign-in and roles. Modules 3 and 4 for the intake assistant: the model key read from the
secret store at start-up, or no start at all; and who may read which enquiry, from the groups in a signed-in
person's token: intake officers every new enquiry, a fee-earner only their own team's.

Everything here reads files in `intake_assistant/data/access`: the secret store's recorded answers, the claims of
signed-in people and the enquiries. No cloud, no identity provider and no network. Run it with `python -m
intake_assistant.access`.
"""

import json
from pathlib import Path
from typing import Any

HERE = Path(__file__).parent / "data" / "access"

# The model key's name in the secret store (step 3.1).
MODEL_KEY = "acme-law/intake/model-key"
# The firm's groups in Entra ID by object id, as step 4.2 names them, and the two roles of this step.
INTAKE_OFFICERS = "3c1e7a52-0b6d-4f0e-9a41-5d2b8c7e1f01"
FEE_EARNERS = "8a4f2d19-6e3b-4c7a-b250-1f9e0d3c6a02"
# The firm's practice teams, each a group of its own: a fee-earner is in one or more.
TEAMS = {
    "5d6e7f80-1a2b-4c3d-8e4f-5a6b7c8d9e10": "property",
    "6e7f8091-2b3c-4d4e-9f50-6b7c8d9e0f21": "employment",
    "7f8091a2-3c4d-4e5f-a061-7c8d9e0f1a32": "private client",
}


class MissingSecret(Exception):
    """A secret the service needs is not in the store: it does not start."""


def load(name: str) -> dict[str, Any]:
    """A JSON file from this module's data folder."""
    data: dict[str, Any] = json.loads((HERE / name).read_text(encoding="utf-8"))
    return data


def model_key(answers: list[dict[str, Any]], name: str = MODEL_KEY) -> str:
    """The current value of the secret called `name`: the SecretString of the answer with that Name whose
    VersionStages hold "AWSCURRENT" (during a rotation the old value is "AWSPREVIOUS", step 3.2). None, or an empty
    value, raises MissingSecret("<name> is not in the secret store; the service does not start.")."""
    for answer in answers:
        if answer.get("Name") == name and "AWSCURRENT" in (answer.get("VersionStages") or []):
            if answer.get("SecretString"):
                return str(answer["SecretString"])
    raise MissingSecret(f"{name} is not in the secret store; the service does not start.")


def access(claims: dict[str, Any]) -> tuple[bool, frozenset[str]]:
    """What a signed-in person may read, from their token's `groups` (a list of object ids; anything else is no
    groups): (whether they are an intake officer, the teams they are a fee-earner in). A team counts only together
    with FEE_EARNERS: a person in a team's group who is not a fee-earner has no team here."""
    groups = claims.get("groups")
    ids = set(groups) if isinstance(groups, list) else set()
    teams = frozenset(TEAMS[group] for group in ids if group in TEAMS) if FEE_EARNERS in ids else frozenset()
    return INTAKE_OFFICERS in ids, teams


def can_read(claims: dict[str, Any], enquiry: dict[str, Any]) -> bool:
    """Whether a signed-in person may read an enquiry: an intake officer reads every enquiry whose status is "new"; a
    fee-earner reads an enquiry assigned to one of their teams (its "team"). Nobody else reads one."""
    officer, teams = access(claims)
    if officer and enquiry.get("status") == "new":
        return True
    return enquiry.get("team") in teams


def demo() -> None:
    """The start-up, and who may read each enquiry."""
    key = model_key(load("store.json")["answers"])
    print(f"Model key read from the store ({len(key)} characters; never printed).")
    people, enquiries = load("people.json")["people"], load("enquiries.json")["enquiries"]
    for enquiry in enquiries:
        readers = [who for who, claims in people.items() if can_read(claims, enquiry)]
        print(f"{enquiry['id']} ({enquiry['status']}): {', '.join(readers) or 'nobody'}")


if __name__ == "__main__":
    demo()
