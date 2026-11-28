#!/usr/bin/env bash
# build.sh [out] — needs machin and a machin-desktop checkout, at the versions
# in ci/toolchain.sh.
set -euo pipefail
cd "$(dirname "$0")"
out="${1:-$PWD/build/machin-sheets}"
mkdir -p "$(dirname "$out")"
MACHIN="${MACHIN:-machin}" "${MDK_DESKTOP:-$HOME/ai/machin-desktop}/mdk" build app -o "$out"
