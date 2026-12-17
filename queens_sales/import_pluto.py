"""Import validated Queens PLUTO 24v2 lots into a deterministic serving CSV."""

import argparse
import csv
import json
import math
import re
from collections import Counter
from contextlib import contextmanager
from decimal import Decimal, InvalidOperation
from hashlib import file_digest
from io import TextIOWrapper
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile

from .addressing import normalize_street


PLUTO_VERSION = "24v2"
SCHEMA_VERSION = 1
NUMERIC_FIELDS = ("lotarea", "bldgarea", "unitsres", "yearbuilt")
SOURCE_FIELDS = ("bbl", "borough", "address", "zipcode", *NUMERIC_FIELDS, "bldgclass", "version")
CLEAN_FIELDS = ("bbl", "address", "normalized_address", "zipcode", *NUMERIC_FIELDS, "bldgclass", "pluto_version")
REJECT_FIELDS = ("source_row", "bbl", "reason", "record_json")
DEFAULT_OUTPUT = Path("data/serving")


@contextmanager
def staging_directory(output_dir: Path):
    # Windows Python 3.13 TemporaryDirectory uses private ACLs. Moving its files
    # preserves those ACLs and can block the user's normal Uvicorn process.
    # A normal child directory inherits the serving directory's permissions.
    staging = output_dir / f".pluto-import-{uuid4().hex}"
    staging.mkdir()
    try:
        yield staging
    finally:
        for filename in ("lots.csv", "rejects.csv", "manifest.json"):
            (staging / filename).unlink(missing_ok=True)
        staging.rmdir()


def checksum(path: Path) -> str:
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


@contextmanager
def source_stream(path: Path):
    if path.suffix.lower() == ".zip":
        with ZipFile(path) as archive, archive.open("pluto_24v2.csv") as source:
            yield TextIOWrapper(source, encoding="utf-8-sig", newline="")
    else:
        with path.open(encoding="utf-8-sig", newline="") as source:
            yield source


def valid_bbl(value: str) -> str:
    try:
        number = Decimal(value)
        if not number.is_finite() or number != number.to_integral_value():
            raise ValueError("BBL must be an integer, allowing the source's zero decimal suffix.")
        # Validate digit length before converting unusually large input to an int.
        if not Decimal(4_000_000_000) <= number <= Decimal(4_999_999_999):
            raise ValueError("BBL must have ten digits and Queens borough prefix 4.")
        return str(int(number))
    except (InvalidOperation, TypeError) as error:
        raise ValueError("BBL is not a parseable Queens lot identifier.") from error


def numeric_value(value: str, name: str) -> str:
    if value == "":
        return ""
    try:
        number = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{name} must be numeric or empty.") from error
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{name} must be finite and nonnegative.")
    if name in ("unitsres", "yearbuilt") and not number.is_integer():
        raise ValueError(f"{name} must be an integer or empty.")
    return str(int(number)) if number.is_integer() else repr(number)


def clean_record(row: dict) -> dict[str, str]:
    if any(row.get(name) is None for name in SOURCE_FIELDS) or None in row:
        raise ValueError("Record has missing or extra CSV values.")
    fields = {name: str(row[name]).strip() for name in SOURCE_FIELDS}
    if fields["borough"] != "QN":
        raise ValueError("Lot is not in Queens.")
    if fields["version"] != PLUTO_VERSION:
        raise ValueError("PLUTO version must be 24v2.")
    bbl = valid_bbl(fields["bbl"])
    if not re.fullmatch(r"[0-9]{5}", fields["zipcode"]) or fields["zipcode"] == "00000":
        raise ValueError("zipcode must be a nonzero five-digit ZIP.")
    normalized = normalize_street(fields["address"])
    building_class = fields["bldgclass"].upper()
    if not re.fullmatch(r"[A-Z][A-Z0-9]", building_class):
        raise ValueError("bldgclass must be a two-character PLUTO building class.")
    return {"bbl": bbl, "address": fields["address"], "normalized_address": normalized,
            "zipcode": fields["zipcode"],
            **{name: numeric_value(fields[name], name) for name in NUMERIC_FIELDS},
            "bldgclass": building_class, "pluto_version": PLUTO_VERSION}


