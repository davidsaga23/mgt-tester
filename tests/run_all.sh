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
  SUITES=(game_test.py combat_test.py counters_test.py trig_test.py static_test.py x_test.py mill_test.py target_test.py friend_test.py sac_test.py stack_test.py gy_test.py cov_test.py precon_test.py types_test.py zoom_test.py fx_test.py report_test.py collection_test.py music_test.py ui_card_test.py mobile_ui_test.py tap_test.py carousel_test.py import_link_test.py ability_test.py rules2_test.py cast2_test.py rules3_test.py ai_judgement_test.py smart_opponent_test.py rules4_test.py soak.py)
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
