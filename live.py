"""Run one experiment in a new KWOK cluster created by live.sh."""
import copy
from detect import detect
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CLASS, SLICE, RULE, PROBE = json.loads((ROOT / "fixture.json").read_text())["items"]
NODE = SLICE["spec"]["nodeName"]
SUSPECT = RULE["spec"]["deviceSelector"]["device"]
ALL = {d["name"] for d in SLICE["spec"]["devices"]}


def kubectl(*args, data=None):
    return subprocess.check_output(
        ["kubectl", "--request-timeout=60s", *args],
        input=json.dumps(data).encode() if data is not None else None,
    )


def get(kind, *args):
    return json.loads(kubectl("get", kind, *args, "-o", "json"))


def create(items):
    kubectl("create", "-f", "-", data={"kind": "List", "apiVersion": "v1", "items": items})


def report(message):
    print(message, flush=True)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as file:
            print("- " + message, file=file)


def apply_quota():
    # Deployment availability can precede webhook endpoint propagation.
    # A dry run probes admission without partially creating the five objects.
    # Server-side apply also makes a transient failure during the real write safe to retry.
    for mode in (["--dry-run=server"], []):
        deadline = time.monotonic() + 90
        while True:
            result = subprocess.run(
                ["kubectl", "--request-timeout=30s", "apply", "--server-side", *mode,
                 "-f", str(ROOT / "quota.yaml")],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            if result.returncode == 0:
                break
            transient = ("failed calling webhook" in result.stderr and
                         "kueue-webhook-service" in result.stderr)
            if not transient or time.monotonic() >= deadline:
                raise RuntimeError(result.stderr)
            print("Waiting for the Kueue admission webhook", flush=True)
            time.sleep(3)


def require(ok, detail):
    if not ok:
        raise RuntimeError(detail)


def until(label, read, seconds=100):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        result = read()
        if result:
            return result
        time.sleep(2)
    raise TimeoutError(label)


def setup():
    capacity = {"cpu": "32", "memory": "128Gi", "pods": "110"}
    node = {"apiVersion": "v1", "kind": "Node",
            "metadata": {"name": NODE, "annotations": {"kwok.x-k8s.io/node": "fake"},
                         "labels": {"kubernetes.io/hostname": NODE, "type": "kwok"}},
            "spec": {"taints": [{"key": "kwok.x-k8s.io/node", "value": "fake", "effect": "NoSchedule"}]},
            "status": {"allocatable": capacity, "capacity": capacity}}
    create([node, CLASS, SLICE])
    kubectl("wait", "--for=condition=Ready", "--timeout=120s", "node/"+NODE)


def inject(effect):
    rule = detect(json.loads((ROOT / "health.json").read_text()), get("resourceslice", NODE), RULE)
    require(rule["spec"]["deviceSelector"] == RULE["spec"]["deviceSelector"], "unexpected fault target")
    rule["spec"]["taint"]["effect"] = effect
    create([rule])
    spec = get("devicetaintrule", "lab-fault")["spec"]
    require(spec["deviceSelector"] == rule["spec"]["deviceSelector"] and
            spec["taint"]["effect"] == effect, spec)


def submit(name, count=1, target=None, tolerate=False, group=None):
    claim = copy.deepcopy(PROBE)
    claim["metadata"]["name"] = name
    req = claim["spec"]["devices"]["requests"][0]["exactly"]
    req["count"] = count
    if target is None:
        req.pop("selectors")
    else:
        require(target in ALL, target)
        cel = req["selectors"][0]["cel"]
        cel["expression"] = cel["expression"].replace(SUSPECT, target)
    if not tolerate:
        req.pop("tolerations")
    pod = {"apiVersion": "v1", "kind": "Pod", "metadata": {"name": name},
           "spec": {"nodeSelector": {"kubernetes.io/hostname": NODE},
                    "tolerations": [{"operator": "Exists"}], "terminationGracePeriodSeconds": 0,
                    "resourceClaims": [{"name": "gpu", "resourceClaimName": name}],
                    "containers": [{"name": "probe", "image": "registry.k8s.io/pause:3.10",
                                    "resources": {"claims": [{"name": "gpu"}]}}]}}
    if group:
        pod["spec"]["schedulingGroup"] = {"podGroupName": group}
    create([claim, pod])
    return get("pod", name)["metadata"]["uid"]


def verify(pod, claim, expected):
    require(pod["spec"].get("nodeName") == NODE and not pod["metadata"].get("deletionTimestamp"), pod)
    rows = claim["status"]["allocation"]["devices"]["results"]
    keys = {(x["driver"], x["pool"], x["device"]) for x in rows}
    want = {(SLICE["spec"]["driver"], NODE, device) for device in expected}
    require(keys == want and len(rows) == len(want), rows)


def bound(name, uid, expected):
    def check():
        pod = get("pod", name)
        require(pod["metadata"]["uid"] == uid, "Pod replaced")
        if pod["spec"].get("nodeName"):
            verify(pod, get("resourceclaim", name), expected)
            return True
    until(name, check)


def event(uid, reason, phrase):
    return any(e.get("reason") == reason and phrase in e.get("message", "")
               and e["involvedObject"].get("uid") == uid
               for e in get("events", "--field-selector", "involvedObject.uid="+uid)["items"])


def blocked(name, uid):
    def check():
        pod = get("pod", name)
        require(pod["metadata"]["uid"] == uid and not pod["spec"].get("nodeName"), pod)
        require(not get("resourceclaim", name).get("status", {}).get("allocation"), name)
        return event(uid, "FailedScheduling", "1 cannot allocate all claims")
    until(name+" missing DRA event", check)


def remove(name):
    kubectl("delete", "pod", name, "--timeout=60s")
    kubectl("delete", "resourceclaim", name, "--timeout=60s")


def placement():
    bound("baseline", submit("baseline", 8), ALL)
    remove("baseline")
    inject("NoSchedule")
    ordinary = submit("ordinary", target=SUSPECT)
    blocked("ordinary", ordinary)
    seven = submit("healthy", 7)
    bound("healthy", seven, ALL-{SUSPECT})
    diagnostic = submit("diagnostic", target=SUSPECT, tolerate=True)
    bound("diagnostic", diagnostic, {SUSPECT})
    bound("healthy", seven, ALL-{SUSPECT})
    report("Baseline 8/8. Seven healthy IDs allocated alongside a diagnostic on gpu-3.")
    remove("diagnostic")
    remove("healthy")
    # Model a failed diagnostic by retaining the rule. Use a fresh request.
    blocked("retry", submit("retry", target=SUSPECT))
    remove("retry")
    blocked("ordinary", ordinary)
    report("Held rule after simulated failure. Both normal gpu-3 probes blocked.")
    kubectl("delete", "devicetaintrule", "lab-fault")
    bound("ordinary", ordinary, {SUSPECT})
    remove("ordinary")
    bound("restored", submit("restored", 8), ALL)
    report("After simulated clearance the original pending Pod bound gpu-3. Full 8/8 restored.")


def eviction():
    group = json.loads((ROOT / "gang.json").read_text())
    name = group["metadata"]["name"]
    create([group])
    inject("NoSchedule")
    time.sleep(3)
    victim = submit("affected", target=SUSPECT, group=name)
    neighbor = submit("neighbor", target="gpu-4", group=name)
    for _ in range(10):
        for member, uid in (("affected", victim), ("neighbor", neighbor)):
            pod = get("pod", member)
            require(pod["metadata"]["uid"] == uid and not pod["spec"].get("nodeName")
                    and pod["spec"]["schedulingGroup"]["podGroupName"] == name, pod)
        time.sleep(2)
    require(event(victim, "FailedScheduling", "cannot allocate all claims"), "missing device evidence")
    require(event(neighbor, "FailedScheduling", "minCount (2) cannot be satisfied"), "missing gang evidence")
    report("Before binding, NoSchedule held both group members. DRA and minCount=2 failures observed.")
    kubectl("delete", "devicetaintrule", "lab-fault")
    bound("affected", victim, {SUSPECT})
    bound("neighbor", neighbor, {"gpu-4"})
    report("Removing the rule released the same pair onto gpu-3 and gpu-4.")
    inject("NoSchedule")
    time.sleep(20)
    bound("affected", victim, {SUSPECT})
    bound("neighbor", neighbor, {"gpu-4"})
    report("NoSchedule retained both existing Pods through the 20 s observation.")
    kubectl("patch", "devicetaintrule", "lab-fault", "--type=merge", "-p",
            json.dumps({"spec": {"taint": {"effect": "NoExecute"}}}))
    until("missing eviction event", lambda: event(victim, "DeviceTaintManagerEviction", "Marking for deletion"))
    kubectl("wait", "--for=delete", "pod/affected", "--timeout=90s")
    bound("neighbor", neighbor, {"gpu-4"})
    report(f"NoExecute evicted gpu-3 Pod {victim}. Same gpu-4 Pod {neighbor} remained bound.")


def owned(kind, uid):
    return [x for x in get(kind)["items"] if any(
        r.get("controller") and r.get("uid") == uid and r.get("kind") == "Job"
        for r in x["metadata"].get("ownerReferences", []))]


def quota():
    inject("NoSchedule")
    apply_quota()
    uid = get("job", "lab-quota-probe")["metadata"]["uid"]

    def admitted():
        workloads = owned("workloads.kueue.x-k8s.io", uid)
        pods = owned("pods", uid)
        if len(workloads) != 1 or len(pods) != 1:
            return
        status = workloads[0].get("status", {})
        if not any(c["type"] == "Admitted" and c["status"] == "True" for c in status.get("conditions", [])):
            return
        admission = status["admission"]
        assignment, = admission["podSetAssignments"]
        require(admission["clusterQueue"] == "lab-eight" and
                str(assignment["resourceUsage"].get("example.com/gpu")) == "8", admission)
        return pods[0]

    pod = until("Kueue admission", admitted)
    name, identity = pod["metadata"]["name"], pod["metadata"]["uid"]
    until("missing scheduling failure", lambda: event(identity, "FailedScheduling", "1 cannot allocate all claims"))
    time.sleep(15)
    pending = admitted()
    require(pending and pending["metadata"]["uid"] == identity and not pending["spec"].get("nodeName"), pending)
    report("Kueue reserved eight with one tainted. Pod stayed pending with a claim allocation failure.")
    kubectl("delete", "devicetaintrule", "lab-fault")
    current = until("binding after clearance", lambda: get("pod", name)["spec"].get("nodeName"))
    pod = get("pod", name)
    require(current == NODE and pod["metadata"]["uid"] == identity, pod)
    ref, = pod["status"]["resourceClaimStatuses"]
    verify(pod, get("resourceclaim", ref["resourceClaimName"]), ALL)
    report(f"After rule removal the same Job Pod {identity} bound all eight IDs.")


if __name__ == "__main__":
    phase, = sys.argv[1:]
    context = kubectl("config", "current-context").decode().strip()
    require(context.startswith("kind-quarantine-"), "Use bash live.sh on a disposable host")
    setup()
    {"placement": placement, "eviction": eviction, "quota": quota}[phase]()
