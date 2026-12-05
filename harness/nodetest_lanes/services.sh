# services.sh: sourced. fenvix-app's services as the job's "Databases for the tests" step starts them, and how a lane
# serves each at the job's own port (H-1). Postgres services: NAME CONTAINER IMAGE JOBPORT LANEPORT USER PASSWORD MAINT
# HBA (where the service reads pg_hba: "data" = its data directory) CMD (the server command in the image, after
# gosu postgres).
PGSVCS="scratch supa"
SVC_scratch="scratch-pg postgres:16 54329 15432 postgres - postgres data postgres_-D_/var/lib/postgresql/data"
SVC_supa="fenvix-db supabase/postgres:15.8.1.085 54322 15442 supabase_admin postgres postgres /etc/postgresql/pg_hba.conf postgres_-D_/etc/postgresql"
GOTRUE_IMG=supabase/gotrue:v2.186.0; GOTRUE_C=fenvix-auth; GOTRUE_PORT=54321; AUTHPROXY_PORT=54320
SVCPORTS_PG="54329 54322"; SVCPORTS_HTTP="54321 54320"
svc(){ # NAME -> sets SC IMG JP LP U PW MAINT HBA CMD
  set -- $(eval echo \$SVC_$1); SC=$1 IMG=$2 JP=$3 LP=$4 U=$5 PW=$6 MAINT=$7 HBA=$8 CMD=${9//_/ }; if [ "$PW" = - ]; then PW=""; fi; }
imgdir(){ echo /srv/nt/img-$(echo $1 | tr '/:' '__'); }
