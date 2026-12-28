"""Structured output on stdout. Status 1 means measured failure, 2 means invalid."""
import argparse
import json
from pathlib import Path
import sys

from . import artifact, gate, model


def main():
    parser = argparse.ArgumentParser(prog="python -m holdfast")
    sub = parser.add_subparsers(dest="command", required=True)
    train = sub.add_parser("train", help="fit and write a new archive")
    train.add_argument("output", type=Path)
    train.add_argument("--k", type=int, default=8)
    train.add_argument("--seed", type=int, default=17)
    check = sub.add_parser("audit", help="retrain both runs and apply release policy")
    check.add_argument("reference", type=Path)
    check.add_argument("candidate", type=Path)
    check.add_argument("--pin", required=True, help="trusted reference archive SHA-256")
    args = parser.parse_args()
    try:
        if args.command == "train":
            run = artifact.build(args.k, args.seed, model.dataset())
            with args.output.open("xb") as f:
                f.write(run.blob)
            result = run.summary()
        else:
            result = gate.audit(gate.read(args.reference), gate.read(args.candidate), args.pin)
    except (OSError, ValueError) as exc:
        error = type(exc).__name__ if isinstance(exc, OSError) else str(exc)
        print(json.dumps(dict(verdict="invalid", error=error)))
        return 2
    print(json.dumps(result, sort_keys=True))
    return int(result.get("verdict") == "block")


if __name__ == "__main__":
    sys.exit(main())
