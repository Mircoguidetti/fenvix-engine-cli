#!/bin/bash
cd /home/user/fenvix-engine-cli/harness/light_f_build/step3
for spec in "off-serial step1" "on-serial step1,step3" "off-w2 step1 --det-workers=2" "on-w2 step1,step3 --det-workers=2" "off-nosites step1 --det-sites=off" "on-nosites step1,step3 --det-sites=off"; do
  set -- $spec; tag=$1; shift
  ./rekey.sh run $tag "$@" > /dev/null 2>&1
  echo "$tag: $(cat runs/$tag/exit.txt 2>/dev/null || echo 'no exit file')"
done
echo CHAIN-DONE
