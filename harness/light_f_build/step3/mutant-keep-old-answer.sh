#!/usr/bin/env bash
# S3-F16 red check (amendment S3-A3): a copy of node/src/vitest/step3.js whose revalidation keeps the old answer when
# the project server throws, rejects or answers neither form (the prototype's p3c path), then S3-F16 against it.
# usage: harness/light_f_build/step3/mutant-keep-old-answer.sh <out-dir>
set -u
REPO=$(cd "$(dirname "$0")/../../.." && pwd)
OUT=${1:?out dir}
mkdir -p "$OUT"
node -e '
const fs = require("fs");
let s = fs.readFileSync(process.argv[1], "utf8");
const from = "    } catch { answer = null; }\n    this.st.revalidated++;\n";
const to = "    } catch { answer = null; }\n    this.st.revalidated++;\n    if (answer === null) return; // MUTANT: keep the old answer on a revalidation error\n";
if (s.split(from).length !== 2) { console.error("mutant: anchor not found once"); process.exit(2); }
fs.writeFileSync(process.argv[2], s.replace(from, to));
' "$REPO/node/src/vitest/step3.js" "$OUT/step3-mutant.js" || exit 2
diff -u "$REPO/node/src/vitest/step3.js" "$OUT/step3-mutant.js"
cd "$REPO/node" && S3_F16_MAIN="$OUT/step3-mutant.js" node --test test/light-step3-tombstone.test.js
