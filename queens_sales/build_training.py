"""Rebuild the A4 labelled table from the course source files."""

import argparse
import csv
import json
import re
from bisect import bisect_left
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from io import TextIOWrapper
from pathlib import Path
from statistics import median
from zipfile import ZipFile

from openpyxl import load_workbook
from openpyxl.utils.datetime import from_excel

from .features import FEATURE_NAMES, RAW_FEATURE_FIELDS, build_features


HOLDOUT_START = date(2025, 7, 1)
ELIGIBLE_CATEGORIES = {"01", "02", "03"}
SALES_COLUMNS = ("BOROUGH", "BLOCK", "LOT", "BUILDING CLASS CATEGORY", "SALE PRICE", "SALE DATE")
TABLE_COLUMNS = ("bbl", "sale_date", "label", *FEATURE_NAMES)
EXPECTED_COUNTS = {
    "joined_2025": 7908,
    "labelled_2025": 7894,
    "development_rows": 3750,
    "development_positive": 2030,
    "holdout_rows": 4144,
    "holdout_positive": 2200,
}
EXAMPLE_BBL = "4009490034"


@dataclass(frozen=True)
class Sale:
    bbl: str
    sold_on: date
    price: Decimal


def bbl_from_parts(borough: object, block: object, lot: object) -> str:
    return f"{int(borough):01d}{int(block):05d}{int(lot):04d}"


def sales_from_workbook(path: Path, year: int) -> list[Sale]:
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        rows = book.worksheets[0].iter_rows(min_row=7, values_only=True)
        header = {str(value).strip(): index for index, value in enumerate(next(rows))}
        missing = set(SALES_COLUMNS) - header.keys()
        if missing:
            raise ValueError(f"{path.name} is missing sales columns {sorted(missing)}")
        sales = []
        for row in rows:
            borough, block, lot, category, price_value, sold = (row[header[name]] for name in SALES_COLUMNS)
            if str(category)[:2] not in ELIGIBLE_CATEGORIES or str(borough) != "4" or price_value is None:
                continue
            price = Decimal(str(price_value))
            if price < 10_000:
                continue
            if isinstance(sold, (float, int)):
                sold = from_excel(sold, book.epoch)
            sold_on = sold.date() if isinstance(sold, datetime) else date.fromisoformat(str(sold))
            if sold_on.year != year:
                raise ValueError(f"Unexpected sale date {sold_on} in {path.name}")
            sales.append(Sale(bbl_from_parts(borough, block, lot), sold_on, price))
        return sales
    finally:
        book.close()


def lots_from_pluto(path: Path, needed_bbls: set[str]) -> dict[str, dict[str, str]]:
    lots = {}
    with ZipFile(path) as archive, archive.open("pluto_24v2.csv") as source:
        rows = csv.DictReader(TextIOWrapper(source, encoding="utf-8-sig"))
        for row in rows:
            if row["borough"] != "QN" or not re.fullmatch(r"[0-9]{5}", row["zipcode"]):
                continue
            if row["zipcode"] == "00000":
                continue
            bbl = bbl_from_parts(row["borocode"], row["block"], row["lot"])
            if bbl not in needed_bbls:
                continue
            if row["version"] != "24v2" or bbl in lots:
                raise ValueError(f"Unexpected PLUTO version or duplicate tax lot for {bbl}")
            lots[bbl] = {name: row[name] for name in (*RAW_FEATURE_FIELDS, "address")}
    return lots


def documented_exclusions(path: Path, all_sales: set[Sale]) -> dict[Sale, str]:
    exclusions = {}
    with path.open(newline="", encoding="utf-8-sig") as source:
        for row in csv.DictReader(source):
            sale = Sale(row["bbl"], date.fromisoformat(row["sale_date"]), Decimal(row["sale_price"]))
            evidence = row["evidence"].strip()
            if sale not in all_sales or not evidence or sale in exclusions:
                raise ValueError(f"Unmatched sale, duplicate, or missing evidence in {path.name}: {sale}")
            exclusions[sale] = evidence
    return exclusions


