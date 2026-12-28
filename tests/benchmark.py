"""Run the release experiment from an empty output directory."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

from holdfast import artifact, gate, model

PIN = "0f4021e5316e7c583190a81eaece5e5f9d6cb23db3ac1753d00dd326bd1412f5"
CASES = {"reference": 8, "release": 9, "reduced": 1, "expanded": 32}


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")


def cli(*args):
    result = subprocess.run([sys.executable, "-m", "holdfast", *args],
                            text=True, capture_output=True)
    if result.returncode not in (0, 1):
        raise RuntimeError(result.stderr + result.stdout)
    return result.returncode, json.loads(result.stdout)


def fixed_cases(out):
    for name, k in CASES.items():
        cli("train", out / (name + ".zip"), "--k", str(k))
    ref = out / "reference.zip"
    if model.digest(ref.read_bytes()) != PIN:
        raise RuntimeError("reference mismatch")
    results = {}
    for name in CASES:
        status, report = cli("audit", ref, out / (name + ".zip"), "--pin", PIN)
        save(out / (name + ".json"), report)
        results[name] = dict(status=status, correct=report["candidate"]["correct"],
                             median_ratio=report["timing"]["median_ratio"],
                             failures=report["failures"])
    return results


def full_nearest_neighbor(data):
    # Uncompressed training rows provide a separate accuracy comparator.
    (train, labels), (test, truth) = data
    pred = np.concatenate([labels[model.assign(x, train)] for x in np.array_split(test, 16)])
    return int((truth == pred).sum())


def benchmark(out):
    out.mkdir()
    fixed = fixed_cases(out)
    data = model.dataset()
    trials = []
    for seed in range(101, 121):
        ref = artifact.build(8, seed, data).blob
        cases = [("unchanged", 8), ("reduced", 1), ("expanded", 32)]
        offset = seed % len(cases)
        for name, k in cases[offset:] + cases[:offset]:
            candidate = artifact.build(k, seed, data).blob
            if name == "unchanged" and candidate != ref:
                raise RuntimeError("identity check failed")
            report = gate.audit(ref, candidate, model.digest(ref))
            trials.append(dict(seed=seed, case=name, failures=report["failures"],
                               reference=report["reference"]["sha256"],
                               candidate=report["candidate"]["sha256"],
                               reference_correct=report["reference"]["correct"],
                               candidate_correct=report["candidate"]["correct"],
                               timing=report["timing"]))
    save(out / "trials.json", trials)
    summary = {}
    for name, reason in [("unchanged", None), ("reduced", "accuracy.loss"),
                         ("expanded", "latency.ratio")]:
        group = [r for r in trials if r["case"] == name]
        ratios = [r["timing"]["median_ratio"] for r in group]
        summary[name] = dict(n=len(group), blocks=sum(bool(r["failures"]) for r in group),
                             expected_reason=reason, min_ratio=min(ratios), max_ratio=max(ratios),
                             matched=sum((reason in r["failures"]) if reason else
                                         not r["failures"] for r in group))
    passed = (all(g["matched"] == g["n"] for g in summary.values())
              and [fixed[key]["status"] for key in CASES] == [0, 0, 1, 1]
              and "accuracy.loss" in fixed["reduced"]["failures"]
              and "latency.ratio" in fixed["expanded"]["failures"])
    outcome = dict(fixed=fixed, trials=summary, full_1nn_correct=full_nearest_neighbor(data),
                   test_count=1797, accepted=passed)
    save(out / "summary.json", outcome)
    print(json.dumps(outcome, indent=2))
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    benchmark(parser.parse_args().out)
