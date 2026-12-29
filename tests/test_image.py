"""Tests for step 7.3. The given Dockerfiles and workflows, and ones written here: no Docker, no GitHub and no
network."""

import pytest

from intake_assistant.image import image_problems, pipeline_problems, read, read_workflow, upstream

PIN = "sha256:" + "4f" * 32
SHA = "3d3c42e5aac5ba805825da76410c181273ba90b1"
ROOT = "The final stage does not run as a numbered user; add USER with a number other than 0."


def job(needs=(), environment=None, permissions=None, uses=()):
    found = {"runs-on": "ubuntu-24.04", "needs": list(needs), "steps": [{"uses": action} for action in uses]}
    if environment:
        found["environment"] = environment
    if permissions:
        found["permissions"] = permissions
    return found


def workflow(**jobs):
    return {"on": {"push": {}}, "permissions": {"contents": "read"}, "jobs": jobs}


GOOD = {"test": job(), "build": job(["test"]), "scan": job(["build"])}


# image_problems: the image the IT team accepts.


def test_the_intake_image_passes_and_the_pilots_does_not():
    assert image_problems(read("Dockerfile")) == []
    assert image_problems(read("Dockerfile-pilot")) == ["FROM python:latest is not pinned by digest.", ROOT]


def test_every_stage_is_pinned_by_a_whole_digest():
    text = f"FROM python:3.12@{PIN} AS build\nfrom --platform=linux/amd64 python:3.12@sha256:4f4f\nUSER 10001\n"
    assert image_problems(text) == ["FROM python:3.12@sha256:4f4f is not pinned by digest."]
    assert image_problems(f"FROM python:3.12@{PIN.upper().replace('SHA256', 'sha256')}\nUSER 1\n") != []


@pytest.mark.parametrize("user", ["0", "root", "0:0", "intake", ""])
def test_the_final_stage_needs_a_numbered_user_that_is_not_root(user):
    text = f"FROM python@{PIN}\n" + (f"USER {user}\n" if user else "")
    assert image_problems(text) == [ROOT]


def test_a_user_counts_only_in_the_final_stage():
    assert image_problems(f"FROM a@{PIN}\nUSER 10001\nFROM b@{PIN}\n") == [ROOT]
    assert image_problems(f"FROM a@{PIN}\n# USER 0\nuser 10001:10001\n") == []


# upstream: what a job waits for.


def test_a_job_waits_through_others_and_a_loop_ends():
    jobs = {"a": job(), "b": job(["a"]), "c": {"needs": "b"}, "x": job(["y"]), "y": job(["x"])}
    assert upstream(jobs, "c") == {"a", "b"}
    assert upstream(jobs, "x") == {"y"}
    assert upstream(jobs, "a") == set()


class CountedJobs(dict):
    """A jobs mapping that counts how often a job is looked up, and fails after LIMIT lookups. Without it, an
    `upstream` that keeps no record of the jobs it has already seen would go round a loop for ever, and the test run
    would never end instead of failing. Three jobs need far fewer than 100 lookups."""

    LIMIT = 100

    def __init__(self, jobs):
        super().__init__(jobs)
        self.lookups = 0

    def get(self, name, default=None):
        self.lookups += 1
        assert self.lookups <= self.LIMIT, f"upstream looked up a job {self.LIMIT} times: it is going round a loop."
        return super().get(name, default)

    def __getitem__(self, name):
        self.get(name)
        return super().__getitem__(name)


def test_a_loop_of_needs_that_does_not_pass_through_the_job_ends():
    jobs = CountedJobs({"deploy": job(["b"]), "b": job(["c"]), "c": job(["b"])})
    assert upstream(jobs, "deploy") == {"b", "c"}


# pipeline_problems: nothing deploys before the tests and the scan.


def test_the_intake_pipeline_passes():
    assert pipeline_problems(read_workflow(read("ci.yml"))) == []


def test_the_pilots_pipeline_is_refused():
    assert pipeline_problems(read_workflow(read("ci-pilot.yml"))) == [
        "Every job can ask for a cloud token; give id-token: write only to the deploy jobs.",
        "build uses actions/checkout@v4 without pinning it by commit.",
        "scan uses aquasecurity/trivy-action@0.28.0 without pinning it by commit.",
        "deploy can run before test.",
        "deploy can run before scan.",
    ]


def test_a_deploy_that_waits_for_the_build_only_can_run_before_the_scan():
    found = pipeline_problems(workflow(**GOOD, deploy=job(["build", "test"], environment="production")))
    assert found == ["deploy can run before scan."]


def test_a_deploy_that_waits_through_staging_passes():
    jobs = {**GOOD, "staging": job(["scan"], environment="staging"), "production": job(["staging"], "production")}
    assert pipeline_problems(workflow(**jobs)) == []


def test_only_a_deploy_job_may_ask_for_a_cloud_token():
    token = {"contents": "read", "id-token": "write"}
    jobs = {**GOOD, "report": job(["scan"], permissions=token), "deploy": job(["scan"], "staging", permissions=token)}
    assert pipeline_problems(workflow(**jobs)) == ["report can ask for a cloud token but does not deploy."]


def test_every_action_is_pinned_by_a_full_commit():
    uses = [
        f"actions/checkout@{SHA}",
        "./.github/actions/gate",
        "actions/checkout@v7.0.1",
        f"actions/checkout@{SHA[:12]}",
    ]
    assert pipeline_problems(workflow(test=job(uses=uses))) == [
        "test uses actions/checkout@v7.0.1 without pinning it by commit.",
        f"test uses actions/checkout@{SHA[:12]} without pinning it by commit.",
    ]
