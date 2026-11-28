# Sheets sample files

All names and figures are invented.

| File | What it exercises |
|---|---|
| `budget-comma.csv` | comma separator, point decimals, ISO dates, a quoted comma, a negative and a large amount |
| `budget-semicolon.csv` | semicolon separator, comma decimals, day/month/year dates |
| `contacts-tricky.csv` | byte-order mark, CRLF lines, leading zeros, `1E5` as a code, a cell starting with `=`, a line break inside a cell, quotes, outer spaces |

## The rules they check

- A value the user did not edit is written back as it was read.
- Text that looks like a number or date but is a code stays text: `00042`,
  `1E5`, `0612345678`.
- **Nothing in a CSV is run as a formula.**
- The separator and decimal mark are shown before opening and can be changed.
  Dates stay as text.
- Saving a CSV keeps its separator, line endings and byte-order mark.

For comparison, LibreOffice's default command-line CSV import turned `00042`
into `42` and `1E5` into `100000`, and ran `=not a formula` as a formula.
