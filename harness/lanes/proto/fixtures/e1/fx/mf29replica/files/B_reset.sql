set session_replication_role = replica;
set session_replication_role = origin;
delete from p;
select case when (select count(*) from p) = 0 then 'RESULT B_reset PASS' else 'RESULT B_reset FAIL' end;
