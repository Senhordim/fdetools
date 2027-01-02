#!/bin/sh
# Gera os PDFs do guia, em português e em inglês. Precisa do Chrome ou do Chromium; CHROME escolhe o executável.
cd "$(dirname "$0")" || exit 1
if [ -z "$CHROME" ]; then
  for c in "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" google-chrome chromium chromium-browser; do
    command -v "$c" >/dev/null 2>&1 && CHROME=$c && break
  done
fi
[ -n "$CHROME" ] || { echo "Chrome não encontrado. Informe o caminho: CHROME=/caminho/do/chrome $0" >&2; exit 1; }
tmp=$(mktemp -d) || exit 1
trap 'rm -rf "$tmp"' EXIT
gerar() {
  "$CHROME" --headless=new --user-data-dir="$tmp/perfil" --no-first-run --generate-pdf-document-outline \
    --no-pdf-header-footer --print-to-pdf="$tmp/$2" "file://$PWD/$1" 2>"$tmp/erro"
  [ -s "$tmp/$2" ] || { cat "$tmp/erro" >&2; echo "O PDF não foi gerado: $2" >&2; exit 1; }
  mv "$tmp/$2" "../$2" && echo "Gerado: docs/$2"
}
gerar guia.pt-BR.html guia-fdetools.pdf
gerar guia.en.html fdetools-guide.pdf
