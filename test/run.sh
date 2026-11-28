#!/usr/bin/env bash
# unit tests: everything but the window. MACHIN=/path/to/machin
set -euo pipefail
cd "$(dirname "$0")/.."
M="${MACHIN:-machin}"
export MFL_ARENA_WARN_MB=0
export T="${T:-$(mktemp -d)}"
"$M" test app/formula.src test/formula_test.src
"$M" test app/engine.src app/styles.src app/package.src app/csv.src app/formula.src app/doc.src test/doc_test.src
"$M" test app/engine.src app/styles.src app/package.src app/csv.src app/formula.src app/doc.src test/csv_test.src
