#!/usr/bin/env bash
# check-starts.sh <binary> — the app must open its window and stay up on every
# Ubuntu we support, using only that system's own libraries.
set -euo pipefail
bin="$(readlink -f "${1:?usage: check-starts.sh <binary>}")"
for image in ubuntu:22.04 ubuntu:24.04; do
    echo "== $image"
    docker run --rm -v "$bin:/app:ro" "$image" bash -c '
        { apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq \
            libfreetype6 libharfbuzz0b libgl1 libgl1-mesa-dri libssl3 zlib1g \
            fonts-dejavu-core xvfb xauth; } >/dev/null 2>&1 || exit 90
        mkdir /tmp/home
        code=0
        HOME=/tmp/home timeout 10 xvfb-run -a /app >/tmp/out 2>&1 || code=$?
        cat /tmp/out
        # "ready" is printed after the first frame; 124 = still running when stopped
        grep -qx ready /tmp/out && [ "$code" -eq 124 ] || { echo "exit $code"; exit 1; }
        # the CLI surface must answer with no display at all — and round-trip
        # real data: a CSV written in shell must read back through the binary
        vout=$(HOME=/tmp/home /app version) || { echo "cli version exit $?"; exit 1; }
        echo "$vout" | grep -q "\"ok\":true" || { echo "cli version bad: $vout"; exit 1; }
        printf "a,b\n1,2\n" > /tmp/home/t.csv
        xout=$(HOME=/tmp/home /app export /tmp/home/t.csv --csv) || { echo "cli export exit $?"; exit 1; }
        echo "$xout" | grep -q "^1,2$" || { echo "cli export bad: $xout"; exit 1; }
        HOME=/tmp/home /app info /tmp/home/missing.xlsx 2>/dev/null; rc=$?
        [ "$rc" -eq 92 ] || { echo "cli missing-file exit $rc, want 92"; exit 1; }
        echo "cli smoke ok"
    ' || { echo "::error::the app did not start on $image (90: the check could not be set up)"; exit 1; }
done
