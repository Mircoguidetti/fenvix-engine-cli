#!/bin/bash
cd /home/user/fenvix-engine-cli/harness/light_f_build/step3
until grep -q CHAIN-DONE /tmp/claude-0/s/399187561256/scratchpad/logs/chain.txt; do sleep 20; done
for spec in "off-serial-2 step1" "on-serial-2 step1,step3"; do
  set -- $spec; tag=$1; shift
  ./rekey.sh run $tag "$@" > /dev/null 2>&1
  echo "$tag: $(cat runs/$tag/exit.txt 2>/dev/null || echo 'no exit file')"
done
echo CHAIN2-DONE