def import_pluto(source_path: Path, output_dir: Path = DEFAULT_OUTPUT) -> dict:
    source_path, output_dir = Path(source_path), Path(output_dir)
    targets = [output_dir / name for name in ("lots.csv", "rejects.csv", "manifest.json")]
    if source_path.resolve() in [target.resolve() for target in targets]:
        raise ValueError("The import source cannot be one of its output files.")
    source_hash = checksum(source_path)
    accepted, provenance, conflicts = {}, {}, set()
    counts = Counter(source_rows=0, skipped_other_borough=0, identical_duplicates=0)
    rejects = []

    def reject(number, raw, reason):
        rejects.append({"source_row": number, "bbl": raw.get("bbl", ""), "reason": reason,
                        "record_json": json.dumps(raw, ensure_ascii=False)})

    with source_stream(source_path) as source:
        reader = csv.DictReader(source)
        if reader.fieldnames is None or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError("CSV requires a header with unique column names.")
        missing = set(SOURCE_FIELDS) - set(reader.fieldnames)
        if missing:
            raise ValueError(f"PLUTO source is missing required columns: {sorted(missing)}")
        for number, raw in enumerate(reader, start=2):
            counts["source_rows"] += 1
            if str(raw.get("borough", "")).strip() in ("MN", "BX", "BK", "SI"):
                counts["skipped_other_borough"] += 1
                continue
            try:
                clean = clean_record(raw)
            except ValueError as error:
                reject(number, raw, str(error))
                continue
            bbl = clean["bbl"]
            if bbl in conflicts:
                reject(number, raw, "Conflicting duplicate BBL; all records for this BBL are excluded.")
            elif bbl in accepted:
                if accepted[bbl] == clean:
                    counts["identical_duplicates"] += 1
                else:
                    original_number, original_raw = provenance.pop(bbl)
                    reject(original_number, original_raw, "Conflicting duplicate BBL; all records for this BBL are excluded.")
                    reject(number, raw, "Conflicting duplicate BBL; all records for this BBL are excluded.")
                    del accepted[bbl]
                    conflicts.add(bbl)
            else:
                accepted[bbl] = clean
                provenance[bbl] = (number, {name: raw[name] for name in SOURCE_FIELDS})
    if not accepted:
        raise ValueError("No valid Queens lots; existing serving outputs were not replaced.")
    if checksum(source_path) != source_hash:
        raise ValueError("Source changed during the import; outputs were not replaced.")
    output_dir.mkdir(parents=True, exist_ok=True)
    with staging_directory(output_dir) as staging:
        for filename, fields, records in (
            ("lots.csv", CLEAN_FIELDS, (accepted[key] for key in sorted(accepted))),
            ("rejects.csv", REJECT_FIELDS, sorted(rejects, key=lambda r: r["source_row"]))):
            with (staging / filename).open("w", encoding="utf-8", newline="") as target:
                writer = csv.DictWriter(target, fieldnames=fields, lineterminator="\n")
                writer.writeheader()
                writer.writerows(records)
        manifest = {"schema_version": SCHEMA_VERSION, "pluto_version": PLUTO_VERSION,
                    "source_name": source_path.name, "source_sha256": source_hash,
                    **dict(counts), "clean_rows": len(accepted), "rejected_rows": len(rejects),
                    "conflicting_bbls": len(conflicts), "columns": list(CLEAN_FIELDS),
                    "lots_sha256": checksum(staging / "lots.csv"), "rejects_sha256": checksum(staging / "rejects.csv")}
        (staging / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        # Build before publishing. Commit the manifest last; readers reject a mismatched bundle.
        for filename in ("lots.csv", "rejects.csv", "manifest.json"):
            (staging / filename).replace(output_dir / filename)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", type=Path, default=Path("data/raw/nyc_pluto_24v2_csv.zip"))
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    result = import_pluto(args.source, args.output_dir)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
