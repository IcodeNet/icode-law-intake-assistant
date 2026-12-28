"""Step 7.6: the infrastructure. Module 5 for the intake assistant, in one check of its plan: every resource in a UK
region and the model processed there, nothing reachable from the internet, the service's way out limited to its
three hosts, and declined enquiries' documents deleted after 30 days.

Everything here reads files in `intake_assistant/data/infrastructure`: two recorded plans and the firm's recorded
decisions. No Terraform, no cloud and no network. Run it with `python -m intake_assistant.infrastructure`.
"""

import json
from pathlib import Path
from typing import Any

HERE = Path(__file__).parent / "data" / "infrastructure"

# The firm's UK regions (step 5.2).
UK_REGIONS = frozenset({"eu-west-2", "uksouth", "ukwest"})
# The model deployment types that process prompts within the Azure geography (step 5.2).
IN_GEOGRAPHY = frozenset({"Standard", "ProvisionedManaged"})
# The three hosts the service may reach, by full name (step 5.4).
ALLOW = ("db.acme-law.example", "secretsmanager.eu-west-2.amazonaws.com", "acme-law-uksouth.openai.azure.com")
# How long a declined enquiry's documents are kept, in days (step 5.5), and where in the bucket they are kept.
RETENTION_DAYS = 30
DECLINED = "declined/"


def load(name: str) -> dict[str, Any]:
    """A JSON file from this module's data folder."""
    data: dict[str, Any] = json.loads((HERE / name).read_text(encoding="utf-8"))
    return data


def in_plan(plan: dict[str, Any]) -> list[tuple[str, str, dict[str, Any]]]:
    """(address, type, settings after the plan) for each managed resource the plan leaves in place, in its order."""
    return [
        (change["address"], change["type"], change["change"]["after"])
        for change in plan.get("resource_changes") or []
        if change.get("mode") == "managed" and change["change"].get("after") is not None
    ]


def targets(after: dict[str, Any]) -> list[str]:
    """An aws_networkfirewall_rule_group's allow-list: rule_group, then rules_source, then rules_source_list (each a
    list of one block), then its targets."""
    try:
        source = after["rule_group"][0]["rules_source"][0]["rules_source_list"][0]
    except (KeyError, IndexError, TypeError):
        return []
    return list(source.get("targets") or []) if source.get("generated_rules_type") == "ALLOWLIST" else []


def unknown(plan: dict[str, Any], address: str) -> dict[str, Any]:
    """The settings of a resource that the plan knows only after it is applied (its `after_unknown`), by address."""
    for change in plan.get("resource_changes") or []:
        if change.get("address") == address:
            return dict((change.get("change") or {}).get("after_unknown") or {})
    return {}


def covers_declined(rule: dict[str, Any]) -> bool:
    """True when a lifecycle rule applies to the documents under DECLINED and to nothing else: a filter by prefix
    alone (or the rule's own older `prefix`) that starts with DECLINED. No prefix, an empty one or a shorter one such
    as "decl" covers the whole bucket or more of it, so it would delete the documents of matters the firm took on; a
    filter by tag or by size covers only some of the declined ones. Neither counts."""
    prefixes = [rule.get("prefix") or ""]
    for block in rule.get("filter") or []:
        settings = {key: value for key, value in (block or {}).items() if value not in (None, "", [], {})}
        if set(settings) - {"prefix"}:
            return False
        prefixes.append(settings.get("prefix") or "")
    named = [prefix for prefix in prefixes if prefix]
    return bool(named) and all(prefix.startswith(DECLINED) for prefix in named)


