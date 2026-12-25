#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TOOLS="$ROOT/tools"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
SRC="$ROOT/Rust-справочник.md"

# --- ODT: стили + сборка + обновление оглавления в LibreOffice ---
pandoc --print-default-data-file reference.odt > "$TOOLS/reference.odt"
python3 "$TOOLS/make_ref_odt.py"
pandoc "$SRC" -f markdown+pipe_tables -t odt \
  --reference-doc="$TOOLS/rust-ref.odt" \
  --toc --toc-depth=1 --number-sections \
  -o "$TMP/raw.odt"
python3 "$TOOLS/post_odt.py" "$TMP/raw.odt" "$ROOT/Rust-справочник.odt"
python3 "$TOOLS/uno_update.py" "$ROOT/Rust-справочник.odt" "$TMP/odt.pdf"
rm -f "$TOOLS/reference.odt" "$TOOLS/rust-ref.odt"

# --- PDF: HTML + CSS -> WeasyPrint ---
cp "$TOOLS/style.css" "$TMP/style.css"
pandoc "$SRC" -f markdown+pipe_tables -t html5 \
  --template="$TOOLS/template.html" \
  --toc --toc-depth=1 --number-sections \
  --highlight-style=tango --css=style.css \
  -o "$TMP/ref.html"
weasyprint "$TMP/ref.html" "$ROOT/Rust-справочник.pdf"

echo "Готово: Rust-справочник.md, Rust-справочник.odt, Rust-справочник.pdf"
