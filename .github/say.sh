#!/bin/sh
# say.sh COMMAND...: runs it. When it fails, the end of what it printed goes to the page of the run, readable without signing in.
out=$(mktemp)
if "$@" > "$out" 2>&1; then cat "$out"; exit 0; else code=$?; fi
cat "$out"
echo "::error title=$*::$(grep -v '^ok' "$out" | tail -40 | cut -c1-600 | sed 's/%/%25/g' | awk '{printf "%s%%0A", $0}')"
exit $code
