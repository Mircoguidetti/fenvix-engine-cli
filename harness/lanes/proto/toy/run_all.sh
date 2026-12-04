#!/bin/bash
# toy/run_all.sh OUT VERSION... : the port check for each version: the 6 scan fixtures and the engine fixture, then check.py.
H=$(cd $(dirname $0)/.. && pwd); O=$1; shift
for V in "$@"; do
  for fx in fx1 fx2 fx3 fx4 fx5 fx7 fx8; do APP=toy TOYV=$V TOYFIX=$fx bash $H/scan_app.sh 1/1 $O/v$V-$fx > $O/v$V-$fx.out 2>&1; done
  APP=toy TOYV=$V TOYFIX=fx9 TOYAUTH=trust TOYPORT=$((${TOYPORT:-25432}+1)) bash $H/scan_app.sh 1/1 $O/v$V-fx9 > $O/v$V-fx9.out 2>&1
  APP=toy TOYV=$V TOYFIX=fx10 TOYNET=host TOYPORT=26442 JOBPGPORT=26442 C1=1 ARM=perfile bash $H/proto_m.sh $O/v$V-fx10 2 > $O/v$V-fx10.out 2>&1
  APP=toy TOYV=$V TOYFIX=fx11 TOYPORT=26443 JOBPGPORT=26443 C1=1 ARM=perfile bash $H/proto_m.sh $O/v$V-fx11 2 > $O/v$V-fx11.out 2>&1
  APP=toy TOYV=$V TOYFIX=fx6 NOWJ=1 C1=1 CUTS=2,4 ARM=perfile bash $H/proto_m.sh $O/v$V-fx6 3 > $O/v$V-fx6.out 2>&1
  python3 $H/toy/check.py $O $V > $O/check-$V.txt 2>&1; cat $O/check-$V.txt
done
echo toy done
