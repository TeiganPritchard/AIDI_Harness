# PLUTO 24v2 fields used in A3

Field names were checked against `pluto_24v2.csv`. Units and meanings come from the May 2024 `pluto_datadictionary.pdf` in the same archive. The [glossary](../GLOSSARY.md) has the project's rules for eligibility, labels and comparisons. [Official PLUTO 24v2 archive](https://s-media.nyc.gov/agencies/dcp/assets/files/zip/data-tools/bytes/pluto/nyc_pluto_24v2_csv.zip)

| CSV field | Meaning and project use | Dictionary page |
| --- | --- | --- |
| `address` | Recorded tax-lot address. Match it to one lot for a request. A lot can have additional addresses. | 13 |
| `bbl` | Ten-digit borough, block and lot identifier. Use it for joins and traceability. The CSV can represent it with a decimal suffix. | 39 |
| `lotarea` | Total tax-lot area in square feet. Check unusual values before treating them as invalid. | 21 |
| `bldgarea` | Total building floor area in square feet. This generally represents gross space. The dictionary identifies an exception for condominiums. | 22 |
| `unitsres` | Number of residential units on the lot. Zero can indicate a lot with no residential units. | 29 |
| `yearbuilt` | Year construction was completed. Derive age using the proposed sale year, and treat zero, missing or future years as missing age. Some years are approximate. | 35 |
| `zipcode` | Five-character ZIP for an address on the lot. Use the PLUTO ZIP for comparison windows and as a feature. A lot can have addresses with different ZIPs. | 10 |
| `bldgclass` | Two-character code describing the main use of structures on a lot. Use the PLUTO code as a feature. The sales workbook's `BUILDING CLASS CATEGORY` supplies the eligibility filter. | 18 |
