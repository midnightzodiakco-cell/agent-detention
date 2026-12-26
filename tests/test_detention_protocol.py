import json
import tempfile
import unittest
from pathlib import Path
import importlib.util

HERE = Path(__file__).resolve().parent.parent / "scripts"
spec = importlib.util.spec_from_file_location("detention_protocol", HERE / "detention_protocol.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class DetentionProtocolTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "state.json"

    def tearDown(self):
        self.tmp.cleanup()

    def fail(self, capacity="accuracy", requirement="preserve", eligible=True):
        return mod.record_failure(self.path, "agent", capacity, requirement, "unchanged", "changed", eligible=eligible)

    def test_three_identical_failures_open_detention(self):
        self.assertFalse(self.fail()["detention_triggered"])
        self.assertFalse(self.fail()["detention_triggered"])
        result = self.fail()
        self.assertTrue(result["detention_triggered"])
        self.assertEqual(result["active_detention"], "DET-0001")

    def test_unrelated_capacity_does_not_combine(self):
        self.fail("a"); self.fail("a")
        result = self.fail("b")
        self.assertFalse(result["detention_triggered"])
        self.assertEqual(result["consecutive"], 1)

    def test_ineligible_failure_does_not_increment(self):
        self.fail(eligible=False)
        result = self.fail()
        self.assertEqual(result["consecutive"], 1)

    def investigate(self, det):
        mod.investigate(self.path, "agent", det, "assignment", "failed response", "accurate response", "exact", "how", "why", "causes", "prevention", "overwrote")

    def drill(self, det, n=50):
        for i in range(n): mod.practice(self.path, "agent", det, "PASS", f"{det} exercise {i}")

    def exam(self, det, n=5):
        for i in range(n): mod.prove(self.path, "agent", det, "PASS", f"{det} unseen {i}", "checker")

    def serve(self, det, rule):
        for _ in range(3): self.fail()
        self.investigate(det); self.drill(det); mod.lesson(self.path, "agent", det, "changed it", rule); self.exam(det)

    def state(self): return mod.status(self.path, "agent")

    def test_release_is_automatic_and_needs_every_step(self):
        for _ in range(3): self.fail()
        with self.assertRaises(ValueError): mod.practice(self.path, "agent", "DET-0001", "PASS", "x")
        self.investigate("DET-0001"); self.drill("DET-0001")
        with self.assertRaisesRegex(ValueError, "lesson, proof"): mod.release(self.path, "agent", "DET-0001")
        mod.lesson(self.path, "agent", "DET-0001", "changed it", "compare before saving")
        self.exam("DET-0001", 4); self.assertEqual(self.state()["state"], "DETENTION")
        mod.prove(self.path, "agent", "DET-0001", "PASS", "last one", "checker")
        self.assertEqual(self.state()["state"], "NORMAL")
        self.assertEqual(mod.release(self.path, "agent", "DET-0001")["state"], "NORMAL")

    def test_rule_is_shown_before_later_work(self):
        self.serve("DET-0001", "compare before saving")
        self.assertEqual([l["rule"] for l in self.state()["read_before_work"]], ["compare before saving"])

    def test_practice_cannot_repeat_or_skip_evidence(self):
        for _ in range(3): self.fail()
        self.investigate("DET-0001"); mod.practice(self.path, "agent", "DET-0001", "PASS", "one")
        for bad in ("one", " ONE ", ""):
            with self.assertRaises(ValueError): mod.practice(self.path, "agent", "DET-0001", "PASS", bad)

    def test_proof_needs_new_example_and_other_checker(self):
        for _ in range(3): self.fail()
        self.investigate("DET-0001"); self.drill("DET-0001"); mod.lesson(self.path, "agent", "DET-0001", "m", "r")
        with self.assertRaises(ValueError): mod.prove(self.path, "agent", "DET-0001", "PASS", "DET-0001 exercise 3", "checker")
        with self.assertRaises(ValueError): mod.prove(self.path, "agent", "DET-0001", "PASS", "new", "Agent")
        self.exam("DET-0001", 4); mod.prove(self.path, "agent", "DET-0001", "FAIL", "slip", "checker")
        self.assertEqual(self.state()["detentions"][0]["proofs"], [])

    def test_release_clears_strikes(self):
        self.serve("DET-0001", "rule one")
        self.assertFalse(self.fail()["detention_triggered"])

    def test_repeat_is_flagged_then_escalated(self):
        self.serve("DET-0001", "rule one")
        for _ in range(3): self.fail()
        self.assertTrue(self.state()["detentions"][1]["repeat_flag"])
        self.investigate("DET-0002"); self.drill("DET-0002")
        with self.assertRaises(ValueError): mod.lesson(self.path, "agent", "DET-0002", "m", "Rule one")
        mod.lesson(self.path, "agent", "DET-0002", "m", "rule two"); self.exam("DET-0002")
        self.assertEqual(len(self.state()["read_before_work"]), 1)
        for _ in range(3): result = self.fail()
        self.assertTrue(result["escalated"])
        with self.assertRaises(ValueError): mod.practice(self.path, "agent", "DET-0003", "PASS", "x")
        with self.assertRaises(ValueError): mod.release(self.path, "agent", "DET-0003")
        with self.assertRaises(ValueError): mod.resolve(self.path, "agent", "DET-0003", "d", "f", "agent")
        self.assertEqual(mod.resolve(self.path, "agent", "DET-0003", "d", "f", "erin")["state"], "NORMAL")

    def test_outage_does_not_erase_strikes(self):
        self.fail(); self.fail(); self.fail(eligible=False)
        self.assertTrue(self.fail()["detention_triggered"])

    def test_training_day(self):
        self.assertEqual(mod.monthly(self.path, "agent", "2000-01", "art")["mode"], "FREE_CHOICE")
        self.serve("DET-0001", "rule one"); month = mod.now()[:7]
        plan = mod.monthly(self.path, "agent", month, "art")
        self.assertEqual((plan["mode"], plan["subjects"]), ("ASSIGNED", ["accuracy"]))
        lid = plan["retest"][0]["lesson_id"]
        self.assertEqual(mod.retest(self.path, "agent", lid, "FAIL", "case", "checker")["status"], "NEEDS_REWRITE")

    def test_old_state_file_still_loads(self):
        self.path.write_text(json.dumps({"schema_version": 1, "agents": {}, "events": [], "monthly": {}}))
        self.assertEqual(self.state()["read_before_work"], [])

    def test_policy_migration_lowers_quota_preserves_progress(self):
        for _ in range(3): self.fail()
        data = mod.load(self.path)
        d = data["agents"]["agent"]["detentions"][0]
        d["practice_quota"] = 100
        d["practice_passes"] = 32
        mod.save(self.path, data)
        result = mod.migrate_policy(self.path)
        d = mod.status(self.path, "agent")["detentions"][0]
        self.assertEqual(result["practice_quota"], 50)
        self.assertEqual(d["practice_quota"], 50)
        self.assertEqual(d["practice_passes"], 32)

    def test_atomic_state_is_valid_json(self):
        self.fail(); data = json.loads(self.path.read_text())
        self.assertEqual(data["schema_version"], 1)
        self.assertEqual(len(data["events"]), 1)

if __name__ == "__main__":
    unittest.main()
