"""Step 7.3: the image and the pipeline. Modules 1 and 2 for the intake assistant: every stage of its image pinned by
digest and run as a numbered user, and a pipeline in which nothing deploys before the tests and the scan, only the
deploy jobs can ask for a cloud token, and every action is pinned.

Everything here reads files in `intake_assistant/data/image`: two Dockerfiles and two workflows, read as text and with
pyyaml. No Docker, no GitHub and no network. Run it with `python -m intake_assistant.image`.
"""

import re
from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]

HERE = Path(__file__).parent / "data" / "image"

# An image's exact digest, and an action's full commit SHA: 64 and 40 lower-case hex digits.
DIGEST = re.compile(r"@sha256:[0-9a-f]{64}$")
COMMIT = re.compile(r"@[0-9a-f]{40}$")
# The jobs every deploy must wait for, directly or through others: the tests, and the image's scan.
BEFORE_DEPLOY = ("test", "scan")


def read(name: str) -> str:
    """A file from this module's data folder, as text."""
    return (HERE / name).read_text(encoding="utf-8")


def read_workflow(text: str) -> dict[str, Any]:
    """A workflow read with pyyaml. YAML 1.1 reads the key `on` as True; it is put back under "on"."""
    workflow: dict[Any, Any] = yaml.safe_load(text) or {}
    if True in workflow:
        workflow["on"] = workflow.pop(True)
    return workflow


def image_problems(dockerfile: str) -> list[str]:
    """What the firm's IT team refuses in a Dockerfile, read a line at a time (no continued lines; comments and blank
    lines skipped; keywords in any case). In this order:
    - each FROM whose image does not end with @sha256: and 64 lower-case hex digits (DIGEST), in order: "FROM <image>
      is not pinned by digest." (the image is the word after FROM; a flag such as --platform comes before it)
    - no USER after the last FROM, or one whose user (before any ":<group>") is not a number other than 0: "The
      final stage does not run as a numbered user; add USER with a number other than 0." (root is 0, and a name
      such as `intake` cannot be checked by a platform that asks for a user that is not root)"""
    problems = []
    user: str | None = None
    for line in dockerfile.splitlines():
        words = line.split()
        if not words or words[0].startswith("#"):
            continue
        keyword = words[0].upper()
        if keyword == "FROM":
            image = next(word for word in words[1:] if not word.startswith("--"))
            if not DIGEST.search(image):
                problems.append(f"FROM {image} is not pinned by digest.")
            user = None
        elif keyword == "USER" and len(words) > 1:
            user = words[1]
    uid = (user or "").split(":")[0]
    if not uid.isdigit() or int(uid) == 0:
        problems.append("The final stage does not run as a numbered user; add USER with a number other than 0.")
    return problems


def upstream(jobs: dict[str, Any], job: str) -> set[str]:
    """Every job that `job` waits for, directly or through others (its `needs`, a name or a list). A loop of needs
    ends, and `job` itself is never in the answer."""
    found: set[str] = set()
    waiting = [job]
    while waiting:
        needs = jobs.get(waiting.pop(), {}).get("needs") or []
        for name in [needs] if isinstance(needs, str) else needs:
            if name not in found and name != job:
                found.add(name)
                waiting.append(name)
    return found


def can_ask_for_token(permissions: Any) -> bool:
    """True when a workflow's or a job's `permissions` give `id-token: write`: as a key, or as GitHub's shorthand
    `write-all`, which gives every permission write access. Missing, `read-all` or `{}` give no token."""
    if permissions == "write-all":
        return True
    return isinstance(permissions, dict) and permissions.get("id-token") == "write"


def pipeline_problems(workflow: dict[str, Any]) -> list[str]:
    """What is wrong with the pipeline. In this order:
    - `id-token: write` in the workflow's top-level permissions (`can_ask_for_token`): "Every job can ask for a cloud
      token; give id-token: write only to the deploy jobs."
    - then, for each job in order:
      - a deploy job (one with an `environment`) that does not wait for one of BEFORE_DEPLOY (upstream), for each in
        that order: "<job> can run before <test or scan>."
      - a job that is not a deploy job whose permissions give `id-token: write` (`can_ask_for_token`): "<job> can ask
        for a cloud token but does not deploy."
      - each step's `uses` that is not pinned by a full commit SHA (COMMIT; a local action, "./...", is fine):
        "<job> uses <action> without pinning it by commit."
    """
    jobs = workflow.get("jobs") or {}
    problems = []
    if can_ask_for_token(workflow.get("permissions")):
        problems.append("Every job can ask for a cloud token; give id-token: write only to the deploy jobs.")
    for name, job in jobs.items():
        before = upstream(jobs, name)
        deploys = "environment" in job
        if deploys:
            problems += [f"{name} can run before {needed}." for needed in BEFORE_DEPLOY if needed not in before]
        elif can_ask_for_token(job.get("permissions")):
            problems.append(f"{name} can ask for a cloud token but does not deploy.")
        for step in job.get("steps") or []:
            action = step.get("uses")
            if action and not action.startswith("./") and not COMMIT.search(action):
                problems.append(f"{name} uses {action} without pinning it by commit.")
    return problems


def demo() -> None:
    """The intake assistant's image and pipeline, and the pilot's."""
    for dockerfile, workflow in (("Dockerfile", "ci.yml"), ("Dockerfile-pilot", "ci-pilot.yml")):
        print(f"{dockerfile} and {workflow}:")
        found = image_problems(read(dockerfile)) + pipeline_problems(read_workflow(read(workflow)))
        for line in found or ["The IT team can accept the image, and nothing deploys before the tests and the scan."]:
            print(" ", line)


if __name__ == "__main__":
    demo()
