"""Step 7.1: the brief and the data map. The capstone starts from what the firm asked for and from where each piece
of personal data in an enquiry goes: every flow in the UK, with a purpose and a time it is kept, and nothing in the
brief left off the map.

Everything here reads files in `intake_assistant/data/data_map`: the firm's brief and two data maps. No cloud and no
network. Run it with `python -m intake_assistant.data_map`.
"""

import json
from pathlib import Path
from typing import Any

HERE = Path(__file__).parent / "data" / "data_map"

# The firm's UK regions, as step 5.2 names them: AWS's London region, and Azure's UK South and UK West. Also the
# United Kingdom geography, which holds UK South and UK West, for a copy Microsoft keeps by geography, not by region.
UK_REGIONS = frozenset({"eu-west-2", "uksouth", "ukwest", "unitedkingdom"})


def load(name: str) -> dict[str, Any]:
    """A JSON file from this module's data folder."""
    data: dict[str, Any] = json.loads((HERE / name).read_text(encoding="utf-8"))
    return data


def region_name(region: str) -> str:
    """A region as its programmatic name: Azure's display name "UK South" is "uksouth"; "eu-west-2" stays as it is."""
    return region.replace(" ", "").lower()


def flow_problems(flow: dict[str, Any]) -> list[str]:
    """What is wrong with one flow of the data map, in this order. Empty means nothing.
    - no region: "<data> goes to <to> with no region; name where it is kept."; or a region (read by region_name)
      not in UK_REGIONS: "<data> goes to <to> in <region>, outside the UK.", with the region as written.
    - no purpose (missing or blank): "<data> goes to <to> with no purpose; say why it is needed."
    - no retention (missing or blank): "<data> in <to> has no retention; say how long it is kept."
    """
    data, to, region = flow["data"], flow["to"], str(flow.get("region") or "").strip()
    problems = []
    if not region:
        problems.append(f"{data} goes to {to} with no region; name where it is kept.")
    elif region_name(region) not in UK_REGIONS:
        problems.append(f"{data} goes to {to} in {region}, outside the UK.")
    if not str(flow.get("purpose") or "").strip():
        problems.append(f"{data} goes to {to} with no purpose; say why it is needed.")
    if not str(flow.get("retention") or "").strip():
        problems.append(f"{data} in {to} has no retention; say how long it is kept.")
    return problems


def data_map_problems(data_map: dict[str, Any], brief: dict[str, Any]) -> list[str]:
    """Why the data map does not yet meet the brief. First, each item of brief["personal_data"], in order, that no
    flow carries (a flow's "data" equal to it): "<item> is not in the data map; say where it goes." Then each flow's
    flow_problems, in the map's order."""
    flows = data_map.get("flows") or []
    carried = {flow["data"] for flow in flows}
    problems = [
        f"{item} is not in the data map; say where it goes." for item in brief["personal_data"] if item not in carried
    ]
    for flow in flows:
        problems += flow_problems(flow)
    return problems


def demo() -> None:
    """The firm's data map, and the pilot's."""
    brief = load("brief.json")
    for name in ("data-map.json", "data-map-pilot.json"):
        print(f"{name}:")
        for line in data_map_problems(load(name), brief) or ["Every piece of personal data is mapped, in the UK."]:
            print(" ", line)


if __name__ == "__main__":
    demo()
