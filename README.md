# machin-sheets

**Sheets** — lists and budgets for people who do not want to learn a
spreadsheet program. It opens and saves Excel (`.xlsx`) and CSV files. One
native binary for Linux, part of
[machin-365](https://github.com/javimosch/machin-365).

**This is an early version (0.1).** Keep your own copy of files that matter.
It has not been tried with Microsoft Excel, and no one outside the project has
used it yet.

![Sheets with a small budget](docs/screenshot.png)

## What it does

- One sheet, up to 20,000 rows and columns A to Z
- Text, numbers, dates, euro amounts, bold, column widths (drag a column's edge)
- Formulas: `+ - * / & %`, comparisons, brackets, cell names and ranges,
  `SUM AVERAGE MIN MAX COUNT ROUND IF`. A misspelled function is pointed out
- Undo and redo, find, cut / copy / paste (also to and from other programs),
  right-click menu
- New, Open, Save, Save as; opening a file from the command line

## CLI (agent-first)

The same binary is the desktop app (`machin-sheets [file.xlsx]`) and a
spec-conformant CLI — verbs run before SDL initializes, so they work
headlessly: **xlsx without Excel**.

```sh
machin-sheets info <file>
machin-sheets export <file> [--range A1:B10] [--csv]
machin-sheets set <file> <cell> <value>     # formulas too: "=SUM(B2:B3)"
machin-sheets guide          # the embedded mental model (JSON or --human)
machin-sheets help-json      # machine-readable command catalog
```

JSON on stdout, typed errors, semantic exit codes
([cli-specs](https://cli-specs.intrane.fr/), conformance 19/19). Values are
computed but unformatted (`1274.9`, not the euro display text). `set` writes
through the same document layer as the app — backup of the original, atomic
save, everything not edited kept byte for byte.

## Looking after your files

- Saving changes only the cells you edited. The rest of an Excel file is kept.
- The first time Sheets overwrites a file, it keeps the one it found as
  `name (original).xlsx` beside it.
- A save is written beside the file and swapped in, so an interrupted save
  leaves the old file whole.
- It asks before closing with unsaved changes, before replacing another file,
  and when the file changed on disk since you opened it.
- If it is killed or crashes, the next start offers your unsaved changes back.
- CSV: you see the columns before opening. Codes such as `00042` or `1E5` stay
  as they are, nothing in the file is run as a formula, and fields you did not
  edit are written back exactly as they were.

## What it does not do

- No sorting yet.
- No charts, pivot tables, macros, images, comments, conditional formatting or
  printing. Only the first sheet of a workbook is shown. Sheets warns you when
  a file has other sheets, charts, pictures or merged cells; for charts,
  pivot tables, macros and pictures, saving them back is **untested**, so work
  on a copy.
- Other functions show `#NAME?`. For a formula already in a file, the result
  the file stored is shown until you change a value.
- After you change values, saved Excel files carry formulas without stored
  results, so that nothing stale is shown. The program that opens them
  calculates them. LibreOffice does; a viewer that cannot calculate would show
  those cells empty.
- Amounts are shown as `1 234,50 €` and dates as `day/month/year`. The
  interface is in English only.
- In a CSV, dates stay as the text you see.

## Install

With machin-365: `machin-365 install sheets`.

Or download `machin-sheets-linux-amd64` (or `-arm64`) from the
[latest release](https://github.com/javimosch/machin-sheets/releases/latest),
check it against `SHA256SUMS.txt`, `chmod +x` it and run it. It needs Ubuntu
22.04 or newer (or a distribution at least as recent) with OpenGL, FreeType,
HarfBuzz, OpenSSL 3 and zlib. To open a file: `machin-sheets path/to/file.xlsx`.

## How it is tested

| What | Command |
|---|---|
| Formulas, documents, Excel and CSV reading and writing | `test/run.sh` |
| The real window, with mouse and keyboard on a virtual display; saved files are read back with Python's own readers | `/usr/bin/python3 -I test/window.py <binary>` |
| Damaged files: each must open or be refused, never crash | `/usr/bin/python3 -I test/damaged.py <binary> good.xlsx` |
| Speed and memory on large files | `/usr/bin/python3 -I test/speed.py <binary> big.xlsx` |
| Memory over a long editing session | `/usr/bin/python3 -I test/soak.py <binary> big.xlsx` |

CI runs the first two. Releases are built on Ubuntu 22.04, run both on the
binary being released, and check that it starts on a clean 22.04 and 24.04.

Measured once for 0.1, on one x86-64 machine with a virtual display, with
workbooks of up to 520,000 cells: opened in under half a second, about 0.7 s
to save (the window does not respond during that time), 140–220 MB of memory
in use and about 410 MB at the highest while saving.

## Build

`ci/toolchain.sh <dir>` builds the compiler
([machin](https://github.com/javimosch/machin)) and fetches the toolkit
([machin-desktop](https://github.com/javimosch/machin-desktop)) at the exact
versions Sheets is tested with; it needs Go and git. Then:

```sh
MACHIN=<dir>/machin MDK_DESKTOP=<dir>/machin-desktop ./build.sh
```

## Licence

MIT
