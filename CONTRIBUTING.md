# Reproducing a change

Follow the [setup guide](README.md) and run `sh check.sh` before opening a pull request. Add a negative control for each new decision. Keep synthetic inputs separate from measurements and preserve earlier results. Include the Kubernetes revision, affected phase and CI link.

For live changes, rerun the relevant [disposable cluster phase](RUNBOOK.md). Report the UID, device identity, event reason and outcome, omitting credentials. If a failure appears to come from Kubernetes, reproduce it with a minimal fixture and check for an existing upstream issue before reporting it.
