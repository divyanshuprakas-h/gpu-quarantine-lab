import unittest
from unittest.mock import patch
import live


class Evidence(unittest.TestCase):
    def test_exact_allocation(self):
        pod = {"metadata": {}, "spec": {"nodeName": live.NODE}}
        item = {"driver": live.SLICE["spec"]["driver"], "pool": live.NODE, "device": "gpu-3"}
        rows = [item]
        claim = {"status": {"allocation": {"devices": {"results": rows}}}}
        live.verify(pod, claim, {"gpu-3"})
        for bad in ([item, item], [dict(item, pool="wrong")], [dict(item, device="gpu-4")],
                    [dict(item, driver="other.example.com")]):
            rows[:] = bad
            with self.assertRaises(RuntimeError):
                live.verify(pod, claim, {"gpu-3"})

    @patch("live.get")
    def test_eviction_needs_current_uid_and_cause(self, get):
        obj = {"reason": "DeviceTaintManagerEviction", "message": "Marking for deletion",
               "involvedObject": {"uid": "old"}}
        get.return_value = {"items": [obj]}
        def check():
            return live.event("new", "DeviceTaintManagerEviction", "Marking for deletion")
        self.assertFalse(check())
        obj["involvedObject"]["uid"] = "new"
        self.assertTrue(check())
        obj["message"] = "Cancelling deletion"
        self.assertFalse(check())

    @patch("live.get")
    def test_unrelated_workload(self, get):
        def child(uid):
            return {"metadata": {"ownerReferences": [{"controller": True, "kind": "Job", "uid": uid}]}}
        get.return_value = {"items": [child("old"), child("active")]}
        self.assertEqual(live.owned("workloads", "active"), [child("active")])

    @patch("live.get", return_value={"metadata": {"uid": "test"}})
    @patch("live.create")
    def test_only_diagnostic_tolerates(self, create, get):
        for flag in (True, False):
            live.submit("probe", target="gpu-3", tolerate=flag)
            claim, pod = create.call_args.args[0]
            request = claim["spec"]["devices"]["requests"][0]["exactly"]
            self.assertEqual(bool(request.get("tolerations")), flag)
            self.assertIn("gpu-3", request["selectors"][0]["cel"]["expression"])
            self.assertEqual(pod["spec"]["resourceClaims"][0]["resourceClaimName"], claim["metadata"]["name"])


class Detection(unittest.TestCase):
    def setUp(self):
        import json
        self.pod = json.loads((live.ROOT / "health.json").read_text())
        self.rows = self.pod["status"]["containerStatuses"][0]["allocatedResourcesStatus"][0]["resources"]

    def test_follows_the_reported_slot(self):
        self.rows.reverse()
        self.rows[0]["health"], self.rows[1]["health"] = "Unhealthy", "Healthy"
        rule = live.detect(self.pod, live.SLICE, live.RULE)
        self.assertEqual(rule["spec"]["deviceSelector"]["device"], "gpu-4")
        self.assertEqual(live.SUSPECT, "gpu-3")

    def test_ambiguous_input_never_proposes_clearance(self):
        for health in ("Healthy", "Unknown"):
            self.rows[0]["health"] = health
            with self.assertRaises(ValueError):
                live.detect(self.pod, live.SLICE, live.RULE)
        self.rows[0]["health"] = "Unhealthy"
        self.rows[1]["health"] = "Unhealthy"
        with self.assertRaises(ValueError):
            live.detect(self.pod, live.SLICE, live.RULE)

    def test_wrong_pool(self):
        self.rows[0]["resourceID"] = "gpu.lab.example.com/other/gpu-3"
        with self.assertRaises(ValueError):
            live.detect(self.pod, live.SLICE, live.RULE)
