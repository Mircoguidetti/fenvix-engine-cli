do $x$
begin
  perform set_config('session_replication_role', 'replica', true);
end $x$;
delete from p;
select case when (select count(*) from p) = 0 then 'RESULT B_local PASS' else 'RESULT B_local FAIL' end;
