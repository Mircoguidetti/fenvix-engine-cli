#!/bin/bash
# rhold_copy.sh copy|wal SRC DST P : the reset hold's on-hold copy (reset-hold fix: main-eng-review-reset-hold-20261205.md
# finding 1 with the round-1 patches), called by run_lane_m.sh's snapfp_hold from inside the hold's psql session (\!),
# between pg_backup_start and pg_backup_stop (copy) and after pg_backup_stop, before the session ends (wal).
# SRC: the lane's merged data directory (through the overlay); DST: the copy; P: the hold's file prefix ($S/rh-<key>).
#   copy: a file copy of SRC that skips what pg_basebackup skips (P-I3): the contents of pg_wal, pg_replslot, pg_stat_tmp,
#         pg_dynshmem, pg_notify, pg_serial, pg_snapshots and pg_subtrans (the empty directories are created), every
#         pgsql_tmp*, postmaster.pid and postmaster.opts. Then, in this order:
#         - P-B1: any entry in the copy's pg_tblspc: status "tablespace" (a copy server on it would open the lane's own
#           tablespace directory through the absolute symlink);
#         - P-B2: a non-zero cp exit is accepted only when every stderr line is "cp: cannot stat '<path>': No such file
#           or directory" or "cp: cannot open '<path>' for reading: No such file or directory" (a file removed during
#           the copy; WAL replay accounts for it, pg_basebackup's own rule); any other line: status "copy failed: <line>".
#         Writes P.copy: "ok", "tablespace" or "copy failed: <first line>".
#   wal:  only when P.copy is "ok": from P.stop (psql -At of pg_backup_stop: lsn|walfile|labelfile as hex), writes the
#         copy's backup_label and P.stoplsn, and copies into the copy's empty pg_wal every segment from the label's
#         "START WAL LOCATION ... (file X)" through the stop LSN's segment (P-I1; the hold's temporary physical slot keeps
#         them), and the timeline history files. Writes P.wal: "ok" or "wal failed: <first line>".
set -u; export LC_ALL=C
OP=$1; SRC=$2; DST=$3; P=$4; MERGED=${5:-$2}
# RH-A2 (reset-hold amendment 1): SRC is the lane data directory's overlay upper layer ($D/du: the lane's changes,
# whiteouts and opaque directories included, kept by cp -a), MERGED the lane's merged view. The copy becomes the top
# lower layer of the copy server's overlay, over the job-start copy: every skip-list directory is created in the copy
# and marked opaque (trusted.overlay.opaque=y), so the job-start copy's contents of them (its WAL segments, slots...)
# stay hidden; the tablespace check reads the merged view; the WAL part reads the merged pg_wal.
SKIPC=" pg_wal pg_replslot pg_stat_tmp pg_dynshmem pg_notify pg_serial pg_snapshots pg_subtrans "
if [ "$OP" = copy ]; then
  rc=0; : > $P.cperr
  mkdir -p $DST && chown --reference=$SRC $DST && chmod --reference=$SRC $DST || rc=1
  mkd(){ mkdir -p $2 && chown --reference=$1 $2 && chmod --reference=$1 $2; }
  for e in $SRC/* $SRC/.[!.]*; do
    [ -e "$e" ] || [ -L "$e" ] || continue; b=${e##*/}
    case "$b" in postmaster.pid|postmaster.opts|pgsql_tmp*) continue;; esac
    case "$SKIPC" in *" $b "*) mkd $e $DST/$b 2>> $P.cperr || rc=1; continue;; esac
    if [ "$b" = base ] && [ -d "$e" ] && [ ! -L "$e" ]; then
      mkd $e $DST/base 2>> $P.cperr || rc=1
      for x in $e/* $e/.[!.]*; do
        [ -e "$x" ] || [ -L "$x" ] || continue
        case "${x##*/}" in pgsql_tmp*) continue;; esac
        cp -a "$x" $DST/base/ 2>> $P.cperr || rc=1
      done; continue
    fi
    cp -a "$e" $DST/ 2>> $P.cperr || rc=1
  done
  for b in $SKIPC; do [ -d $MERGED/$b ] && { [ -d $DST/$b ] || mkd $MERGED/$b $DST/$b 2>> $P.cperr || rc=1; }; done
  if [ "$MERGED" != "$SRC" ]; then
    python3 -c "import os, sys
