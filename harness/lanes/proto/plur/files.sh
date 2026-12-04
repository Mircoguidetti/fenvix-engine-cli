#!/bin/bash
# plur/files.sh OUTDIR : OUTDIR/files.txt = `n m`. n: the files the test command runs (testcmd's filter: the
# core-pglite project's postgres-* files, or FILES); m: the files the GitHub job's test step runs (`pnpm test` =
# `vitest run` at the root, every project). Both from the runner's own listing, `vitest list --filesOnly`, in the
# job's checkout after job.sh.
H=$(cd $(dirname $0)/.. && pwd); O=$1; . $H/plur/testenv.sh; . $H/plur/app.sh
L(){ setpriv --reuid=1001 --regid=1001 --init-groups env -i $TESTENV sh -c "cd $APIDIR && pnpm exec vitest list --filesOnly $1" 2>$O/files-$2.err | grep -cE '\.(test|spec)\.[cm]?[jt]sx?$'; }
n=$(L "--project core-pglite ${FILES:-${PLURFILES:-packages/core/test/postgres-}}" n); m=$(L "" m)
echo "$n $m" > $O/files.txt; echo "files.txt: $n $m"
