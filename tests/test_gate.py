import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from holdfast import gate
from holdfast.model import digest


class PolicyTests(unittest.TestCase):
    def test_thresholds(self):
        a = dict(count=100, correct=95, confusion=[[95, 5], [0, 0]])
        b = dict(count=100, correct=94, confusion=[[94, 6], [0, 0]])
        self.assertEqual(gate.decide(a, b, [[2, 3]])[0], [])
        b.update(correct=89, confusion=[[89, 11], [0, 0]])
        self.assertEqual(gate.decide(a, b, [[200, 301]])[0],
                         ["accuracy.floor", "accuracy.loss", "recall.0", "latency.ratio"])

    def test_slice_and_outlier(self):
        a = dict(count=200, correct=190, confusion=[[100, 0], [10, 90]])
        b = dict(count=200, correct=190, confusion=[[94, 6], [4, 96]])
        self.assertEqual(gate.decide(a, b, [[1, 1], [1, 100], [1, 1]])[0], ["recall.0"])

    def test_cli(self):
        def run(status, *args):
            p = subprocess.run([sys.executable, "-m", "holdfast", *args],
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, status, p.stderr + p.stdout)
            return json.loads(p.stdout)

        with TemporaryDirectory() as d:
            ref, copy, small, slow = [Path(d) / str(k) for k in range(4)]
            pin = run(0, "train", ref)["sha256"]
            run(0, "train", copy)
            run(2, "train", ref)
            self.assertEqual(ref.read_bytes(), copy.read_bytes())
            self.assertEqual(pin, digest(ref.read_bytes()))
            run(0, "train", small, "--k", "1")
            run(0, "train", slow, "--k", "32")
            self.assertEqual(run(0, "audit", ref, copy, "--pin", pin)["verdict"], "pass")
            for file, reason in [(small, "accuracy.loss"), (slow, "latency.ratio")]:
                result = run(1, "audit", ref, file, "--pin", pin)
                self.assertIn(reason, result["failures"])
            self.assertEqual(run(2, "audit", ref, copy, "--pin", "bad")["error"], "reference.pin")
            copy.write_bytes(b"corrupt")
            self.assertEqual(run(2, "audit", ref, copy, "--pin", pin)["error"], "archive.header")
            run(2, "audit", ref, Path(d) / "missing", "--pin", pin)
