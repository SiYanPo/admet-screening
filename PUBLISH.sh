#!/usr/bin/env bash
# Author-side release steps for the Nature Communications submission.
# These require the corresponding author's Zenodo/GitHub credentials and are NOT
# executed by the audit pipeline. The DOI below is RESERVED, not yet minted.
set -euo pipefail
DOI="10.5281/zenodo.24550754"
COMMIT="$(git rev-parse HEAD)"

# 1. freeze the exact snapshot identity (no network, no credentials needed)
python tools/build_archive_manifest.py

# 2. tag this commit as the submission snapshot
git tag -a "nc-submission-${COMMIT:0:7}" -m "Nature Communications submission snapshot; reserved DOI ${DOI}"
# git push origin "nc-submission-${COMMIT:0:7}"

# 3. mint the reserved DOI on Zenodo (requires ZENODO_TOKEN in the environment)
#    Upload the tagged source zip (excluding assets/models/molformer: third-party weights),
#    then attach ARCHIVE_MANIFEST.json and confirm the DOI resolves.
# printf 'Zenodo token required; use the Zenodo web UI or the REST API with ZENODO_TOKEN.\n'

# 4. verify after minting
# curl -fsSL "https://zenodo.org/api/records/${DOI##*.}" | python -m json.tool

echo "Reserved DOI: ${DOI}; snapshot commit: ${COMMIT}"
echo "Local artefacts ready: ARCHIVE_MANIFEST.json, REUSE.md, LICENSE, CITATION.cff"
