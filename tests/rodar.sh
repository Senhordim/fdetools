#!/bin/sh
# Roda cada arquivo de teste em paralelo e falha se algum falhar. PYTHON escolhe o interpretador.
cd "$(dirname "$0")/.." || exit 1
export PYTHONDONTWRITEBYTECODE=1
saida=$(mktemp -d)
for t in tests/test_*.py; do
  n=$(basename "$t")
  ( "${PYTHON:-python3}" -W error::ResourceWarning -m unittest discover -s tests -p "$n" >"$saida/$n" 2>&1; echo $? >"$saida/$n.codigo" ) &
done
for t in tests/*.test.js; do
  [ -e "$t" ] || continue
  n=$(basename "$t")
  ( node --test "$t" >"$saida/$n" 2>&1; echo $? >"$saida/$n.codigo" ) &
done
wait
falhou=0
for c in "$saida"/*.codigo; do
  n=$(basename "$c" .codigo)
  if [ "$(cat "$c")" = 0 ]; then
    echo "ok    $n ($(grep -oE 'Ran [0-9]+ tests?|^. tests [0-9]+' "$saida/$n" | grep -oE '[0-9]+'))"
  else
    echo "FALHA $n"; cat "$saida/$n"; falhou=1
  fi
done
rm -r "$saida"
[ $falhou = 0 ] && echo "TODAS PASSARAM"
exit $falhou
