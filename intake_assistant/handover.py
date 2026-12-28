"""Step 7.8: handover. The intake assistant handed to the firm's IT provider: every gh workflow run command in the
runbook still in step with the pipeline's inputs, and a checklist that is closed only when the restore drill met the
firm's targets, the firm owns everything and someone at the firm has run every entry.

Everything here reads files in `intake_assistant/data/handover`: the pipeline's workflows (with pyyaml), two runbooks
and two handover lists. No GitHub, no cloud and no network. Run it with `python -m intake_assistant.handover`.
"""

import json
import re
import shlex
from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]

HERE = Path(__file__).parent / "data" / "handover"

WORKFLOWS = ("deploy.yml", "rollback.yml", "restore.yml")
# The flags of `gh workflow run` that give a workflow an input, as key=value (step 6.4).
FIELD_FLAGS = frozenset({"-f", "--raw-field", "-F", "--field"})
# The firm's targets for a restore, in minutes (step 6.5): back within 2 hours, and at most 15 minutes of data lost.
RTO_MINUTES = 120
RPO_MINUTES = 15
# Every address at the firm ends with this.
FIRM = "@acme-law.example"


class WorkflowLoader(yaml.SafeLoader):  # type: ignore[misc]
    """pyyaml's safe loader with YAML 1.2's booleans, as GitHub reads a workflow (step 6.4)."""


WorkflowLoader.yaml_implicit_resolvers = {
    first: [(tag, pattern) for tag, pattern in resolvers if tag != "tag:yaml.org,2002:bool"]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
WorkflowLoader.add_implicit_resolver(
    "tag:yaml.org,2002:bool", re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"), list("tTfF")
)


def load(name: str) -> dict[str, Any]:
    """A JSON file from this module's data folder."""
    data: dict[str, Any] = json.loads((HERE / name).read_text(encoding="utf-8"))
    return data


def pipeline() -> dict[str, dict[str, bool]]:
    """Each workflow's inputs when it is started by hand, by file name: {input: required}."""
    found = {}
    for name in WORKFLOWS:
        workflow = yaml.load((HERE / name).read_text(encoding="utf-8"), Loader=WorkflowLoader) or {}
        inputs = ((workflow.get("on") or {}).get("workflow_dispatch") or {}).get("inputs") or {}
        found[name] = {key: (settings or {}).get("required") is True for key, settings in inputs.items()}
    return found


def is_firms(email: str) -> bool:
    """True when an address belongs to someone at the firm (step 6.5)."""
    return email.lower().endswith(FIRM) and len(email) > len(FIRM)


def fields(words: list[str]) -> list[str]:
    """The input keys a `gh workflow run` command gives, in its order: each key=value after a flag in FIELD_FLAGS,
    written as the next word (`-f digest=x`) or joined to the flag by "=" (`--field=digest=x`), as gh reads both. A
    field with no "=" gives no input."""
    keys = []
    for number, word in enumerate(words):
        if word in FIELD_FLAGS:
            value = words[number + 1] if number + 1 < len(words) else ""
        else:
            flag, joined, value = word.partition("=")
            if not (joined and flag in FIELD_FLAGS):
                continue
        if "=" in value:
            keys.append(value.partition("=")[0])
    return keys


def out_of_step(runbook: dict[str, Any], workflows: dict[str, dict[str, bool]]) -> list[str]:
    """Where the runbook no longer matches the pipeline, for each entry in order whose command is
    `gh workflow run <file> ...` (split by shlex; other commands are not the pipeline's):
    - a file not in `workflows`: "<task>: the pipeline has no workflow <file>."
    - otherwise each input given (`fields`) that the workflow does not have, in the command's order: "<task>: <file>
      has no input <key>."; then each required input not given, in the workflow's order: "<task>: <file> needs <key>,
      and the runbook does not give it." """
    problems = []
    for entry in runbook["entries"]:
        task, words = entry["task"], shlex.split(entry["command"])
        if words[:3] != ["gh", "workflow", "run"] or len(words) < 4:
            continue
        name = words[3]
        if name not in workflows:
            problems.append(f"{task}: the pipeline has no workflow {name}.")
            continue
        inputs = workflows[name]
        given = fields(words[4:])
        problems += [f"{task}: {name} has no input {key}." for key in given if key not in inputs]
        problems += [
            f"{task}: {name} needs {key}, and the runbook does not give it."
            for key, required in inputs.items()
            if required and key not in given
        ]
    return problems


def open_items(handover: dict[str, Any], runbook: dict[str, Any], workflows: dict[str, dict[str, bool]]) -> list[str]:
    """The handover checklist's open items, in this order; empty means the firm can sign it off:
    - the drill: "The restore drill took <n> minutes, over the 120 the firm allows." when down_minutes is more than
      RTO_MINUTES; "The restore drill lost <n> minutes of data, over the 15 the firm allows." when lost_minutes is
      more than RPO_MINUTES;
    - each of handover["owners"] (thing to owner), in order, not the firm's: "<thing> is owned by <owner>."
    - each runbook entry, in order, not run by someone at the firm (handover["tried"], task to who ran it): "Nobody
      at the firm has run '<task>'."
    - each of out_of_step's lines."""
    drill = handover["drill"]
    items = []
    if drill["down_minutes"] > RTO_MINUTES:
        items.append(f"The restore drill took {drill['down_minutes']} minutes, over the 120 the firm allows.")
    if drill["lost_minutes"] > RPO_MINUTES:
        items.append(f"The restore drill lost {drill['lost_minutes']} minutes of data, over the 15 the firm allows.")
    items += [f"{thing} is owned by {owner}." for thing, owner in handover["owners"].items() if not is_firms(owner)]
    tried = handover["tried"]
    items += [
        f"Nobody at the firm has run '{entry['task']}'."
        for entry in runbook["entries"]
        if not is_firms(tried.get(entry["task"], ""))
    ]
    return items + out_of_step(runbook, workflows)


def demo() -> None:
    """The handover as it stands, and as it was first proposed with the old runbook."""
    workflows = pipeline()
    for handover, runbook in (("handover.json", "runbook.json"), ("handover-pilot.json", "runbook-old.json")):
        print(f"{handover} with {runbook}:")
        for line in open_items(load(handover), load(runbook), workflows) or ["Nothing is open: the firm can sign off."]:
            print(" ", line)


if __name__ == "__main__":
    demo()
