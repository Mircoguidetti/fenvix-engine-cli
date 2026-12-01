#!/usr/bin/env bash
# light-measure: clean-up of Sefaria's corpus-job prepare step (build/ci/restore-test-mongo.sh starts the
# container test-mongo without --rm and writes its data under $WORK), run before and after every sub-job run.
# Exit codes are ignored.
docker stop test-mongo >/dev/null 2>&1
docker rm test-mongo >/dev/null 2>&1
if [ -n "${WORK:-}" ]; then rm -rf "$WORK"; fi
exit 0
