#!/bin/bash
# pg.sh init|start|stop : the review's own PostgreSQL 16 (port 25499, socket /tmp), every statement logged
B=/usr/lib/postgresql/16/bin; D=/srv/rdo2-review/pg; L=/srv/rdo2-review/pg.log
case $1 in
 init) rm -rf $D; mkdir -p $D; chown postgres $D; su postgres -c "$B/initdb -D $D -A trust -U postgres" >/srv/rdo2-review/initdb.out 2>&1 ;;
 start) touch $L; chown postgres $L; su postgres -c "$B/pg_ctl -D $D -l $L -w -t 30 -o \"-p 25499 -k /tmp -c listen_addresses='' -c log_statement=all -c log_parameter_max_length=-1 -c log_line_prefix='%m [%p] db=%d app=%a '\" start" ;;
 stop) su postgres -c "$B/pg_ctl -D $D -m fast -w stop" ;;
esac
