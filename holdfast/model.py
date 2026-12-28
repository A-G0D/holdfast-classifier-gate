"""Integer prototype classifier. No learned parameters enter the trainer."""
import hashlib
import io
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
TRAIN = "e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd"
TEST = "6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8"
METHOD = "digit-prototypes-v1"
SCALE = 8
ROUNDS = 8


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def dataset(root=ROOT):
    parts = []
    for name, expected in [("tra", TRAIN), ("tes", TEST)]:
        raw = (root / "data" / ("optdigits." + name)).read_bytes()
        if digest(raw) != expected:
            raise ValueError("dataset.digest." + name)
        rows = np.loadtxt(io.BytesIO(raw), dtype=np.int32, delimiter=",")
        parts.append((rows[:, :-1].copy() * SCALE, rows[:, -1].copy()))
    return tuple(parts)


def assign(x, centers):
    # Squared Euclidean distance omitting the constant ||x||².
    # All products, norms and cluster sums fit comfortably in int32.
    return ((centers * centers).sum(1, dtype=np.int32) - 2 * (x @ centers.T)).argmin(1)


def fit(train, k, seed):
    if type(k) is not int or not 1 <= k <= 32:
        raise ValueError("recipe.k")
    if type(seed) is not int or not 0 <= seed < 2**31:
        raise ValueError("recipe.seed")
    x, y = train
    groups = []
    for label in range(10):
        ix = np.flatnonzero(y == label)
        order = sorted(ix, key=lambda i: digest(f"{seed}/{i}".encode()))
        points = x[ix]
        centers = x[order[:k]]
        for _ in range(ROUNDS):
            memberships = assign(points, centers)
            for j in range(k):
                cluster = points[memberships == j]
                n = len(cluster)
                if n:
                    centers[j] = (cluster.sum(0) + n // 2) // n
        groups.append(centers)
    return np.vstack(groups)


def predict(x, centers):
    return assign(x, centers) // (len(centers) // 10)


def evaluate(test, centers):
    x, y = test
    pred = predict(x, centers)
    matrix = np.bincount(10 * y + pred, minlength=100).reshape(10, 10)
    return dict(confusion=matrix.tolist(), correct=int(matrix.trace()),
                count=len(y), predictions=pred.tolist())
