#!/bin/sh
# Local stand-in for the hosted callers that have no offline tool (GS-LOCAL-001).
set -eu

ROOT="$(git rev-parse --show-toplevel)"
cd "${ROOT}"
COMMON=080d079a8e18be2ee4fb617e5204cc9a5368a6e1
CONTAINER=3c61eb4aecb95e65638d79f125a109e4bfba20b9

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
require .github/workflows/security.yml "AGPL-3.0-only,AGPL-3.0-or-later,SSPL-1.0,BUSL-1.1,CC-BY-NC-4.0,CC-BY-NC-SA-4.0,CC-BY-NC-ND-4.0,GPL-2.0-only,CDDL-1.0,CDDL-1.1,EPL-1.0,MPL-1.1,BSD-4-Clause,CPL-1.0"
require .github/workflows/ci.yml 'Commons-Clause", "CC-BY-NC", "GPL-2.0-only", "CDDL-1.0", "CDDL-1.1", "EPL-1.0", "MPL-1.1", "BSD-4-Clause", "CPL-1.0"'
require .github/workflows/release.yml '"CC-BY-NC","GPL-2.0-only","CDDL-1.0","CDDL-1.1","EPL-1.0","MPL-1.1","BSD-4-Clause","CPL-1.0"'
require .github/workflows/ops.yml "common-policy.yml@${COMMON}"
require .github/workflows/ops.yml "common-migration.yml@${COMMON}"
require .github/workflows/openapi.yml "common-openapi-diff.yml@${COMMON}"
require .github/workflows/images.yml "common-image-guard.yml@${COMMON}"
require .github/workflows/release.yml "common-version-preflight.yml@${COMMON}"
require .github/workflows/release.yml "common-release-digests.yml@${COMMON}"
require .github/workflows/ci.yml "python-quality.yml@499468c52870020bba598a0d1a389c2bc720f45e"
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
