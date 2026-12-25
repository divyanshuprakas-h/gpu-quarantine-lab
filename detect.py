"""Print a scoped lab rule from a Pod status snapshot. Never access a cluster."""
import copy
import json
import sys
from pathlib import Path


def detect(pod, inventory, template):
    spec = inventory["spec"]
    if pod["kind"] != "Pod" or pod["spec"].get("nodeName") != spec["nodeName"]:
        raise ValueError("wrong object or node")
    devices = {"/".join([spec["driver"], spec["pool"]["name"], d["name"]]): d["name"]
               for d in spec["devices"]}
    seen = {}
    for container in pod.get("status", {}).get("containerStatuses", []):
        for claim in container.get("allocatedResourcesStatus", []):
            if claim["name"] != "claim:gpu":
                continue
            for item in claim["resources"]:
                key, health = item["resourceID"], item.get("health", "Unknown")
                if key not in devices or health not in ("Healthy", "Unhealthy"):
                    raise ValueError("unknown device or health, investigate manually")
                if seen.setdefault(key, health) != health:
                    raise ValueError("conflicting reports")
    failed = [devices[key] for key, health in seen.items() if health == "Unhealthy"]
    if len(failed) != 1:
        raise ValueError("expected exactly one unhealthy lab device")
    rule = copy.deepcopy(template)
    rule["spec"]["deviceSelector"] = {"driver": spec["driver"], "pool": spec["pool"]["name"],
                                     "device": failed[0]}
    rule.pop("status", None)
    return rule


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    _, inventory, template, _ = json.loads((root / "fixture.json").read_text())["items"]
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "health.json"
    print(json.dumps(detect(json.loads(source.read_text()), inventory, template), indent=2))
