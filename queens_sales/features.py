"""Shared feature logic used by training and, later, prediction."""

from collections.abc import Mapping
from datetime import date
from math import isfinite


FEATURE_NAMES = ("lotarea", "bldgarea", "unitsres", "building_age", "zipcode", "bldgclass")
CATEGORICAL_FEATURES = ("zipcode", "bldgclass")
RAW_FEATURE_FIELDS = ("lotarea", "bldgarea", "unitsres", "yearbuilt", "zipcode", "bldgclass")


def nonnegative_number(value: object) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (ValueError, TypeError):
        return None
    return number if isfinite(number) and number >= 0 else None


def build_features(lot: Mapping[str, object], sale_date: date) -> dict[str, float | str | None]:
    """Return the unscaled, ordered A3 inputs from a raw PLUTO lot and date."""
    year = nonnegative_number(lot["yearbuilt"])
    age = (
        sale_date.year - int(year)
        if year is not None and year.is_integer() and 0 < year <= sale_date.year
        else None
    )
    return {
        "lotarea": nonnegative_number(lot["lotarea"]),
        "bldgarea": nonnegative_number(lot["bldgarea"]),
        "unitsres": nonnegative_number(lot["unitsres"]),
        "building_age": age,
        "zipcode": str(lot["zipcode"] or "").strip() or "UNKNOWN",
        "bldgclass": str(lot["bldgclass"] or "").strip().upper() or "UNKNOWN",
    }
