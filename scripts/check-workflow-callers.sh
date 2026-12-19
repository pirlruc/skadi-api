#!/bin/sh
# Local stand-in for the hosted callers that have no offline tool (GS-LOCAL-001).
set -eu

ROOT="$(git rev-parse --show-toplevel)"
cd "${ROOT}"
COMMON=b42163fe5b4b922f545fb1811d0397ac1d70af08
CONTAINER=0932e93c135aff3a2fc90c358cd45a8cdbc13f4a

require() {
	file=$1
	needle=$2
	if ! grep -F -q "${needle}" "${file}"; then
		echo "missing ${needle} in ${file}" >&2
		exit 1
	fi
}

require .github/workflows/ops.yml "common-pins-verify.yml@${COMMON}"
require .github/workflows/ops.yml "common-scaffold-verify.yml@${COMMON}"
require .github/workflows/ops.yml "common-threshold-drift.yml@${COMMON}"
require .github/workflows/ops.yml "common-suppression-diff.yml@${COMMON}"
require .github/workflows/security.yml "common-dependency-review.yml@${COMMON}"
require .github/workflows/security.yml "common-codeql.yml@${COMMON}"
require .github/workflows/security.yml "languages: python,actions"
require .github/workflows/security.yml "common-scorecard.yml@${COMMON}"
require .github/workflows/security.yml "AGPL-3.0-only,AGPL-3.0-or-later,SSPL-1.0,BUSL-1.1,CC-BY-NC-4.0,CC-BY-NC-SA-4.0,CC-BY-NC-ND-4.0"
require .github/workflows/ci.yml 'Commons-Clause'
require .github/workflows/images.yml "container-lint.yml@${CONTAINER}"
require .github/workflows/images.yml "container-build.yml@${CONTAINER}"
require .github/workflows/images.yml "container-scan.yml@${CONTAINER}"
require .github/workflows/images.yml "container-publish.yml@${CONTAINER}"
require .github/workflows/images.yml "container-compose-smoke.yml@${CONTAINER}"
require .github/workflows/images.yml "image_name: skadi-api"
require .github/workflows/images.yml "sign: true"
require .github/workflows/release.yml "common-release.yml@${COMMON}"
require .github/workflows/release.yml "attach_sbom: true"
require .github/workflows/release.yml "sign: false"
echo "workflow callers ok"
