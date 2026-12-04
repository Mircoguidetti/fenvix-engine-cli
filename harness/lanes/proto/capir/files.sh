#!/bin/bash
# capir/files.sh OUTDIR : OUTDIR/files.txt = `n m`. n: the files the test command runs (FILES or CPFILES); m: the files
# the GitHub job's database test steps run (ci.yml:456-564: the 41 files of CPFILES, as named by those steps). Both from
# the runner's own listing, `vitest list --filesOnly`, in apps/backend of the job's checkout after job.sh.
H=$(cd $(dirname $0)/.. && pwd); O=$1; . $H/capir/testenv.sh; . $H/capir/app.sh
L(){ setpriv --reuid=1001 --regid=1001 --init-groups env -i $TESTENV sh -c "cd $APIDIR && pnpm exec vitest list --filesOnly $1" 2>$O/files-$2.err | grep -cE '\.(test|spec)\.[cm]?[jt]sx?$'; }
n=$(L "${FILES:-$CPFILES}" n); m=$(L "$CPFILES" m)
echo "$n $m" > $O/files.txt; echo "files.txt: $n $m"
