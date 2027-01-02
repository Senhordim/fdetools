#!/bin/sh
# Gera docs/guia-fdetools.pdf a partir de guia.html. Precisa do Chrome ou do Chromium; CHROME escolhe o executável.
cd "$(dirname "$0")" || exit 1
if [ -z "$CHROME" ]; then
  for c in "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" google-chrome chromium chromium-browser; do
    command -v "$c" >/dev/null 2>&1 && CHROME=$c && break
  done
fi
[ -n "$CHROME" ] || { echo "Chrome não encontrado. Informe o caminho: CHROME=/caminho/do/chrome $0" >&2; exit 1; }
tmp=$(mktemp -d) || exit 1
trap 'rm -rf "$tmp"' EXIT
"$CHROME" --headless=new --user-data-dir="$tmp/perfil" --no-first-run --generate-pdf-document-outline \
  --no-pdf-header-footer --print-to-pdf="$tmp/guia.pdf" "file://$PWD/guia.html" 2>"$tmp/erro"
[ -s "$tmp/guia.pdf" ] || { cat "$tmp/erro" >&2; echo "O PDF não foi gerado." >&2; exit 1; }
mv "$tmp/guia.pdf" ../guia-fdetools.pdf && echo "Gerado: docs/guia-fdetools.pdf"
