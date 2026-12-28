#!/bin/sh
# Les tests du projet, les mêmes sur Travis, CircleCI et GitHub. À adapter au projet, ici et nulle part ailleurs.
set -e
if [ -f requirements.txt ]; then python3 -m pip install -q -r requirements.txt; fi
if ls test_*.py >/dev/null 2>&1; then python3 -m unittest; fi
if [ -f package.json ]; then
  npm ci && npm test
elif ls *.test.js >/dev/null 2>&1; then
  node --test
fi
echo "TESTS FINIS"
