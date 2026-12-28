"""A narrow, canonical data-only ZIP profile. Never extract a submitted file."""
from dataclasses import dataclass
from io import BytesIO
import json
import struct
import zipfile

from . import model as ml

LIMIT = 128 * 1024
NAMES = ("LICENSE", "NOTICE", "data.json", "split.json", "recipe.json",
         "model.json", "evaluation.json", "manifest.json")
PINS = {
    "LICENSE": "4678ae41ae8426a3f05226a307610f5f2071f6710b06bec91607fda7d1b44647",
    "NOTICE": "485600239799810c86c8861bd762a8b5fd586d5f187b90174d39e4fa7f836c7f",
    "holdfast/model.py": "9839b8df992db89a5a075881ed094bcbc8f2ab91f8abcdd7e350e9fde5836476"
}


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def pack(files):
    target = BytesIO()
    with zipfile.ZipFile(target, "w", allowZip64=False) as z:
        for name in NAMES:
            entry = zipfile.ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(entry, files[name])
    return target.getvalue()


def unpack(blob):
    if len(blob) > LIMIT:
        raise ValueError("archive.size")
    # Read only eight bounded local records. Ignore all untrusted offsets,
    # extras and directory counts. Re-encoding verifies CRC and every header.
    files = {}
    pos = 0
    for name in NAMES:
        header = blob[pos:pos + 30]
        if len(header) != 30 or header[:4] != b"PK\x03\x04":
            raise ValueError("archive.header")
        size, raw_size, n, extra = struct.unpack_from("<IIHH", header, 18)
        pos += 30
        if header[6:10] != bytes(4) or size != raw_size or extra:
            raise ValueError("archive.encoding")
        if blob[pos:pos + n] != name.encode():
            raise ValueError("archive.name")
        pos += n
        if pos + size > len(blob):
            raise ValueError("archive.length")
        files[name] = blob[pos:pos + size]
        pos += size
    if pack(files) != blob:
        raise ValueError("archive.noncanonical")
    return files


def provenance():
    files = {}
    for name, pin in PINS.items():
        raw = (ml.ROOT / name).read_bytes()
        if ml.digest(raw) != pin:
            raise ValueError("local.provenance")
        if name in NAMES:
            files[name] = raw
    files["data.json"] = encode(dict(doi="10.24432/C50P49", license="CC-BY-4.0",
                                     features=64, classes=10, range=[0, 16]))
    files["split.json"] = encode(dict(
        method="uci-writer-independent",
        train=dict(file="optdigits.tra", rows=3823, sha256=ml.TRAIN),
        test=dict(file="optdigits.tes", rows=1797, sha256=ml.TEST)))
    return files


def index(files):
    return encode(dict(schema="holdfast/1", source_license="MIT",
                       trainer_sha256=PINS["holdfast/model.py"],
                       files={n: ml.digest(files[n]) for n in NAMES[:-1]}))


@dataclass
class Run:
    blob: bytes
    centers: object
    metrics: dict
    recipe: dict

    def summary(self):
        return dict(sha256=ml.digest(self.blob), recipe=self.recipe,
                    correct=self.metrics["correct"], count=self.metrics["count"],
                    confusion=self.metrics["confusion"],
                    files=json.loads(unpack(self.blob)["manifest.json"])["files"])


def build(k, seed, dataset):
    train, test = dataset
    files = provenance()
    centers = ml.fit(train, k, seed)
    metrics = ml.evaluate(test, centers)
    recipe = dict(method=ml.METHOD, k=k, seed=seed, rounds=ml.ROUNDS, scale=ml.SCALE)
    files["recipe.json"] = encode(recipe)
    files["model.json"] = encode(dict(centers=centers.tolist()))
    files["evaluation.json"] = encode(metrics)
    files["manifest.json"] = index(files)
    blob = pack(files)
    if len(blob) > LIMIT:
        raise ValueError("archive.size")
    return Run(blob, centers, metrics, recipe)


def replay(blob, dataset, pin=None):
    if pin is not None and ml.digest(blob) != pin:
        raise ValueError("reference.pin")
    files = unpack(blob)
    if files["manifest.json"] != index(files):
        raise ValueError("manifest.mismatch")
    for name, expected in provenance().items():
        if files[name] != expected:
            raise ValueError("provenance." + name)
    # Only the two bounded recipe integers can influence computation.
    raw = files["recipe.json"]
    if len(raw) > 256:
        raise ValueError("recipe.size")
    try:
        recipe = json.loads(raw.decode("ascii"))
        k, seed = recipe["k"], recipe["seed"]
    except (ValueError, KeyError, TypeError):
        raise ValueError("recipe.invalid") from None
    result = build(k, seed, dataset)
    if result.blob != blob:
        expected = unpack(result.blob)
        name = next(n for n in NAMES if expected[n] != files[n])
        raise ValueError("replay." + name)
    return result
