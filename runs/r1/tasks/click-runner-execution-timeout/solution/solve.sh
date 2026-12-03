#!/usr/bin/env bash
# Oracle: apply the reference implementation to the unmodified checkout.
set -euo pipefail
cd /app
git apply --whitespace=nowarn /solution/feature.patch
