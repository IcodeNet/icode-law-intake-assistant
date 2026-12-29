# Law firm client intake assistant

An [iCode.net](https://icode.net) portfolio project for **law firms**.

**The goal:** read a would-be client's enquiry into an intake form that a fee-earner (the solicitor or paralegal who does the client's work) can trust, and show, before anything is released, that the service keeps client data in the UK, lets each member of staff read only what they should, records who saw what, stays within its budget and can be run by the firm without the engineer who built it.

**What it builds:** two things. First, the intake core: the model's reply for an enquiry is read strictly into a form with the parties, the kind of matter, the key dates and how urgent it is. Every name must be written in the enquiry exactly as the client wrote it, every date must be backed by the client's own words or listed as missing, and the names to check for conflicts of interest are listed for a person, never decided. Second, the release checks around it, one per concern, each reading the firm's own files: the data map, the container image's recipe (its Dockerfile) and the pipeline, who may read which enquiry, the audit log, the cloud plan, the budgets, and the handover runbook and checklist. Each check answers with a plain list of what is wrong; an empty list means that part can go ahead.

**Why:** a law firm cannot send client data to a service it does not control, and an assistant that tidies a name or guesses a date breaks the conflict check that protects the firm. A pilot on an engineer's laptop, with a key in a file and a model in whichever region was the default, is no use to the firm. This project is what a pilot needs to become a service the firm runs in its own cloud account, under its own rules.

The firm is Acme Law, an invented firm of solicitors, and its IT provider, Midlands IT, is invented too. Every client, enquiry, name, address, key, account, host and reply in this repository is made up. Hosts end in `.example`, which never resolves, and the AWS account id `000000000000` is a placeholder.

## The course that builds it

