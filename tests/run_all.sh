#!/bin/bash
# Runs every AI-match test suite against a local copy of the site.
# Usage: tests/run_all.sh            (all suites)
#        tests/run_all.sh gy_test.py (one suite)
# Exit code 0 only when every suite passes. Needs: python3, playwright (pip install playwright && playwright install chromium).
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/tests"
mkdir -p out out/game
PORT=8787
python3 -m http.server "$PORT" --directory "$ROOT" >/tmp/mtg-test-server.log 2>&1 &
SRV=$!
trap 'kill $SRV 2>/dev/null' EXIT
sleep 1
SUITES=("$@")
if [ ${#SUITES[@]} -eq 0 ]; then
  # Every *_test.py in this folder runs automatically (game_test first, the long soak last), so new tests are never left out
  SUITES=(game_test.py $(ls *_test.py | grep -v "^game_test.py$" | sort) soak.py)
fi
FAILED=()
for s in "${SUITES[@]}"; do
  OUTF="out/${s%.py}.log"
  timeout 240 python3 "$s" >"$OUTF" 2>&1
  CODE=$?
  if [ $CODE -ne 0 ] || grep -qE "^FAIL|Traceback|^errors \[.+\]|page errors: [^n]|pageerror" "$OUTF"; then
    FAILED+=("$s"); echo "FAIL  $s  (see tests/$OUTF)"
    grep -E "^FAIL|Error|errors \[" "$OUTF" | head -5 | sed 's/^/      /'
  else
    echo "pass  $s"
  fi
done
if [ ${#FAILED[@]} -gt 0 ]; then echo; echo "${#FAILED[@]} suite(s) failed: ${FAILED[*]}"; exit 1; fi
echo; echo "All ${#SUITES[@]} suites passed."
