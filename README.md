# Quarantine the GPU, Not the Node

[![GPU quarantine](https://github.com/divyanshuprakas-h/gpu-quarantine-lab/actions/workflows/lab.yml/badge.svg)](https://github.com/divyanshuprakas-h/gpu-quarantine-lab/actions/workflows/lab.yml)

**One suspect device, seven healthy slots.** In an eight-device Kubernetes lab, an ordinary claim obtained all seven healthy IDs while a diagnostic claim held only gpu-3. A separate Kueue Job reserved eight units but could not bind until the rule was removed.

[Experiment results](RESULTS.md) · [Operator runbook](RUNBOOK.md) · [25-minute talk](TALK.md) · [Offline demo](demo.mp4) · [Progress](PROGRESS.md)

## What changed when the fault arrived?

| Question | Observation |
|---|---|
| Can existing consumers continue? | Both stayed bound during the 20-second NoSchedule check. NoExecute evicted the targeted consumer while the other retained gpu-4. |
| Can a new two-worker gang start? | Neither bound when one required gpu-3. Removing the rule released both original Pods. |
| Can quota be available without a placement? | Kueue admitted eight units. The scheduler could allocate only seven eligible devices, so the Pod waited. |
| Does a failed diagnostic clear quarantine? | The lab retained the rule and a new ordinary probe remained blocked. A simulated pass allowed recovery. |

The control plane, scheduler, DeviceTaintRule and Kueue are real. KWOK simulates the worker. Health observations and diagnostic outcomes are synthetic. The lab measures allocation and Pod lifecycle decisions. It cannot establish hardware health, application progress or repair success.

## Inspect a fault locally

With Python 3.10 or newer, print a proposed rule without touching a cluster.

```sh
python3 detect.py health.json
```

[The detector](detect.py) matches the [sample Pod status](health.json) against the driver, pool and device IDs in [fixture.json](fixture.json). Only an unambiguous report produces a rule. The diagnostic uses a device toleration to permit access and a CEL selector to pick gpu-3.

## Replay the allocator

Use Go 1.27.0 and the pinned Kubernetes checkout. Reuse an existing checkout by setting KUBE_SRC to its absolute path.

```sh
git clone https://github.com/divyanshuprakas-h/gpu-quarantine-lab.git
cd gpu-quarantine-lab
git clone --filter=blob:none --no-checkout https://github.com/kubernetes/kubernetes.git ../kubernetes-lab
export KUBE_SRC="$(cd ../kubernetes-lab && pwd)"
git -C "$KUBE_SRC" checkout 765dd1d145814464051056c0eff14b7357eace82
sh check.sh
```

The [offline checks](check.sh) replay 32 independent allocator scenarios, compare [every recorded ID](allocator.csv), validate Kubernetes objects and test the live observer with synthetic inputs. Each allocation starts from a separate snapshot. The live placement job checks concurrent use.

```sh
sh run.sh -slot 3 -effect NoSchedule -result fail
sh run.sh -slot 3 -effect NoExecute -result pass
sh run.sh -slot 3 -export > resources.json
```

## Run on Kubernetes

Fork the repository and choose **Actions → GPU quarantine → Run workflow**. The [workflow](.github/workflows/lab.yml) runs an offline job and three isolated Linux jobs. For local Docker setup and cleanup see the [runbook](RUNBOOK.md).

| Command | What to inspect |
|---|---|
| `bash live.sh placement` | Allocation IDs, a failed diagnostic hold and restoration to eight |
| `bash live.sh eviction` | [PodGroup](gang.json), minCount failures, consumer UIDs and the eviction event |
| `bash live.sh quota` | [Kueue manifests](quota.yaml), Workload admission and the generated claim |

The [offline source](https://github.com/kubernetes/kubernetes/tree/765dd1d145814464051056c0eff14b7357eace82) is a v1.38 development snapshot. Live jobs use Kubernetes v1.37.0, kind v0.33.0 and KWOK v0.8.0. The quota job adds Kueue v0.20.0. The versions serve different experiments.

[Contributing](CONTRIBUTING.md) · [Apache License 2.0](LICENSE)