This is the capstone of [course 7, Ship it in the customer's environment](https://github.com/IcodeNet/icode-course-fde-ship), in the forward deployed AI engineer track. Its Module 7 builds the assistant step by step, from [step 7.1, the brief and the data map](https://github.com/IcodeNet/icode-course-fde-ship/blob/main/course/exercises/70/README.md), to [step 7.8, handover](https://github.com/IcodeNet/icode-course-fde-ship/blob/main/course/exercises/77/README.md), and goes back over it in [step 7.9, the recap](https://github.com/IcodeNet/icode-course-fde-ship/blob/main/course/exercises/79/README.md). The code here is the course's reviewed solution to each step, put into one Python package that a business can install and run.

It goes with the Forward Deployed newsletter's edition 8, "Pilot to production" (Tuesday 26 January 2027). New to the newsletter? Begin with [its start-here article](https://lnkd.in/p/dPUnDqMV).

## What is in it

One module per step of Module 7. Each module stands alone, as its step built it, and reads its recorded data from its own folder in [`intake_assistant/data`](intake_assistant/data).

| Module | Course step | What it does |
|---|---|---|
| [`data_map.py`](intake_assistant/data_map.py) | [7.1 The brief and the data map](https://github.com/IcodeNet/icode-course-fde-ship/blob/main/course/exercises/70/README.md) | Checks the data map (where each piece of personal data in an enquiry goes) against the firm's brief: every item mapped, every flow in a UK region or the United Kingdom geography, with a purpose and a time it is kept |
| [`intake.py`](intake_assistant/intake.py) | [7.2 The intake service](https://github.com/IcodeNet/icode-course-fde-ship/blob/main/course/exercises/71/README.md) | Reads the model's recorded reply into the intake form with Pydantic (a library that checks data against a declared shape). A reply that does not fit, a name not written in the enquiry, or a date not in the client's own words goes to a person instead of the form |
| [`image.py`](intake_assistant/image.py) | [7.3 The image and the pipeline](https://github.com/IcodeNet/icode-course-fde-ship/blob/main/course/exercises/72/README.md) | Checks the Dockerfile (every base image pinned by its digest, the fingerprint of one exact build, and run as a numbered user that is not root) and the GitHub Actions pipeline (no deploy before the tests and the image's scan, cloud tokens only for the deploy jobs, every action pinned by its full commit SHA, the 40-character id of one commit) |
| [`access.py`](intake_assistant/access.py) | [7.4 Secrets, sign-in and roles](https://github.com/IcodeNet/icode-course-fde-ship/blob/main/course/exercises/73/README.md) | Reads the model key from the secret store's recorded answer at start-up, or refuses to start, and decides who may read an enquiry from the groups in a signed-in person's token: intake officers every new enquiry, a fee-earner only their own team's, nobody else |
| [`audit.py`](intake_assistant/audit.py) | [7.5 The audit log](https://github.com/IcodeNet/icode-course-fde-ship/blob/main/course/exercises/74/README.md) | Records every view, export and change of an enquiry as a chained entry (each holds a SHA-256 hash, a fingerprint, of the one before, so a changed entry breaks the chain) and checks a day's log against the service's own record of its requests |
| [`infrastructure.py`](intake_assistant/infrastructure.py) | [7.6 The infrastructure](https://github.com/IcodeNet/icode-course-fde-ship/blob/main/course/exercises/75/README.md) | Checks a recorded Terraform plan (the cloud resources Terraform is about to create, as JSON): every resource in a UK region, the model deployed so it processes prompts in the UK, nothing reachable from the internet, the service's way out limited to its three hosts, and a declined enquiry's documents deleted after 30 days |
| [`cost.py`](intake_assistant/cost.py) | [7.7 Cost and alerts](https://github.com/IcodeNet/icode-course-fde-ship/blob/main/course/exercises/76/README.md) | Checks each budget in the plan: at least the estimate with 20% to spare, rounded up to a whole unit, an alert that reaches an owner at the firm, and alerts on both actual and forecast spend |
| [`handover.py`](intake_assistant/handover.py) | [7.8 Handover](https://github.com/IcodeNet/icode-course-fde-ship/blob/main/course/exercises/77/README.md) | Checks every `gh workflow run` command in the runbook against the pipeline's inputs as they are now, and lists what stops the firm signing off: a restore drill over its targets, anything not owned by the firm, any runbook entry nobody at the firm has run |

The restore targets in `handover.py` are the firm's recovery time objective, the service back within 120 minutes, and its recovery point objective, at most 15 minutes of data lost; exactly on a target meets it. The group ids in `access.py` are invented object ids of groups in Entra ID, Microsoft's directory, where the firm's staff sign in. The UK regions are `eu-west-2` (AWS's London region) and `uksouth` and `ukwest` (Azure's UK South and UK West).

## Run it

You need Python 3.12 or later. Nothing calls a model, a cloud or the network: the model's replies, the secret store's answers, the Terraform plans and the workflows are recorded files, so there is no account, no key and no charge.

```sh
git clone https://github.com/IcodeNet/icode-law-intake-assistant.git
cd icode-law-intake-assistant
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

python -m intake_assistant.intake      # each recorded enquiry, and its form or why it goes to a person
python -m intake_assistant.handover    # the handover: nothing open; the first proposal: six open items
```

Every module in the table runs the same way, `python -m intake_assistant.<module>`, and shows the firm's files and, where the step has them, the pilot's files with every problem found.

## Test it

```sh
ruff check .           # lint: checks the code for common mistakes
ruff format --check .  # layout
pytest                 # 158 offline tests, on recorded data
```

The tests are the course's tests for each step of Module 7, with more in [`tests/test_edge_cases.py`](tests/test_edge_cases.py) for the changes below. Each course test catches a mistake the course plants on purpose, such as a tidied name passed off as the client's, a deploy that can run before the scan, a fee-earner reading another team's enquiry, or an export left out of the audit log. [CI](.github/workflows/ci.yml) (continuous integration: the checks GitHub runs on every change) runs the same three commands on Python 3.12 and 3.13, on pushes to main and on pull requests.

## What it does not cover

It is the intake core and the checks that decide whether the service may be released. It is kept small on purpose, so these limits are named here rather than built:

- **No model call and no web service.** The model is played by recorded replies. [Course 2, Calling frontier models in production](https://github.com/IcodeNet/icode-course-fde-models), makes the real call with structured output (the model's reply in a fixed shape that code can check), as [icode-hotel-guest-assistant](https://github.com/IcodeNet/icode-hotel-guest-assistant) does; [course 1, Production Python for AI engineers](https://github.com/IcodeNet/icode-course-fde-python), builds a FastAPI service (a web service in Python's FastAPI framework) around such a core, as [icode-hotel-ops-log](https://github.com/IcodeNet/icode-hotel-ops-log) does.
- **No deployment.** The checks read the Dockerfile, the workflows and the Terraform plan as text or JSON; they build, deploy and create nothing. Modules 1 to 6 of [course 7](https://github.com/IcodeNet/icode-course-fde-ship) show each part on its own.
- **Tokens are already checked.** `access.py` takes the claims of a token whose signature, issuer and audience were checked first, as [step 4.1](https://github.com/IcodeNet/icode-course-fde-ship/blob/main/course/exercises/40/README.md) does. A person whose token lists no groups reads nothing: access is closed by default.
- **The checks cannot see a steered choice.** An enquiry is untrusted text, and words in it can steer the model (prompt injection). The checks find only a name or a date that is not in the enquiry, so a name or a quoted date the attacker wrote there passes them. They cannot see a party the model left out, or a side, a matter type or an urgency the model was steered to choose. Every name the form holds still goes to the conflict list, whatever its side, and the fee-earner reads the enquiry itself before the conflict check, as [step 7.2](https://github.com/IcodeNet/icode-course-fde-ship/blob/main/course/exercises/71/README.md) says.
- **A date joined to a time is not read.** A date must stand whole in its quote, so an ISO date joined to a time by `T`, as in `2027-02-12T09:00`, does not back the date, and the reply goes to a person. Enquiries from a web form can write dates that way.
- **The Dockerfile is read a line at a time.** A line continued with `\` is not joined, `FROM scratch` and `FROM <an earlier stage>` are reported as not pinned, and a `FROM` line with no image, which Docker cannot build either, stops the check.
- **The pipeline check reads steps only.** A job that calls another workflow (a job-level `uses`) is not checked.
- **The audit log's chain cannot see its own end cut off.** Deleting the last entries leaves a chain that still holds. The check against the service's record of its requests finds what is missing, and in production the latest hash is kept outside the service, as [step 4.5](https://github.com/IcodeNet/icode-course-fde-ship/blob/main/course/exercises/48/README.md) does. Two identical requests in the same second need only one entry.
- **The plan checks know the resource types they name.** Any other kind of resource is checked for its region, and for nothing else until a rule is written for it.
- **Budget owners are matched exactly as written**, so `Priya.Shah@acme-law.example` is not `priya.shah@acme-law.example` and is reported as no owner: the safe side.
- **The runbook check reads `gh workflow run <file>` exactly.** A command with a flag such as `--repo` before the workflow file, or with the workflow's name instead of its file name, is reported as a workflow the pipeline does not have; a short flag joined to its field with no `=` (`-fdigest=x`) and inputs given with `--json` are not read; and a command with an unclosed quote stops the check.

## Use it for your own firm

1. Write your own brief and data map in the shape of [`data/data_map`](intake_assistant/data/data_map), and keep the map up to date with every change: it belongs in your records of processing (the UK GDPR's written list of what personal data you hold, why and where) and your data protection impact assessment (the UK GDPR's written check of the risks before personal data is processed).
2. Put your own groups in `access.py` (`INTAKE_OFFICERS`, `FEE_EARNERS` and `TEAMS`), and your own hosts and retention in `infrastructure.py` (`ALLOW` and `RETENTION_DAYS`).
3. Run the checks in your own pipeline on every change, against your own Dockerfile, workflows, Terraform plan (from `terraform show -json`) and runbook, so a problem fails the pull request that brings it in. `handover.pipeline` reads the workflows in its data folder; for your own, build the same dictionary of inputs from your `.github/workflows`.
4. Keep a person on every decision: the form lists the names for the conflict check in your own system, and a fee-earner decides whether to take the matter on.

Enquiries hold sensitive personal data. Before you send a real enquiry to a model, agree with your data protection officer where the text goes and for how long, as [step 7.1](https://github.com/IcodeNet/icode-course-fde-ship/blob/main/course/exercises/70/README.md) shows. If the firm counts on Microsoft's modified abuse monitoring (no copy of flagged prompts kept for human review), check the model first: Microsoft's [data, privacy and security page](https://learn.microsoft.com/azure/foundry/responsible-ai/openai/data-privacy) says it is not available for models first made available on or after 15 January 2027. Never put real client data in this repository.

## Changes since the course

A review of this repository found edge cases that the course's recorded data never reaches. This repository fixes them, and [`tests/test_edge_cases.py`](tests/test_edge_cases.py) holds a test for each:

- **A party with a blank name, or a key date with a blank label, does not fit the form** (`intake.py`). In the course's solution an empty name passes the check that every name is written in the enquiry, because an empty string is found anywhere, and so does a name that is only a line break, because the enquiry has line breaks; either leaves a blank line among the names for the conflict check. Here a name that is empty or only spaces, tabs or line breaks sends the reply to a person, and so does a key date whose label (`what`) is blank, which would show its date with no name for it. Every other name is kept exactly as written.
- **Two key dates with the same label do not fit the form** (`intake.py`). The form keeps one date for each label (`what`), so in the course's solution the second date with a label silently replaces the first. Here the reply goes to a person.
- **A date must be written whole in its quote** (`intake.py`). In the course's solution "2 February 2027" backs a guessed 2 February because it is inside "before 12 February 2027". Here a new function, `holds`, finds each written form of the date only as a whole, not inside a longer date or number.
- **`permissions: write-all` counts as giving a cloud token** (`image.py`). GitHub accepts `write-all` as shorthand for every permission at write, `id-token` included. The course's solution stops with an error on it, and on `read-all` too, at the top of a workflow or on a job; here it is reported as `id-token: write` is, through a new function, `can_ask_for_token`.
- **A field joined to its flag by `=` gives its input** (`handover.py`). `gh workflow run` reads `--field=digest=x` and `-f=digest=x` as well as `-f digest=x`. The course's solution reads only the last form, so a runbook written another way is reported as missing its inputs. A new function, `fields`, reads all three.
- **The database must say it is private** (`infrastructure.py`). The course's solution reports an `aws_db_instance` only when `publicly_accessible` is `true`, so one that leaves it out, or whose value Terraform knows only after the plan is applied (its `after_unknown`), passes. Here anything but an explicit `false` is reported, and a value known only after apply is reported on its own line.
- **The 30-day rule must cover the declined documents** (`infrastructure.py`). The course's solution accepts any enabled lifecycle rule (the bucket's rule for deleting files) that expires after 30 days, whatever files it applies to. Here a new function, `covers_declined`, accepts a rule only when its prefix, given alone in a filter or as the rule's own older `prefix`, starts with `declined/` (the folder for a declined enquiry's documents, now the constant `DECLINED`). A rule with no filter, an empty prefix or a shorter one such as `decl` would also delete the documents of matters the firm took on, because the bucket holds every enquiry's documents; a rule filtered by tag or size covers only some of the declined ones. None of them counts. A prefix inside `declined/`, such as `declined/2027/`, counts, though it covers only part of the folder: a reviewer reads the prefix.
- **A budget needs an alert on actual spend as well as on forecast spend** (`cost.py`). In the course's solution a forecast alert to an owner is enough, although the step asks for both. Here a budget with no alert on actual spend is reported: "<address> has no alert on actual spend."

## Where it fits

It is project 1 in iCode's law firms portfolio, and the result of course 7 of the forward deployed AI engineer track. It is built from the earlier courses' parts:

- [Course 1, Production Python for AI engineers](https://github.com/IcodeNet/icode-course-fde-python): typed Pydantic models, tests and a handover note. Its capstone is [icode-hotel-ops-log](https://github.com/IcodeNet/icode-hotel-ops-log).
- [Course 2, Calling frontier models in production](https://github.com/IcodeNet/icode-course-fde-models): structured output and recorded replies. Its capstone is [icode-hotel-guest-assistant](https://github.com/IcodeNet/icode-hotel-guest-assistant).
- [Course 3, MCP servers and agent skills for customer systems](https://github.com/IcodeNet/icode-course-fde-agents): scopes and least privilege, behind `access.py`.
- [Course 5, Eval gates and production monitoring](https://github.com/IcodeNet/icode-course-fde-evals): the eval gate a deploy waits for. Its capstone is [icode-logistics-quality-gate](https://github.com/IcodeNet/icode-logistics-quality-gate).

Next, [course 8, The field engagement capstone](https://github.com/IcodeNet/icode-course-fde-capstone), runs a whole engagement from the first meeting to the handover pack. Its capstone is [icode-travel-supplier-extractor](https://github.com/IcodeNet/icode-travel-supplier-extractor).

## Licence

Free to use and learn from, not to copy or resell: see [LICENSE](LICENSE). The code uses third-party libraries under their own licences.

## About iCode.net

iCode.net Limited is an AI agency that builds and tests AI systems for businesses, from small firms to councils, law firms and hotels. Registered in England, company number 06249773. To have the iCode.net team build an assistant like this for your firm, write to byron@icode.net.
