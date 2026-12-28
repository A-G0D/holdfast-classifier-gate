# Holdfast archive profile 1

This version deliberately supports one task and one executable trainer
already installed in the verifier. There is no model loader or plug-in
mechanism. An external producer can implement this contract or import
`holdfast.artifact.build(k, seed, holdfast.model.dataset()).blob`. Training
inputs and source files must retain their original LF bytes.

## Wire format

At most 131072 bytes. Use the reference writer `artifact.pack` for exact
interoperability. ZIP32, stored, one disk, ordered members below. Each uses
the Python 3.12 ZipInfo defaults with the given ASCII filename, 1980-01-01
00:00:00, Unix system 3, mode 0100644 shifted left 16, create and extract
version 20, no flags, extras, descriptor, comments, prepended or trailing
bytes. CRC and sizes are present in each local header. Central records must
match. JSON uses ASCII, lexically sorted keys, compact comma and colon
separators, decimal integers and no trailing newline. All fields are required.
Additional content changes the canonical bytes and fails verification.

| Ordered name | Contents |
| --- | --- |
| LICENSE | Exact source MIT text |
| NOTICE | Exact data attribution, source URL and license notice |
| data.json | classes 10, doi 10.24432/C50P49, features 64, license CC-BY-4.0, range [0,16] |
| split.json | method uci-writer-independent, train and test objects with file, rows, sha256 |
| recipe.json | method digit-prototypes-v1, k 1–32, seed 0–2147483647, rounds 8, scale 8 |
| model.json | centers as a 10k by 64 integer array in class-major order, values 0–128 |
| evaluation.json | confusion with truth rows and predicted columns, correct, count, predictions in test order |
| manifest.json | schema holdfast/1, source_license MIT, trainer_sha256 for holdfast/model.py, files mapping each other name to its SHA-256 |

Digests are lowercase hexadecimal over exact file bytes. See `model.TRAIN`
and `model.TEST` for the approved hashes of optdigits.tra (3823 rows) and
optdigits.tes (1797). They reference local immutable content. The original
CSV files ship in the source archive. Each has 64 integer block counts and
a final class label. UCI reports 30 training and 13 different test writers.
Writer IDs are unavailable in the processed rows. Tests check feature-vector
disjointness in addition to pinning this documented split.

## Deterministic computation

Multiply features by eight. For each digit, sort training rows by SHA-256
of ASCII decimal seed, slash, absolute zero-based decimal training row,
without padding. Take the first k points as initial centers. Perform eight
Lloyd iterations per digit. Assign by minimum squared Euclidean distance,
breaking ties by the earliest center. Replace each nonempty center by its
coordinate means rounded half up. Keep empty centers unchanged. Concatenate
groups from zero through nine and classify each test digit by the class
of its nearest center with the same tie rule. Integer arithmetic removes
floating-point reduction drift. Raw row IDs in the report start at one.

The report records both digests, recipes, per-file hashes, confusion matrices,
accuracy change, changed predictions, failure codes, runtime and timing.
Warm each model three times. For pair i from 0 to 16 take 256 consecutive
test rows starting at (256i) mod 1542. Time predict alone with perf_counter_ns,
alternating which runs first, reference first for even i. Store each pair in
reference, candidate order regardless of execution order. Compare the median
of the 17 ratios using exact rational arithmetic. The displayed marginal
medians need not divide to this value. Input scaling, training, JSON and
transport are excluded. Timing is measured anew and is outside the replay
identity. The report is unsigned and should be regenerated for enforcement.

## Trust boundary

Trust the local program, runtime, policy and independently approved baseline
pin. Only the candidate archive is untrusted. The reader advances through
eight bounded local headers and compares a canonical rebuild before any JSON
parse. It never extracts, inflates or executes archive members. It parses
only the recipe (at most 256 bytes), requires exact integer types and bounds
before training, and reproduces all other content locally. Rehashing a false
claim cannot make it replay. No paths, URLs, asserted timing or executable
objects from a run are followed. Digests establish consistency with approved
bytes. They cannot establish author identity, legal ownership, how a seed
was chosen, or independence from previous test-set tuning.

The UI is for one operator on a trusted loopback machine. It requires the
exact numeric host and same-origin POSTs, restricts content type and size,
serves only three static resources, and serializes audits. It holds uploads
in memory and writes no server-side reports. Do not expose the server on a
network. It supplies neither multi-user authentication nor flood protection.
