"""Conservative, local Queens street-address matching; no external geocoder."""

import re


STREET_WORDS = {"STREET": "ST", "AVENUE": "AVE", "ROAD": "RD", "BOULEVARD": "BLVD",
                "DRIVE": "DR", "COURT": "CT", "PLACE": "PL", "LANE": "LN",
                "PARKWAY": "PKWY", "TERRACE": "TER"}


def normalize_street(address: str) -> str:
    """Keep house-number hyphens; standardize case, spacing, periods and street words."""
    if not isinstance(address, str) or not address.strip():
        raise ValueError("Address must be nonempty text.")
    if "," in address or any(char in address for char in "\r\n\x00"):
        raise ValueError("Stored address must be one street address without a locality suffix.")
    words = address.upper().replace(".", "").split()
    if not words:
        raise ValueError("Address must contain street text.")
    return " ".join(STREET_WORDS.get(word, word) for word in words)


def parse_address(address: str, zipcode: str | None = None) -> tuple[str, str | None]:
    if not isinstance(address, str):
        raise ValueError("Address must be text.")
    parts = address.split(",")
    street = normalize_street(parts[0])
    embedded_zip = None
    if len(parts) > 1:
        suffix = " ".join(" ".join(part.upper().split()) for part in parts[1:]).strip()
        match = re.fullmatch(r"(?:(?:QUEENS|QN)(?: (?:NY|NEW YORK))?|NY|NEW YORK)?(?: ?([0-9]{5}))?", suffix)
        if not match or not suffix:
            raise ValueError("Supported locality suffixes are Queens, NY and a five-digit ZIP.")
        embedded_zip = match.group(1)
    if zipcode is not None and (not isinstance(zipcode, str) or not re.fullmatch(r"[0-9]{5}", zipcode) or zipcode == "00000"):
        raise ValueError("ZIP must be a nonzero five-digit string.")
    if embedded_zip == "00000":
        raise ValueError("ZIP must be a nonzero five-digit string.")
    if embedded_zip and zipcode and embedded_zip != zipcode:
        raise ValueError("The supplied ZIP conflicts with the address ZIP.")
    return street, zipcode or embedded_zip
