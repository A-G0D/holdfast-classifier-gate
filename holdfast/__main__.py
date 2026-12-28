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
    serve = sub.add_parser("serve", help="review runs on loopback")
    serve.add_argument("reference", type=Path)
    serve.add_argument("--pin", required=True)
    serve.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    try:
        if args.command == "serve":
            from .server import create
            if not 0 <= args.port <= 65535:
                raise ValueError("port.invalid")
            with create(gate.read(args.reference), args.pin, args.port) as httpd:
                print("http://" + httpd.host, flush=True)
                try:
                    httpd.serve_forever()
                except KeyboardInterrupt:
                    pass
            return 0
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