def label_against_history(sale: Sale, history: list[tuple[date, Decimal]]) -> int | None:
    """Use sorted same-ZIP sales, including the anniversary but excluding the sale day."""
    anniversary = sale.sold_on.replace(year=sale.sold_on.year - 1)
    start = bisect_left(history, (anniversary,))
    end = bisect_left(history, (sale.sold_on,))
    if end - start < 20:
        return None
    return int(sale.price > median(price for _, price in history[start:end]))


def labelled_rows(sales: Iterable[Sale], lots: dict[str, dict[str, str]]) -> tuple[list[dict], dict]:
    sales = sorted(sales, key=lambda sale: (sale.sold_on, sale.bbl, sale.price))
    history = defaultdict(list)
    for sale in sales:
        history[lots[sale.bbl]["zipcode"]].append((sale.sold_on, sale.price))

    rows = []
    counts = Counter({key: 0 for key in EXPECTED_COUNTS})
    for sale in sales:
        if sale.sold_on.year != 2025:
            continue
        counts["joined_2025"] += 1
        lot = lots[sale.bbl]
        label = label_against_history(sale, history[lot["zipcode"]])
        if label is None:
            continue
        counts["labelled_2025"] += 1
        period = "development" if sale.sold_on < HOLDOUT_START else "holdout"
        counts[f"{period}_rows"] += 1
        counts[f"{period}_positive"] += label
        rows.append({"bbl": sale.bbl, "sale_date": sale.sold_on, "label": label, **build_features(lot, sale.sold_on)})
    return rows, dict(counts)


def build(raw_dir: Path, output_dir: Path, exclusion_file: Path | None = None) -> dict:
    sales = [sale for year in (2024, 2025) for sale in sales_from_workbook(raw_dir / f"{year}_queens.xlsx", year)]
    lots = lots_from_pluto(raw_dir / "nyc_pluto_24v2_csv.zip", {sale.bbl for sale in sales})
    joined = [sale for sale in sales if sale.bbl in lots]
    rows, reference_counts = labelled_rows(joined, lots)
    if reference_counts != EXPECTED_COUNTS:
        raise ValueError(f"Published source checks failed. Expected {EXPECTED_COUNTS}; observed {reference_counts}.")

    exclusions = documented_exclusions(exclusion_file, set(joined)) if exclusion_file else {}
    counts = reference_counts
    if exclusions:
        rows, counts = labelled_rows((sale for sale in joined if sale not in exclusions), lots)
    development = [row for row in rows if row["sale_date"] < HOLDOUT_START]
    example = next((row for row in development if row["bbl"] == EXAMPLE_BBL), None)
    if example is None:
        example = development[0]
    example_record = {
        "bbl": example["bbl"],
        "sale_date": example["sale_date"].isoformat(),
        "lot": lots[example["bbl"]],
        "features": {name: example[name] for name in FEATURE_NAMES},
    }
    report = {
        "reference_counts": reference_counts,
        "actual_counts": counts,
        "confirmed_exclusions": [
            {"bbl": sale.bbl, "sale_date": sale.sold_on.isoformat(), "evidence": evidence}
            for sale, evidence in exclusions.items()
        ],
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "training.csv").open("w", newline="", encoding="utf-8") as destination:
        writer = csv.DictWriter(destination, fieldnames=TABLE_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (output_dir / "example-input.json").write_text(json.dumps(example_record, indent=2) + "\n", encoding="utf-8")
    (output_dir / "build-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/processed"))
    parser.add_argument("--confirmed-multi-lot", type=Path, help="Optional CSV with bbl, sale_date, sale_price, evidence")
    args = parser.parse_args()
    report = build(args.raw_dir, args.out_dir, args.confirmed_multi_lot)
    counts = report["actual_counts"]
    print(f"{counts['joined_2025']:,} joined 2025 sales, {counts['labelled_2025']:,} labelled")
    for period in ("development", "holdout"):
        count = counts[f"{period}_rows"]
        share = counts[f"{period}_positive"] / count
        print(f"{period.title()}: {count:,} rows, {share:.1%} positive")
    print(f"Wrote the training table and checks to {args.out_dir}")


if __name__ == "__main__":
    main()
