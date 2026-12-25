#!/usr/bin/env bash
# Checks the documentation of every collection in this repository and builds it into docs/build/html.
# Needs the packages in docs/requirements.txt.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"
export ANSIBLE_COLLECTIONS_PATH="$PWD/.."

collections=()
for dir in ../ansible_collections/zollo/*/; do
  antsibull-docs lint-collection-docs --plugin-docs --skip-rstcheck --validate-collection-refs=all "$dir"
  collections+=("zollo.$(basename "$dir")")
done

# antsibull-docs refuses to write to a directory that others can write to.
chmod go-w rst
antsibull-docs --config-file antsibull-docs.cfg collection \
  --use-current --fail-on-error --cleanup everything --dest-dir rst "${collections[@]}"

sphinx-build -M html rst build -c . -W --keep-going
