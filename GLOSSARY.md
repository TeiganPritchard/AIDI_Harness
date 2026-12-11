# Project glossary

These terms follow the [A3 supported track](https://github.com/bipin-a/aidi-1100-2026/blob/main/Assignments/Assignment3.md). Refine them when a decision changes what a term means in the project.

| Term | Meaning |
| --- | --- |
| BBL | Borough, block and lot. The tax-lot key used to join the sales data to PLUTO. |
| PLUTO 24v2 | The May 2024 snapshot of New York City's tax lots. It supplies each lot's ZIP and property fields for the project. |
| Eligible sale | A Queens sale in categories `01`–`03`, with recorded price at least $10,000, and a matching PLUTO lot with a valid ZIP. |
| Comparison window | The twelve months before a sale, through the previous calendar day. Comparable sales are eligible sales in the same PLUTO ZIP. 2024 sales provide early history for 2025 targets. |
| Above-median label | For a 2025 sale with at least 20 comparison sales, `1` means its price exceeds their median. A price at or below the median earns `0`. Sales with fewer than 20 comparisons are skipped. |
| Training row | One genuine eligible 2025 sale with enough comparison sales to assign a label. Distinct sales of the same lot stay separate because the sale date and comparison sales can change. |
| Prediction input | A Queens property address and proposed sale date. Look up the lot first, then derive features from information available by that date. |
| Holdout | July–December 2025, reserved for one final evaluation after model selection. January–June 2025 is for development. |
| Feature parity | The saved A4 example produces the same ordered feature values when A5 invokes the shared feature module. |