for d in sys.argv[1:]:
    if os.path.isdir(d): os.setxattr(d, 'trusted.overlay.opaque', b'y')" $(for b in $SKIPC; do echo $DST/$b; done) 2>> $P.cperr || { echo "copy failed: opaque mark: $(tail -1 $P.cperr)" > $P.copy; exit 0; }
  fi
  if [ -n "$(ls -A $MERGED/pg_tblspc 2>/dev/null)" ] || [ -n "$(ls -A $DST/pg_tblspc 2>/dev/null)" ]; then echo tablespace > $P.copy; exit 0; fi
  if [ $rc != 0 ]; then
    bad=$(grep -vE "^cp: (cannot stat '.*': No such file or directory|cannot open '.*' for reading: No such file or directory)$" $P.cperr | head -1)
    if [ -n "$bad" ] || [ ! -s $P.cperr ]; then echo "copy failed: ${bad:-cp exit non-zero with no message}" > $P.copy; exit 0; fi
  fi
  echo ok > $P.copy; exit 0
fi
if [ "$OP" = wal ]; then
  [ "$(cat $P.copy 2>/dev/null)" = ok ] || { echo "skipped: copy not ok" > $P.wal; exit 0; }
  rm -f $DST/backup_label $DST/tablespace_map   # RH-A2: the upper layer may hold whiteouts for them (the job-start copy's backup_label, renamed at the lane server's start)
  out=$(python3 - $P.stop $DST/backup_label $P.stoplsn <<'PY' 2>&1
import re, sys
lsn, wf, hx = open(sys.argv[1]).read().strip().split('|')
lab = bytes.fromhex(hx).decode()
m = re.search(r'^START WAL LOCATION: \S+ \(file ([0-9A-F]{24})\)$', lab, re.M)
if not m: sys.exit('no START WAL LOCATION in the labelfile')
open(sys.argv[2], 'w').write(lab); open(sys.argv[3], 'w').write(lsn + '\n')
print(m.group(1), wf)
PY
) || { echo "wal failed: $out" > $P.wal; exit 0; }
  set -- $out; A=$1; Z=$2
  [ "${A:0:8}" = "${Z:0:8}" ] || { echo "wal failed: the backup crosses a timeline ($A $Z)" > $P.wal; exit 0; }
  chown --reference=$SRC/PG_VERSION $DST/backup_label 2>> $P.walerr || { echo "wal failed: backup_label owner: $(tail -1 $P.walerr)" > $P.wal; exit 0; }   # RH-A2: SRC is the merged view here; the copied upper layer may not hold PG_VERSION
  : > $P.walerr; nseg=0
  for f in $SRC/pg_wal/*; do b=${f##*/}
    case "$b" in *.history) cp -a "$f" $DST/pg_wal/ 2>> $P.walerr;; esac
    [[ "$b" =~ ^[0-9A-F]{24}$ ]] || continue
    [[ "$b" < "$A" || "$b" > "$Z" ]] && continue
    cp -a "$f" $DST/pg_wal/ 2>> $P.walerr && nseg=$((nseg+1))
  done
  [ -s $P.walerr ] && { echo "wal failed: $(head -1 $P.walerr)" > $P.wal; exit 0; }
  [ -e $DST/pg_wal/$Z ] || { echo "wal failed: segment $Z not copied" > $P.wal; exit 0; }
  echo "ok $nseg segments $A..$Z" > $P.wal; exit 0
fi
echo "rhold_copy.sh: unknown op $OP" >&2; exit 2
