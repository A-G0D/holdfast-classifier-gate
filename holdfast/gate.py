"""Holdfast policy v1. Timings are fresh observations outside the run digest."""
from fractions import Fraction
import platform
from statistics import median
from time import perf_counter_ns

import numpy as np

from .artifact import LIMIT, replay
from .model import dataset, predict

PAIRS = 17
BATCH = 256
POLICY = dict(id="digits/1", accuracy_floor_pp=94, max_loss_pp=1,
              max_recall_loss_pp=5, max_ratio=1.5, pairs=PAIRS, batch=BATCH)


def read(path):
    with path.open("rb") as f:
        blob = f.read(LIMIT + 1)
    if len(blob) > LIMIT:
        raise ValueError("archive.size")
    return blob


def latency(x, a, b):
    models = [a, b]
    for _ in range(3):
        for centers in models:
            predict(x[:BATCH], centers)
    observations = []
    for i in range(PAIRS):
        start = (i * BATCH) % (len(x) - BATCH + 1)
        window = x[start:start + BATCH]
        times = [0, 0]
        for j in (i % 2, 1 - i % 2):
            t = perf_counter_ns()
            predict(window, models[j])
            times[j] = perf_counter_ns() - t
        if min(times) <= 0:
            raise ValueError("timer.invalid")
        observations.append(times)
    return observations


def decide(a, b, pairs):
    failures = []
    n = b["count"]
    if b["correct"] * 100 < POLICY["accuracy_floor_pp"] * n:
        failures.append("accuracy.floor")
    if (a["correct"] - b["correct"]) * 100 > POLICY["max_loss_pp"] * n:
        failures.append("accuracy.loss")
    for i, (left, right) in enumerate(zip(a["confusion"], b["confusion"])):
        if (left[i] - right[i]) * 100 > POLICY["max_recall_loss_pp"] * sum(right):
            failures.append(f"recall.{i}")
    ratio = median(Fraction(y, x) for x, y in pairs)
    if ratio > POLICY["max_ratio"]:
        failures.append("latency.ratio")
    return failures, float(ratio)


def compare(reference, candidate, data):
    a, b = reference.metrics, candidate.metrics
    x, y = data[1]
    times = latency(x, reference.centers, candidate.centers)
    failures, ratio = decide(a, b, times)
    changes = [dict(row=i + 1, truth=int(y[i]), before=left, after=right)
               for i, (left, right) in enumerate(zip(a["predictions"], b["predictions"]))
               if left != right]
    return dict(schema="holdfast-report/1", verdict="block" if failures else "pass",
                failures=failures, policy=POLICY,
                reference=reference.summary(), candidate=candidate.summary(),
                accuracy_delta_pp=100 * (b["correct"] - a["correct"]) / len(y),
                changes=changes, replay="byte-exact",
                timing=dict(median_ratio=ratio, pairs_ns=times,
                            reference_ns=median(p[0] for p in times),
                            candidate_ns=median(p[1] for p in times)),
                runtime=dict(python=platform.python_version(), numpy=np.__version__,
                             system=platform.system(), machine=platform.machine()))


def audit(ref_bytes, candidate_bytes, pin):
    data = dataset()
    reference = replay(ref_bytes, data, pin)
    candidate = replay(candidate_bytes, data)
    return compare(reference, candidate, data)
