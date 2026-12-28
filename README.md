# Holdfast

A local release gate for integer prototype classifiers. It reconstructs the
trained model and every test prediction, checks provenance and applies a
paired quality and latency policy. The command line and browser share the
same verifier. All training, evaluation and review work offline.

## A first audit

Use Python 3.12 and NumPy 2.3.5, the tested versions. Run from the extracted
source directory. If NumPy is missing, install the pinned dependency from a
trusted package source. Data is already included.

```sh
mkdir runs
python3 -m holdfast train runs/reference.zip
python3 -m holdfast train runs/candidate.zip --k 9
pin=0f4021e5316e7c583190a81eaece5e5f9d6cb23db3ac1753d00dd326bd1412f5
python3 -m holdfast audit runs/reference.zip runs/candidate.zip --pin "$pin" > decision.json
python3 -m holdfast serve runs/reference.zip --pin "$pin"
```

Visit http://127.0.0.1:8765 on the server machine. The initial example trains
nine prototypes per digit. Import a candidate ZIP, select Changes to filter
new errors or fixes, and inspect the paired timings and provenance. Download
JSON saves the result of that audit. Run again remeasures inference. Stop the
server with Ctrl+C. The companion evidence package includes the four ready
to import run ZIPs. Use the inner ZIPs individually.

The pin above identifies the eight-prototype, seed 17 reference. For another
reference, approve its digest through a trusted process before configuring
the gate. The browser pins its reference at startup and retrains candidates
for each review. Example controls use seed 17 even with a custom reference.

## Automation

Training creates a new file exclusively. Supply --k from 1 to 32 and --seed
from 0 to 2147483647. Each train or audit operation emits JSON on stdout.
Use the audit exit code in CI. Only 0 authorizes a release. Code 1 means a
verified run failed a threshold. Code 2 indicates invalid input or an
operational error such as missing data. Treat any other failure as an
incomplete audit. Argument errors use argparse diagnostics on stderr.

| Gate | Required value |
| --- | --- |
| Reference | SHA-256 equals the operator pin |
| Provenance | Approved trainer, MIT terms, CC BY 4.0 attribution, dataset and split |
| Replay | Every byte matches an independent local reconstruction |
| Test accuracy | At least 94% and at most 1 percentage point below reference |
| Recall | No digit loses more than 5 percentage points |
| Warm inference | Median paired candidate/reference time at most 1.50× |

These choices are illustrative release budgets for this dataset. They were
chosen with visibility into the seed 17 example results. The twenty additional
seed comparisons use the fixed budgets. All models fit only training writers.
The same test writers appear in repeated comparisons. Results describe this
split and host, with no claim of a population false-alarm rate. Near a timing
limit, inspect raw observations and reproduce under controlled load.

## Reproduce checks

```sh
python3 -m unittest discover -v
python3 -m tests.browser
python3 -m tests.benchmark fresh-evidence
```

Browser testing additionally uses Playwright 1.62.0 and a locally installed
Chromium executable on PATH (tested with Chromium 156). No browser download
is needed on the tested cloud machine. The benchmark requires a new directory.
It launches fresh CLI processes for four cases and compares an uncompressed
one-nearest-neighbor accuracy baseline. It then runs three comparisons per
seed for seeds 101–120, rotating case order. Each unchanged run is rebuilt
independently. A reduction to one center must trigger accuracy loss and an
expansion to 32 must trigger latency loss. All 60 outcomes and the four CLI
cases must match expectations for exit 0. Timing results naturally vary.
No simulated delays or fabricated metric edits are used for the benchmark.

See [FORMAT.md](FORMAT.md) for the independent artifact contract and threat
model. See [NOTICE](NOTICE) for data attribution and [LICENSE](LICENSE) for
the original AI-generated implementation. No external project code or
private experiment metadata is needed.
