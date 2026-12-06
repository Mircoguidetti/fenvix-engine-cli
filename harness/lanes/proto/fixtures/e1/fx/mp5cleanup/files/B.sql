DO $delete$
DECLARE
  reached regclass;
  owned regclass;
BEGIN
  IF NOT (SELECT rolsuper FROM pg_roles WHERE rolname = current_user) OR EXISTS (
    SELECT 1 FROM pg_stat_activity
    WHERE datname = current_database() AND pid <> pg_backend_pid() AND state <> 'idle'
  ) THEN
    TRUNCATE TABLE "tenants" RESTART IDENTITY CASCADE;
    RETURN;
  END IF;
  PERFORM set_config('session_replication_role', 'replica', true);
  FOR reached IN 
      WITH RECURSIVE reach(oid) AS (
        SELECT c.oid FROM pg_class c
        WHERE c.relnamespace = current_schema()::regnamespace AND c.relkind = 'r'
          AND c.relname = ANY (ARRAY['tenants'])
        UNION
        SELECT con.conrelid FROM pg_constraint con JOIN reach ON con.confrelid = reach.oid
        WHERE con.contype = 'f'
      )
      SELECT oid::regclass FROM reach ORDER BY (oid = 'tenants'::regclass) DESC
  LOOP
    EXECUTE format('DELETE FROM %s', reached);
    FOR owned IN
      SELECT seq.oid::regclass FROM pg_class seq
        JOIN pg_depend dep ON dep.objid = seq.oid AND dep.deptype IN ('a', 'i')
       WHERE seq.relkind = 'S' AND dep.refobjid = reached
    LOOP
      PERFORM setval(owned, 1, false);
    END LOOP;
  END LOOP;
END $delete$
;
insert into tenants values ('t-b', 'B');
select case when (select count(*) from tenants) = 1 and (select count(*) from applications) = 0 then 'RESULT B PASS' else 'RESULT B FAIL' end;