def residency_problems(plan: dict[str, Any], decisions: dict[str, str]) -> list[str]:
    """Where the plan keeps or processes data outside the UK, for each resource in the plan's order:
    - an azurerm_cognitive_deployment (it has no location of its own: it is in its account's):
      - a type (its sku's name) not in IN_GEOGRAPHY: "<address> is a <type> deployment, which can process prompts
        outside the UK."
      - and, whatever its type, no entry in `decisions`: "<address> has no recorded check that its model is offered
        as a Standard deployment in UK South."
    - any other resource: its `region` or `location`, in lower case with no spaces, not in UK_REGIONS: "<address> is
      in <region>, outside the UK."; with neither: "<address> has no region; set its region or location." """
    problems = []
    for address, type_, after in in_plan(plan):
        if type_ == "azurerm_cognitive_deployment":
            kind = ((after.get("sku") or [{}])[0] or {}).get("name")
            if kind not in IN_GEOGRAPHY:
                problems.append(f"{address} is a {kind} deployment, which can process prompts outside the UK.")
            if address not in decisions:
                problems.append(
                    f"{address} has no recorded check that its model is offered as a Standard deployment in UK South."
                )
            continue
        region = str(after.get("region") or after.get("location") or "")
        if not region:
            problems.append(f"{address} has no region; set its region or location.")
        elif region.replace(" ", "").lower() not in UK_REGIONS:
            problems.append(f"{address} is in {region}, outside the UK.")
    return problems


def boundary_problems(plan: dict[str, Any]) -> list[str]:
    """What the plan opens or keeps that it must not, for each resource in the plan's order:
    - an aws_db_instance with publicly_accessible true: "<address> has a public address."; known only after the plan
      is applied (`unknown`): "<address> may have a public address: publicly_accessible is known only after apply;
      set it to false."; otherwise not false (missing): "<address> does not say it is private; set
      publicly_accessible to false."
    - an azurerm_cognitive_account whose public_network_access_enabled is not false (missing counts as on, the
      provider's default): "<address> can be reached from the internet; set public_network_access_enabled to false."
    - an aws_networkfirewall_rule_group whose allow-list (`targets`) is not exactly ALLOW, in any order: "<address>
      allows <the extra targets, joined by ", "> as well as the service's three hosts." for any extra, and
      "<address> does not allow <the missing hosts, joined by ", ">." for any missing, in that order.
    - an aws_s3_bucket_lifecycle_configuration with no enabled rule that covers the declined documents
      (`covers_declined`) and whose expiration is RETENTION_DAYS days:
      "<address> does not delete documents after 30 days." """
    problems = []
    for address, type_, after in in_plan(plan):
        if type_ == "aws_db_instance":
            public = after.get("publicly_accessible")
            if public is True:
                problems.append(f"{address} has a public address.")
            elif unknown(plan, address).get("publicly_accessible"):
                problems.append(
                    f"{address} may have a public address: publicly_accessible is known only after apply; set it to "
                    "false."
                )
            elif public is not False:
                problems.append(f"{address} does not say it is private; set publicly_accessible to false.")
        elif type_ == "azurerm_cognitive_account" and after.get("public_network_access_enabled") is not False:
            problems.append(f"{address} can be reached from the internet; set public_network_access_enabled to false.")
        elif type_ == "aws_networkfirewall_rule_group":
            found = targets(after)
            extra = [target for target in found if target not in ALLOW]
            missing = [host for host in ALLOW if host not in found]
            if extra:
                problems.append(f"{address} allows {', '.join(extra)} as well as the service's three hosts.")
            if missing:
                problems.append(f"{address} does not allow {', '.join(missing)}.")
        elif type_ == "aws_s3_bucket_lifecycle_configuration":
            rules = after.get("rule") or []
            if not any(
                rule.get("status") == "Enabled"
                and covers_declined(rule)
                and any(item.get("days") == RETENTION_DAYS for item in rule.get("expiration") or [])
                for rule in rules
            ):
                problems.append(f"{address} does not delete documents after 30 days.")
    return problems


def demo() -> None:
    """The intake assistant's plan, and the pilot's."""
    decisions = load("decisions.json")["decisions"]
    for name in ("plan.json", "plan-pilot.json"):
        print(f"{name}:")
        found = residency_problems(load(name), decisions) + boundary_problems(load(name))
        for line in found or ["In the UK, private, limited to three hosts, and kept only as long as the brief says."]:
            print(" ", line)


if __name__ == "__main__":
    demo()
