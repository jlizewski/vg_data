"""vg_data's tools: validate the records, and build a release.

    python tools/vgdata.py validate            # every record checked; exit 1 on any problem
    python tools/vgdata.py build [--out DIR]   # validate, then write DIR/vg_data-<VERSION>.json

Validation: every record matches its schema (schema/), ids are unique and
match their file names, every fact cites at least one source and every
source it cites exists, ranges run low to high, and every source is cited
by something (a warning otherwise).

The release is one JSON file: a "meta" object (dataset and schema versions,
build date, counts) and the records by kind, sorted by id.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import jsonschema
import yaml

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_VERSION = 1
# Record kinds: their directory and schema.
KINDS = {"sources": "source", "taxa": "taxon"}
# The facts of a taxon (each cites sources).
FACTS = ("season", "frost", "light", "days_to_harvest", "spacing_m", "block_spacing_m")
RANGES = {"light": ("min_hours", "ideal_hours"), "days_to_harvest": ("days",),
          "spacing_m": ("in_row", "between_rows"), "block_spacing_m": ("value",)}


def _plain(value):
    """YAML dates as ISO text, so records are plain JSON."""
    if isinstance(value, (dt.date, dt.datetime)):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    return value


def load(root: Path = ROOT) -> dict[str, dict[str, dict]]:
    """Every record, by kind and id. Raises ValueError on a file that isn't a
    mapping or repeats an id."""
    records: dict[str, dict[str, dict]] = {}
    for kind in KINDS:
        records[kind] = {}
        for path in sorted((root / kind).glob("*.yaml")):
            data = _plain(yaml.safe_load(path.read_text(encoding="utf-8")))
            if not isinstance(data, dict):
                raise ValueError(f"{path.relative_to(root)}: not a mapping")
            rid = data.get("id")
            if rid in records[kind]:
                raise ValueError(f"{path.relative_to(root)}: id {rid} repeated")
            records[kind][rid] = {**data, "_file": path.name}
    return records


def problems(records: dict[str, dict[str, dict]], root: Path = ROOT) -> tuple[list[str], list[str]]:
    """(errors, warnings) for the records."""
    errors: list[str] = []
    warnings: list[str] = []
    schemas = {kind: json.loads((root / "schema" / f"{name}.schema.json").read_text(encoding="utf-8"))
               for kind, name in KINDS.items()}
    cited: set[str] = set()
    for kind, by_id in records.items():
        validator = jsonschema.Draft202012Validator(schemas[kind])
        for rid, rec in by_id.items():
            where = f"{kind}/{rec['_file']}"
            body = {k: v for k, v in rec.items() if k != "_file"}
            for e in sorted(validator.iter_errors(body), key=lambda e: list(e.path)):
                path = "/".join(str(p) for p in e.path) or "(record)"
                errors.append(f"{where}: {path}: {e.message}")
            if rec["_file"] != f"{rid}.yaml":
                errors.append(f"{where}: the file should be named {rid}.yaml")
            if kind != "taxa":
                continue
            for fact in FACTS:
                value = rec.get(fact)
                if not isinstance(value, dict):
                    continue
                for s in value.get("sources", []):
                    cited.add(s)
                    if s not in records["sources"]:
                        errors.append(f"{where}: {fact}: no source {s} (sources/{s}.yaml)")
                for field in RANGES.get(fact, ()):
                    r = value.get(field)
                    if isinstance(r, list) and len(r) == 2 and r[0] > r[1]:
                        errors.append(f"{where}: {fact}/{field}: {r} runs high to low")
    for sid in records["sources"]:
        if sid not in cited:
            warnings.append(f"sources/{sid}.yaml: cited by nothing")
    return errors, warnings


def build(records: dict[str, dict[str, dict]], version: str, today: dt.date | None = None) -> dict:
    """The release: meta and the records, without their file names."""
    today = today or dt.date.today()
    out: dict = {
        "meta": {
            "dataset": "vg_data",
            "dataset_version": version,
            "schema_version": SCHEMA_VERSION,
            "built": today.isoformat(),
            "license": "CC-BY-4.0",
            "counts": {kind: len(by_id) for kind, by_id in records.items()},
        }
    }
    for kind, by_id in records.items():
        out[kind] = [{k: v for k, v in by_id[rid].items() if k != "_file"} for rid in sorted(by_id)]
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate")
    b = sub.add_parser("build")
    b.add_argument("--out", type=Path, default=ROOT / "dist")
    args = parser.parse_args(argv)
    try:
        records = load()
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    errors, warnings = problems(records)
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    for e in errors:
        print(f"error: {e}", file=sys.stderr)
    counts = ", ".join(f"{len(v)} {k}" for k, v in records.items())
    if errors:
        print(f"{len(errors)} problems in {counts}", file=sys.stderr)
        return 1
    if args.command == "validate":
        print(f"ok: {counts}")
        return 0
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / f"vg_data-{version}.json"
    path.write_text(json.dumps(build(records, version), indent=1, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    print(f"{path} ({counts}, {path.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
