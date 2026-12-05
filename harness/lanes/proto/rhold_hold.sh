#!/bin/bash
# rhold_hold.sh P SRC DST SLOT : the reset hold's on-hold part (reset-hold fix, finding 1 with P-I1, P-I3, P-B1, P-B2),
# run by run_lane_m.sh's snapfp_hold as its own process group, so that the bound's timeout (P-I2) can end it whole.
# One psql session on the lane's server (127.0.0.1:15432, the maintenance database; FP_USER, FP_PASSWORD
# and FP_DB, which run_lane_m.sh exports; its own DBUSER/DBPASS/DBMAINT are not exported):
#   1. select pg_create_physical_replication_slot(SLOT, true, true): a temporary slot, WAL reserved at once (P-I1);
#   2. pg_backup_start('fenvix', true);
#   3. \! rhold_copy.sh copy: the file copy of the merged data directory, with the skip list, the tablespace check
#      and cp's stderr rule;
#   4. pg_backup_stop(false): lsn, pg_walfile_name(lsn) and the labelfile (hex) to P.stop;
#   5. \! rhold_copy.sh wal: backup_label, the stop LSN and the WAL segments from the start segment through the stop
#      segment into the copy's empty pg_wal.
# The session then ends, which drops the slot. ON_ERROR_STOP: a refused slot or pg_backup_start ends psql before the
# copy (no P.copy): the caller reads it as "no low-level backup" (P-I4).
set -u
P=$1; SRC=$2; DST=$3; SLOT=$4; MERGED=${5:-$2}; H=$(cd $(dirname $0) && pwd)   # RH-A2: SRC the overlay's upper layer, MERGED the lane's view
echo $$ > $P.pg   # this script leads its own session and process group (setsid): the caller's timeout kills the group
exec 2> $P.sherr   # the script's own errors (the caller names this file when the script ends with no psql status)
rm -f $P.copy $P.wal $P.stop $P.stoplsn $P.cperr $P.walerr
PGPASSWORD=$FP_PASSWORD psql -h 127.0.0.1 -p 15432 -U $FP_USER -d $FP_DB -qAtX -v ON_ERROR_STOP=1 > $P.out 2> $P.err <<SQL
select 1 from pg_create_physical_replication_slot('$SLOT', true, true);
select 1 from pg_backup_start('fenvix', true);
\! bash $H/rhold_copy.sh copy $SRC $DST $P $MERGED
\o $P.stop
select lsn, pg_walfile_name(lsn), encode(convert_to(labelfile, 'UTF8'), 'hex') from pg_backup_stop(false);
\o
\! bash $H/rhold_copy.sh wal $MERGED $DST $P
SQL
echo $? > $P.psql
