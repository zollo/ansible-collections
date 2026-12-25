#!/usr/bin/env bash
# Checks the documentation of every collection in this repository and builds the site into docs/build.
# Needs the packages in docs/requirements.txt and Retype (npm install --global retypeapp@4.6.0).
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"
export ANSIBLE_COLLECTIONS_PATH="$PWD/.."

for dir in ../ansible_collections/zollo/*/; do
  antsibull-docs lint-collection-docs --plugin-docs --skip-rstcheck --validate-collection-refs=all "$dir"
done

rm -rf pages build
python3 generate.py

# Failing on warnings, such as a broken link, takes "retype build --strict", which needs a license.
retype build 2>&1 | tee build.log
grep -qE '^ *0 errors' build.log && grep -qE '^ *0 warnings' build.log
